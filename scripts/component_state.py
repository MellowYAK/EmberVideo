"""Content receipts and reversible updates for installer-owned Windows resources."""
from pathlib import Path
import hashlib, json, os, shutil, time

ROOT=Path(__file__).absolute().parents[1]
TOOLS=ROOT/'.tools'
STATE=TOOLS/'setup'
VOICE=TOOLS/'voice'
MODELS=VOICE/'models'
VIDEO=TOOLS/'i2v'
IMAGE=TOOLS/'t2i'
MUSIC=TOOLS/'ember-video/media/music'
SKIP={'.git','.cache','__pycache__','.locks'}
AUDIO={k:v for k,v in json.loads((ROOT/'requirements-windows/sounds.json').read_text(encoding='utf-8')).items()
       if Path(k).name.lower() not in {'desktop.ini','thumbs.db','.ds_store'}}

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def persist(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.new')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False)
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)

def read(p):
    try:
        data=json.loads(p.read_text(encoding='utf-8-sig'))
        if isinstance(data,dict):return data
    except (ValueError,OSError):pass
    return {}

def envs(name):
    if name=='core':return [ROOT/'.venv']
    if name=='shared-audio':return [VOICE/'venv']
    if name=='video':return [VIDEO/'venv']
    if name=='dubbing':return [VOICE/'dubbing-venv']
    if name.startswith('voice-') and not name.startswith('voice-ref-'):
        return ([VOICE/'espeech-venv'] if name in ('voice-enhance','voice-cosyvoice') else [])+[VOICE/(name[6:]+'-venv')]
    return []

def resources(name,compute):
    if name=='image':
        entries=read_entries('text-image-manifest')
        if compute!='cuda':entries=read_entries('vulkan-image-manifest')+[x for x in entries if x['kind']=='model']
        return [IMAGE/'installed.json',IMAGE/('bin-cuda' if compute=='cuda' else 'bin-vulkan')]+[IMAGE/x['name'] for x in entries if x['kind']=='model']
    return {
        'voice-espeech':[MODELS/'ESpeech-TTS-1_RL-V2',MODELS/'vocos-mel-24khz'],
        'voice-qwen':[MODELS/'Qwen3-TTS-12Hz-1.7B-Base'],
        'voice-enhance':[MODELS/'resemble-enhance',VOICE/'resemble-runtime'],
        'voice-cosyvoice':[MODELS/'Fun-CosyVoice3-0.5B-2512',VOICE/'cosyvoice-source'],
        'model-chatterbox':[MODELS/'hub/models--ResembleAI--chatterbox/snapshots'],
        'model-whisper':[MODELS/'whisper/models--Systran--faster-whisper-small/snapshots'],
        'model-he-pronunciation':[MODELS/'phonikud-1.0.int8.onnx',MODELS/'dicta-1.0.int8.onnx'],
        'model-hebrew-turbo':[MODELS/'ivrit-large-v3-turbo'],
        'model-hebrew-full':[MODELS/'ivrit-large-v3'],
        'video':[VIDEO/'source',VIDEO/'models/ltx',VIDEO/'models/text',VIDEO/'model-revisions.json',VIDEO/'installed.json'],
        'dubbing':[MODELS/'dubbing'],
        'pack-sounds':[ROOT/k for k in AUDIO],
        'pack-music':[MUSIC/hashlib.sha256(('ember-original-music-v1:'+t).encode()).hexdigest()[:32]/file
                      for t in ('Copper Ambient','Studio Pulse','Opening Light','Quiet Focus') for file in ('audio.wav','meta.json')]
    }.get(name,[])

def read_entries(name):
    return json.loads((ROOT/'requirements-windows'/(name+'.json')).read_text(encoding='utf-8-sig'))

def sound_check():
    if not AUDIO:raise ValueError('Empty bundled sound inventory')
    for key,expected in AUDIO.items():
        if digest(ROOT/key)!=expected:raise ValueError('Bundled sound failed SHA-256: '+key)

def files(root):
    if root.is_file() or root.is_symlink():
        yield root
        return
    for base,dirs,names in os.walk(root):
        dirs[:]=[d for d in dirs if d not in SKIP and not (Path(base)/d).is_junction() and not (Path(base)/d).is_symlink()]
        for file in names:
            if not file.endswith(('.pyc','.part','.lock','.tmp','.incomplete')):
                yield Path(base)/file

def recipe(name,compute,models):
    sources=[ROOT/'scripts/online_setup.py',ROOT/'scripts/component_state.py']
    if name=='core':sources.append(ROOT/'requirements.txt')
    elif name.startswith('pack-'):sources.extend([ROOT/'scripts/setup_media_packs.py',ROOT/'requirements-windows/sounds.json'])
    else:
        sources.extend(sorted((ROOT/'requirements-windows').glob('*.txt')))
        sources.extend(sorted((ROOT/'ember_video').glob('install_*.py')))
        sources.extend([ROOT/'ember_video/requirements-video.txt',ROOT/'ember_video/image_video_models.json',
                        ROOT/'scripts/install_dubbing.py',ROOT/'scripts/install_hebrew_asr.py',ROOT/'ember_video/transcription.py'])
        sources.extend(sorted((ROOT/'requirements-windows').glob('*manifest.json')))
    return [compute if name!='core' else 'system',name=='shared-audio' and 'chatterbox' in models,
            hashlib.sha256(''.join(digest(p) for p in sources).encode()).hexdigest(),str(ROOT)]

