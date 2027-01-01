"""Pinned downloads for the visual engines. Standard library only: setup runs it before any package exists.

The in-app Download button and the Windows installer both use this module and visual_models.json.
Files that exist elsewhere on this computer are linked or copied after a full hash check.
Nothing is ever deleted or overwritten except this module's own .part files.
"""
import hashlib,json,os,re,shutil,time,urllib.error,urllib.request,zipfile
from pathlib import Path

CATALOG=Path(__file__).resolve().with_name('visual_models.json')
RESERVE=1024**3
AGENT='EmberVideo'

class DownloadError(RuntimeError):
    """key is a locale key; detail is for the log only."""
    def __init__(self,key,detail=''):super().__init__(key+(': '+detail if detail else ''));self.key=key;self.detail=detail

def catalog():return json.loads(CATALOG.read_text(encoding='utf-8'))

def sha256(path,check=lambda:None):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block:=stream.read(8*1024*1024):check();digest.update(block)
    return digest.hexdigest()

def files(model_id):
    """(entry, relative path) for everything one model needs, the shared program first."""
    data=catalog();model=data['models'][model_id];rows=[]
    if model['engine']=='sdcpp':
        rows+=[(f,'engines/'+data['runtime']['folder']+'/downloads/'+f['name']) for f in data['runtime']['files']]
    return rows+[(f,'models/'+model_id+'/'+f['path']) for f in model['files']]

def present(path,entry):return path.is_file() and path.stat().st_size==entry['size']

def program(root):
    """sd-cli of the pinned release below root, or None."""
    path=Path(root)/'engines'/catalog()['runtime']['folder']/'sd-cli.exe'
    return path if path.is_file() and path.with_name('.complete').is_file() else None

def search_roots(*bases):
    """Folders below each given one that may hold models\\<id> and engines\\, without the person knowing the layout."""
    found=[]
    for base in bases:
        if not base:continue
        base=Path(base);found+=[base,base/'visual']
        if base.name.lower()=='models':found+=[base.parent,base.parent/'visual']
    return list(dict.fromkeys(found))

def located(model_id,roots,check=lambda:None,verify=False):
    """The folder that holds every file of a model, or None. verify also compares each SHA-256."""
    entries=catalog()['models'][model_id]['files']
    for root in roots:
        folder=Path(root)/'models'/model_id
        if all(present(folder/f['path'],f) for f in entries) and (not verify or all(sha256(folder/f['path'],check)==f['sha256'] for f in entries)):return folder
    return None

def missing(root,model_id):
    """Entries still to be fetched. The archives are not needed once the program is unpacked."""
    ready=program(root)
    return [(e,rel) for e,rel in files(model_id) if not (rel.startswith('engines/') and ready) and not present(Path(root)/rel,e)]

def required_bytes(root,model_id,skip=lambda rel:False):
    total=0
    for entry,rel in missing(root,model_id):
        if skip(rel):continue
        part=Path(root)/(rel+'.part')
        total+=entry['size']-(min(part.stat().st_size,entry['size']) if part.is_file() else 0)
        if rel.startswith('engines/'):total+=entry.get('unpacked',entry['size']*2)
    return total

def free_bytes(path):
    path=Path(path)
    while not path.exists():path=path.parent
    return shutil.disk_usage(path).free

def reuse(entry,rel,target,roots,check):
    """Use an identical file from another engines folder. Returns True when target now exists."""
    for root in roots:
        source=Path(root)/rel
        if source==target or not present(source,entry):continue
        if sha256(source,check)!=entry['sha256']:continue
        try:os.link(source,target)
        except OSError:
            copy=target.with_name(target.name+'.copy')
            try:
                shutil.copyfile(source,copy)
                if copy.stat().st_size!=entry['size']:continue
                copy.rename(target)
            finally:copy.unlink(missing_ok=True)
        return True
    return False

