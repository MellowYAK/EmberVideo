"""Copy exact installed packages from other Python 3.12 x64 environments on this computer.

An environment is only read, never started, changed or linked to. A package is
used only if its name and version equal the pin and every file matches its wheel
RECORD while it is copied. Anything else is left to pip.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import base64,csv,ctypes,email.parser,hashlib,io,os,re,sys,time

SEARCH_SECONDS=20
_found=None
def key(name):return re.sub(r'[-_.]+','-',name).lower()

def compatible(folder):
    """A complete 3.12 environment. Its own interpreter may be gone; it is not needed."""
    try:info=dict(x.split(' = ',1) for x in (folder/'pyvenv.cfg').read_text(encoding='utf-8',errors='replace').splitlines() if ' = ' in x)
    except OSError:return False
    return (info.get('version') or info.get('version_info','')).startswith('3.12.') and (folder/'Lib/site-packages').is_dir()

def discover(root,event):
    """Environments near this installation first, then on fixed drives, within a time limit."""
    global _found
    if _found is not None:return _found
    _found=[]
    # An elevated setup must not install code that a normal process could have prepared.
    if os.name!='nt' or ctypes.windll.shell32.IsUserAnAdmin():return _found
    started=time.monotonic()
    try:
        from ember_video.library_paths import _walk,drives
        near=root.parent.parent if root.parent.parent!=root.parent else root.parent
        for roots,limit in (([near],SEARCH_SECONDS/2),(drives(),SEARCH_SECONDS)):
            for path,folders,names in _walk(roots,5,limit-(time.monotonic()-started)):
                # Environments of another Ember lie deeper than a limited search may reach.
                places=[path] if 'pyvenv.cfg' in names else sorted(path.glob('.tools/voice/*venv')) if '.tools' in folders else []
                _found.extend(x for x in places if x not in _found and compatible(x))
    except (ImportError,OSError,ValueError,AttributeError) as exc:event('package_search_unavailable',error=str(exc))
    event('package_search',environments=len(_found),seconds=round(time.monotonic()-started,1))
    return _found

def catalog(folder):
    result={}
    for info in (folder/'Lib/site-packages').glob('*.dist-info'):
        name,_,version=info.name[:-10].rpartition('-')
        if name:result[key(name),version.lower()]=info
    return result

def plan(info,folder,name,version):
    """Rows to copy, or an error for a package that cannot be reproduced exactly."""
    site=folder/'Lib/site-packages'
    if (info/'direct_url.json').exists():raise ValueError('not installed from a package index')
    head=email.parser.HeaderParser()
    meta=head.parsestr((info/'METADATA').read_text(encoding='utf-8',errors='replace'))
    if key(meta.get('Name',''))!=name or meta.get('Version')!=version:raise ValueError('different package')
    tags=head.parsestr((info/'WHEEL').read_text(encoding='utf-8')).get_all('Tag') or []
    if not tags or not all(t.endswith(('-any','-win_amd64')) for t in tags):raise ValueError('different platform')
    rows=[]
    for row in csv.reader(io.StringIO((info/'RECORD').read_text(encoding='utf-8'),newline=''),strict=True):
        if len(row)!=3 or not row[0] or ':' in row[0] or any(ord(c)<32 for c in row[0]):raise ValueError('invalid RECORD')
        path=os.path.normpath(row[0]).replace('\\','/')
        if path.startswith('/'):raise ValueError('invalid RECORD')
        # Bytecode and launchers are generated again by finish(). A launcher contains the path of its environment.
        if path.endswith('.pyc') or path.lower().startswith('../../scripts/'):continue
        if path.startswith('../') and not path.lower().startswith(('../../share/','../../etc/')):raise ValueError('file outside the packages folder')
        if os.path.normcase(site/path)==os.path.normcase(info/'RECORD'):continue
        if not row[1].startswith('sha256='):raise ValueError('file without SHA-256: '+path)
        value=row[1][7:]
        rows.append((path,base64.urlsafe_b64decode(value+'='*(-len(value)%4)),row[1]))
    if not rows:raise ValueError('empty RECORD')
    return rows

def copy_package(info,folder,target,rows,extended,pool,cancel):
    """Copy and hash in one pass. RECORD is written last, so a partial copy is never complete."""
    source,site=folder/'Lib/site-packages',target/'Lib/site-packages'
    created=[]
    def one(row):
        cancel()
        path,expected,_=row;dest=extended(os.path.normpath(site/path))
        os.makedirs(os.path.dirname(dest),exist_ok=True)
        h=hashlib.sha256();size=0
        with open(extended(os.path.normpath(source/path)),'rb') as src,open(dest,'xb') as out:
            created.append(dest)
            while block:=src.read(1024*1024):
                cancel();h.update(block);out.write(block);size+=len(block)
        if h.digest()!=expected:raise ValueError('changed file: '+path)
        return size
    jobs=[pool.submit(one,row) for row in rows]
    try:
        sizes=[job.result() for job in jobs]
        text=io.StringIO(newline='');out=csv.writer(text,lineterminator='\n')
        for (path,_,value),size in zip(rows,sizes):out.writerow((path,value,size))
        out.writerow((info.name+'/RECORD','',''))
        record=extended(site/info.name/'RECORD')
        with open(record,'x',encoding='utf-8',newline='') as f:
            created.append(record);f.write(text.getvalue())
    except BaseException:
        for job in jobs:job.cancel()
        for job in jobs:
            if not job.cancelled():job.exception()
        folders=set()
        for path in created:
            os.unlink(path);folders.add(os.path.dirname(path))
        for path in sorted(folders,key=len,reverse=True):
            while os.path.normcase(path)!=os.path.normcase(extended(site)):
                try:os.rmdir(path)
                except OSError:break
                path=os.path.dirname(path)
        raise
    return sum(sizes)

def reuse(target,wanted,own,root,*,workers,cancel,event,space):
    """Copy the wanted {name: version} packages that are available. Returns the copied names."""
    from component_state import extended
    done=[];left=dict(wanted)
    def attempt(folders):
        for folder in folders:
            if not left:return
            if os.path.normcase(folder)==os.path.normcase(target) or not compatible(folder):continue
            packages=catalog(folder)
            for name,version in list(left.items()):
                info=packages.get((name,version.lower()))
                if not info:continue
                cancel()
                try:
                    rows=plan(info,folder,name,version)
                    space(sum(os.path.getsize(extended(os.path.normpath(folder/'Lib/site-packages'/r[0]))) for r in rows))
                    print('EMBER_OPERATION: Reusing '+name+' '+version+' from '+str(folder),flush=True)
                    size=copy_package(info,folder,target,rows,extended,pool,cancel)
                except InterruptedError:raise
                except (OSError,ValueError,csv.Error) as exc:
                    event('package_not_reused',package=name,version=version,source=str(folder),reason=str(exc))
                    continue
                del left[name];done.append(name)
                event('package_reused',package=name,version=version,source=str(folder),files=len(rows),bytes=size)
    with ThreadPoolExecutor(workers) as pool:
        attempt(own)
        if left:attempt(discover(root,event))
    return done

def finish(workers,site,names):
    """Runs inside the target environment, with the launcher generator that its own pip uses."""
    import compileall,warnings
    from importlib.metadata import distributions
    from pip._vendor.distlib.scripts import ScriptMaker
    maker=ScriptMaker(None,os.path.dirname(sys.executable));maker.executable=sys.executable;maker.variants={''};maker.clobber=True
    for package in distributions(path=[site]):
        if key(package.metadata['Name']) not in names:continue
        for entry in package.entry_points:
            if entry.group in ('console_scripts','gui_scripts'):
                maker.make(entry.name+' = '+entry.value.split('[')[0].strip(),{'gui':entry.group=='gui_scripts'})
    os.environ['PYTHONWARNINGS']='ignore'  # inherited by the compiler processes
    warnings.simplefilter('ignore')
    compileall.compile_dir(site,quiet=2,workers=workers)

if __name__=='__main__':finish(int(sys.argv[1]),sys.argv[2],set(sys.argv[3].split(',')))