class Journal:
    """Record only touched resources. Keep backups until native setup commits."""
    def __init__(self,event):
        self.event=event
        self.folder=STATE/('dependency-backup-'+str(time.time_ns()))
        self.entries=[]
    def save(self,p,move=False):
        if any(p==item[0] for item in self.entries):return
        if p.is_junction() or p.is_symlink():raise ValueError('Cannot replace linked dependency: '+str(p))
        dest=self.folder/str(time.time_ns())
        self.folder.mkdir(parents=True,exist_ok=True)
        exists=p.exists()
        if exists:
            if move:os.replace(p,dest)
            elif p.is_dir():shutil.copytree(p,dest,symlinks=True)
            else:shutil.copy2(p,dest)
        self.entries.append((p,dest,exists))
        persist(self.folder/'journal.json',[[str(x.relative_to(ROOT)),y.name,z] for x,y,z in self.entries])
        self.event('rollback_saved',path=str(p),backup=str(dest),existing=exists)
    def restore(self,mark=0):
        errors=[]
        while len(self.entries)>mark:
            p,dest,exists=self.entries.pop()
            try:
                if exists and not dest.exists():raise FileNotFoundError(str(dest))
                if p.exists():os.replace(p,dest.with_name(dest.name+'.failed-'+str(time.time_ns())))
                if exists:os.replace(dest,p)
                persist(dest.with_name(dest.name+'.restored.json'),{'path':str(p.relative_to(ROOT))})
                self.event('rollback_restored',path=str(p))
            except OSError as exc:
                errors.append(str(p));self.event('rollback_failed',path=str(p),error=str(exc))
        if errors:raise RuntimeError('Recovery required: '+str(self.folder))

class Inventory:
    def __init__(self,compute,models,event,cancel):
        self.compute,self.models,self.event,self.cancel=compute,models,event,cancel
        self.damage={}
        self.cache={}
        self.component=''
        self.checked_files=0
        self.checked_bytes=0
        self.last_progress=0
    def progress(self,path,amount=0,done=False,force=False):
        self.cancel()
        self.checked_bytes+=amount
        self.checked_files+=int(done)
        now=time.monotonic()
        if force or now-self.last_progress>=2:
            # Emit only real work, including chunks of large models. This is not
            # a heartbeat for an idle or hung child process.
            self.event('integrity_progress',component=self.component,
                       file=str(path),checked_files=self.checked_files,
                       checked_bytes=self.checked_bytes)
            print('EMBER_SCAN: '+self.component+'|'+str(self.checked_files)+'|'+str(self.checked_bytes),flush=True)
            self.last_progress=now
    def hash(self,path,git_blob=False):
        self.progress(path)
        h=(hashlib.sha1(('blob '+str(path.stat().st_size)+chr(0)).encode(),usedforsecurity=False)
           if git_blob else hashlib.sha256())
        with path.open('rb') as source:
            for block in iter(lambda:source.read(1024*1024),b''):
                h.update(block)
                self.progress(path,len(block))
        self.progress(path,done=True)
        return h.hexdigest()
    def scan(self,name):
        roots=envs(name)+resources(name,self.compute)
        result={}
        for root in roots:
            if root in envs(name):
                cfg=root/'pyvenv.cfg'
                if not (root/'Scripts/python.exe').is_file() or not cfg.is_file():raise ValueError('Missing environment '+str(root))
                info=dict(x.split(' = ',1) for x in cfg.read_text(encoding='utf-8',errors='replace').splitlines() if ' = ' in x)
                if not info.get('version','').startswith('3.12.') or not (Path(info.get('home',''))/'python.exe').is_file():
                    raise ValueError('Incompatible Python '+str(root))
            before=len(result)
            for p in files(root):
                self.cancel()
                st=p.stat()
                key=(str(p),st.st_size,st.st_mtime_ns,st.st_ctime_ns)
                if key not in self.cache:self.cache[key]=self.hash(p)
                result[p.relative_to(ROOT).as_posix()]=self.cache[key]
            if before==len(result):raise ValueError('Missing component files: '+str(root))
        return result
    def ready(self,name,prior):
        self.component=name
        self.progress(name,force=True)
        if name=='pack-sounds':
            try:sound_check();return True
            except (OSError,ValueError):return False
        if not isinstance(prior,dict) or not isinstance(prior.get('files'),dict) or not prior.get('files'):
            self.damage[name]=upstream_issues(name,self)
            for folder in envs(name):
                self.damage[name].extend(broken_packages(folder,self.cancel,self))
            if self.damage[name]:self.event('legacy_damage',component=name,files=self.damage[name][:40])
            return False
        try:
            actual=self.scan(name)
            bad=[k for k,v in prior['files'].items() if actual.get(k)!=v]
            self.damage[name]=bad
            compatible=prior.get('recipe')==recipe(name,self.compute,self.models)
            self.event('integrity_check',component=name,checked=len(actual),changed_or_missing=bad[:40],count=len(bad),recipe_compatible=compatible)
            return not bad and compatible
        except InterruptedError:raise
        except (OSError,ValueError) as exc:
            self.event('inventory_incomplete',component=name,error=str(exc))
            return False
    def capture(self,name):
        self.component=name
        self.progress(name,force=True)
        data=self.scan(name)
        mismatches=upstream_issues(name,self)
        if mismatches:raise ValueError('Model metadata mismatch: '+str(mismatches[:4]))
        self.event('receipt_saved',component=name,verified_files=len(data),method='local_sha256')
        return dict(recipe=recipe(name,self.compute,self.models),files=data)