def fetch(entry,target,progress=lambda done,total:None,check=lambda:None,attempts=6):
    """Resume, verify size and SHA-256, then rename. target must not exist with other content."""
    target=Path(target)
    if target.exists():
        if present(target,entry) and sha256(target,check)==entry['sha256']:return target
        raise DownloadError('visual_file_differs',str(target))
    target.parent.mkdir(parents=True,exist_ok=True)
    part=target.with_name(target.name+'.part');size=entry['size'];problem=''
    for attempt in range(attempts):
        check();offset=part.stat().st_size if part.is_file() else 0
        if offset>size:part.unlink();offset=0
        if offset<size:
            headers={'User-Agent':AGENT,'Accept-Encoding':'identity'}
            if offset:headers['Range']=f'bytes={offset}-'
            try:
                with urllib.request.urlopen(urllib.request.Request(entry['url'],headers=headers),timeout=60) as source:
                    if offset and source.status!=206:offset=0
                    if offset and not (source.headers.get('Content-Range') or '').startswith(f'bytes {offset}-'):raise OSError('invalid range')
                    with part.open('ab' if offset else 'wb') as out:
                        done=offset
                        while block:=source.read(1024*1024):
                            check()
                            if done+len(block)>size:raise OSError('larger than the pinned size')
                            out.write(block);done+=len(block);progress(done,size)
                        out.flush();os.fsync(out.fileno())
            except InterruptedError:raise
            except (OSError,urllib.error.URLError) as error:
                problem=str(error)
                if getattr(error,'errno',None)==28:raise DownloadError('visual_no_space',problem)
                time.sleep(min(30,2**attempt));continue
        if part.stat().st_size!=size:problem='incomplete';continue
        if sha256(part,check)!=entry['sha256']:
            # The pinned content is fixed, so a wrong hash means a damaged download.
            part.unlink();problem='hash mismatch';continue
        part.rename(target);return target
    raise DownloadError('visual_download_failed',entry['name']+' '+problem)

def unpack(root,check=lambda:None):
    """Extract the program into its own folder. An existing file with other content is never replaced."""
    data=catalog()['runtime'];folder=Path(root)/'engines'/data['folder'];base=folder.resolve()
    for entry in data['files']:
        with zipfile.ZipFile(folder/'downloads'/entry['name']) as archive:
            for info in archive.infolist():
                if info.is_dir():continue
                check();target=folder/info.filename
                if not target.resolve().is_relative_to(base):raise DownloadError('visual_download_failed','unsafe archive')
                if target.is_file() and target.stat().st_size==info.file_size:continue
                if target.exists():raise DownloadError('visual_file_differs',str(target))
                target.parent.mkdir(parents=True,exist_ok=True);part=target.with_name(target.name+'.part')
                with archive.open(info) as source,part.open('wb') as out:shutil.copyfileobj(source,out,1024*1024)
                part.rename(target)
    if not (folder/'sd-cli.exe').is_file():raise DownloadError('visual_download_failed','sd-cli.exe')
    (folder/'.complete').write_text(data['release'],encoding='utf-8')

def install(model_id,root,roots=(),progress=lambda name,done,total:None,check=lambda:None):
    """Everything one model needs. Safe to repeat: finished files are kept.

    A complete model or program in one of roots is used where it is. Returns (model folder, program).
    """
    root=Path(root)
    if model_id not in catalog()['models']:raise DownloadError('visual_unknown_model')
    roots=[Path(r) for r in roots if Path(r)!=root]
    elsewhere=located(model_id,roots,check,True) if not located(model_id,[root]) else None
    ready=next((p for p in map(program,[root,*roots]) if p),None)
    skip=lambda rel:bool(ready if rel.startswith('engines/') else elsewhere)
    need=required_bytes(root,model_id,skip)
    if need and free_bytes(root)<need+RESERVE:raise DownloadError('visual_no_space',f'{need} bytes')
    for entry,rel in files(model_id):
        if skip(rel):continue
        target=root/rel
        if present(target,entry):continue
        check();target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists() and not target.with_name(target.name+'.part').exists() and reuse(entry,rel,target,roots,check):continue
        fetch(entry,target,lambda done,total,name=entry['name']:progress(name,done,total),check)
    if not ready and catalog()['models'][model_id]['engine']=='sdcpp':unpack(root,check);ready=program(root)
    return elsewhere or root/'models'/model_id,ready