def prepare(name,inventory,journal):
    damaged=set(inventory.damage.get(name,[]))
    for folder in envs(name):
        if folder.exists() and not (folder/'Scripts/python.exe').is_file() and any(folder.iterdir()):
            journal.save(folder,move=True)
            continue
        broken=any(k.startswith(folder.relative_to(ROOT).as_posix()+'/') for k in damaged)
        # pip trusts dist-info even if a module disappeared. Rebuild damaged venvs at their original path.
        journal.save(folder,move=broken)
    if name=='pack-music':
        for p in resources(name,inventory.compute):
            if p.name=='audio.wav' and p.relative_to(ROOT).as_posix() in damaged:journal.save(p,move=True)
        return
    for root in resources(name,inventory.compute):
        if name=='pack-sounds':continue
        if not damaged:continue
        for p in files(root):
            if p.relative_to(ROOT).as_posix() not in damaged:continue
            if p.is_symlink():
                if not p.exists():continue
                real=p.resolve(strict=True)
                if not real.is_relative_to(MODELS.resolve()) or real.parent.name!='blobs':
                    raise ValueError('Unsupported linked resource')
                journal.save(real,move=True)
            elif root in (VIDEO/'source',VOICE/'cosyvoice-source'):
                raise ValueError('Modified engine source retained: '+str(p))
            elif p.is_file():
                journal.save(p,move=True)

def upstream_files(root):
    """Read local Hugging Face metadata. ETags are either Git blobs or LFS SHA-256."""
    import re
    for folder in [root]+[p.parent.parent.parent for p in root.glob('*/.cache/huggingface/download')]:
        cache=folder/'.cache/huggingface/download'
        for meta in cache.rglob('*.metadata'):
            parts=meta.read_text(encoding='utf-8').splitlines()
            if len(parts)<2:continue
            target=folder/str(meta.relative_to(cache))[:-9]
            if not target.resolve().is_relative_to(folder.resolve()):continue
            etag=parts[1].strip()
            if re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}',etag):yield target,etag
    if root.name=='snapshots':
        for file in files(root):
            if file.is_symlink() and re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}',file.resolve().name):
                yield file,file.resolve().name

def upstream_issues(name,inventory):
    bad=[]
    count=0
    for root in resources(name,inventory.compute):
        if not root.is_dir() or name=='pack-music':continue
        for p,etag in upstream_files(root):
            inventory.cancel()
            count+=1
            if not p.is_file():
                bad.append(p.relative_to(ROOT).as_posix())
                continue
            if len(etag)==64:
                st=p.stat()
                key=(str(p),st.st_size,st.st_mtime_ns,st.st_ctime_ns)
                if key not in inventory.cache:inventory.cache[key]=inventory.hash(p)
                actual=inventory.cache[key]
            else:
                actual=inventory.hash(p,git_blob=True)
            if actual!=etag:bad.append(p.relative_to(ROOT).as_posix())
    if count:inventory.event('model_metadata_check',component=name,files=count,invalid=len(bad))
    return bad

def broken_packages(folder,cancel,inventory=None):
    """Check installed wheel RECORD hashes before adopting untracked environments."""
    import importlib.metadata,base64
    site=folder/'Lib/site-packages'
    if not site.is_dir():return []
    for package in importlib.metadata.distributions(path=[str(site)]):
        for f in package.files or ():
            if not f.hash or f.hash.mode!='sha256' or str(f).endswith('.pyc'):continue
            cancel()
            path=Path(package.locate_file(f))
            if not path.resolve().is_relative_to(site.resolve()):continue
            if not path.is_file() or base64.urlsafe_b64encode(bytes.fromhex(inventory.hash(path) if inventory else digest(path))).decode().rstrip('=')!=f.hash.value:
                return [path.relative_to(ROOT).as_posix()]
    return []
