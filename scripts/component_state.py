"""Content receipts and reversible updates for installer-owned Windows resources."""
from pathlib import Path
from contextlib import contextmanager
from tempfile import NamedTemporaryFile
import csv, hashlib, json, os, shutil, stat as modes, threading, time
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(os.environ['EMBER_TARGET']) if '--focused' in __import__('sys').argv else Path(__file__).absolute().parents[1]
TOOLS=ROOT/'.tools'
STATE=TOOLS/'setup'
VOICE=TOOLS/'voice'
MODELS=VOICE/'models'
VIDEO=TOOLS/'i2v'
IMAGE=TOOLS/'t2i'
VISUAL=TOOLS/'visual'
# Setup component -> model in ember_video/visual_models.json. Downloaded only when chosen by name.
VISUAL_MODELS={'visual-qwen-image':'qwen-image-2512','visual-wan-video':'wan2.2-i2v-a14b'}
VISUAL_CATALOG=Path(__file__).absolute().parents[1]/'ember_video/visual_models.json'
MUSIC=TOOLS/'ember-video/media/music'
# Model files stay in folders the owner selects in Ember; setup installs programs only.
OWN_FILES=False
RU_STRESS_REVISION='b78ae5ea1e62beaf138bed1865cd8c3b0b5ca855'
RU_STRESS_PROGRAM=VOICE/'venv/Lib/site-packages/ruaccent/koziev'
SKIP={'.git','.cache','__pycache__','.locks'}
def audio_manifest():
    return {k:v for k,v in json.loads((ROOT/'requirements-windows/sounds.json').read_text(encoding='utf-8')).items()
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
    if name=='espeech-runtime':return [VOICE/'espeech-venv']
    if name=='core':return [ROOT/'.venv']
    if name=='shared-audio':return [VOICE/'venv']
    if name=='video':return [VIDEO/'venv']
    if name=='dubbing':return [VOICE/'dubbing-venv']
    if name.startswith('voice-') and not name.startswith('voice-ref-'):
        return [VOICE/(name[6:]+'-venv')]
    return []

PINNED_MODELS={'model-chatterbox','model-whisper'}

def snapshot_spec(name):
    if name not in PINNED_MODELS:return None
    # Focused repair uses the current installer payload, not stale target sources.
    manifest=Path(__file__).absolute().parents[1]/'requirements-windows/snapshot-models.json'
    spec=read(manifest).get(name)
    if not isinstance(spec,dict):raise ValueError('Missing pinned model manifest: '+str(manifest)+' / '+name)
    return spec

def owned_parent(path):
    # Never traverse an installation-owned ancestor that redirects outside the root.
    for parent in path.parents:
        if parent==ROOT:return
        if parent.is_symlink() or parent.is_junction():
            raise ValueError('Linked resource directory retained: '+str(parent))
    raise ValueError('Resource outside installation: '+str(path))

def within(path, parent):
    try:
        a=os.path.normcase(os.path.realpath(path))
        b=os.path.normcase(os.path.realpath(parent))
        return os.path.commonpath((a,b))==b
    except (OSError,ValueError):return False

def snapshot_link_safe(path,root):
    owned_parent(path)
    if path.is_junction():return False
    if not path.is_symlink():return True
    # A dangling or relocated cache link is repairable, not a fatal scan error.
    blobs=root.parent.parent/'blobs'
    return not blobs.is_symlink() and not blobs.is_junction() and within(path,blobs) and path.is_file()

def snapshot_root(spec):
    return MODELS/spec['cache']/('models--'+spec['repo'].replace('/','--'))/'snapshots'/spec['revision']

def resources(name,compute):
    found=all_resources(name,compute)
    if OWN_FILES:found=[path for path in found if not path.is_relative_to(MODELS)]
    return found

def all_resources(name,compute):
    spec=snapshot_spec(name)
    if spec:return [snapshot_root(spec)]
    if name=='pack-sounds':return [ROOT/k for k in audio_manifest()]
    if name in VISUAL_MODELS:
        # Files used in place from another folder are recorded in the receipt and are not owned by setup.
        return [VISUAL/(name+'.json')]+[p for p in (VISUAL/'models'/VISUAL_MODELS[name],VISUAL/'engines') if p.is_dir() and any(files(p))]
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
        'model-he-pronunciation':[MODELS/'phonikud-1.0.int8.onnx',MODELS/'dicta-1.0.int8.onnx',MODELS/'dictabert-large-char-menaked/tokenizer.json'],
        'model-ru-stress':[MODELS/'ruaccent/dictionary',MODELS/'ruaccent/nn',RU_STRESS_PROGRAM],
        'model-hebrew-turbo':[MODELS/'ivrit-large-v3-turbo'],
        'model-hebrew-full':[MODELS/'ivrit-large-v3'],
        'video':[VIDEO/'source',VIDEO/'models/ltx',VIDEO/'models/text',VIDEO/'model-revisions.json',VIDEO/'installed.json'],
        'dubbing':[MODELS/'dubbing'],
        'pack-music':[MUSIC/hashlib.sha256(('ember-original-music-v1:'+t).encode()).hexdigest()[:32]/file
                      for t in ('Copper Ambient','Studio Pulse','Opening Light','Quiet Focus') for file in ('audio.wav','meta.json')]
    }.get(name,[])

def read_entries(name):
    return json.loads((ROOT/'requirements-windows'/(name+'.json')).read_text(encoding='utf-8-sig'))

ENHANCE_REPO = 'ResembleAI/resemble-enhance'
ENHANCE_REVISION = '4e3510ce4a8391159f665903544c5150bee7b2cb'
ENHANCE_ROOT = MODELS/'resemble-enhance'
ENHANCE_FILES = {
    'enhancer_stage2/hparams.yaml': '80c3f15bc5a5b2cacf2c698699a0f6599d62911c0d53e1d6dee895c0d7cbaeac',
    'enhancer_stage2/ds/G/latest': '37a8eec1ce19687d132fe29051dca629d164e2c4958ba141d5f4133a33f0688f',
    'enhancer_stage2/ds/G/default/mp_rank_00_model_states.pt': 'f9d035f318de3e6d919bc70cf7ad7d32b4fe92ec5cbe0b30029a27f5db07d9d6',
}
ENHANCE_CONFIG = ENHANCE_ROOT/'enhancer_stage2/hparams.yaml'
ENHANCE_UPSTREAM = ENHANCE_CONFIG.with_suffix('.upstream.yaml')
ENHANCE_RUNTIME = VOICE/'resemble-runtime'

def enhance_files():
    for key, expected in ENHANCE_FILES.items():
        path = ENHANCE_ROOT/key
        yield key, ENHANCE_UPSTREAM if path == ENHANCE_CONFIG else path, expected

def enhance_config():
    import re
    source = ENHANCE_UPSTREAM.read_text(encoding='utf-8')
    return re.sub(
        r'(fg_dir|bg_dir|rir_dir): !!python/object/apply:pathlib.PosixPath\n- data\n- (fg|bg|rir)',
        r'\1: data/\2', source
    ).encode('utf-8')

def enhance_issues(inventory):
    if OWN_FILES:return []
    bad = []
    for key, path, expected in enhance_files():
        if not inventory.verify(path, expected, category='immutable_model',
                                source=ENHANCE_REPO, revision=ENHANCE_REVISION,
                                source_path=key, manifest='scripts/component_state.py:ENHANCE_FILES'):
            bad.append(path.relative_to(ROOT).as_posix())
    if not bad and not inventory.verify(
        ENHANCE_CONFIG, hashlib.sha256(enhance_config()).hexdigest(),
        category='generated_configuration', source=str(ENHANCE_UPSTREAM),
        revision=ENHANCE_REVISION, manifest='scripts/component_state.py:enhance_config'
    ):
        bad.append(ENHANCE_CONFIG.relative_to(ROOT).as_posix())
    return bad

def repair_enhance(fetch, inventory):
    for key, path, expected in enhance_files():
        if path.is_symlink() or path.is_junction():
            raise ValueError('Refusing to repair linked model file: '+str(path))
        if path.is_file() and inventory.hash(path) == expected:
            inventory.event('asset_reused', path=str(path), bytes=path.stat().st_size)
            continue
        url = f'https://huggingface.co/{ENHANCE_REPO}/resolve/{ENHANCE_REVISION}/{key}'
        inventory.event('asset_repair_started', path=str(path), source=url)
        fetch(url, path, expected)
        inventory.event('asset_repair_completed', path=str(path), source=url)
    payload = enhance_config()
    if ENHANCE_CONFIG.is_file() and ENHANCE_CONFIG.read_bytes() == payload:
        return
    with NamedTemporaryFile(dir=ENHANCE_CONFIG.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            pending.unlink(missing_ok=True)
            raise
    try:
        os.replace(pending, ENHANCE_CONFIG)
    finally:
        pending.unlink(missing_ok=True)

def sound_issues(inventory):
    AUDIO=audio_manifest()
    if not AUDIO:
        raise ValueError('Empty bundled sound inventory')
    return [key for key, expected in AUDIO.items()
            if not inventory.verify(ROOT/key, expected, category='bundled_sound',
                                    source='embedded release payload',
                                    manifest='requirements-windows/sounds.json')]

def files(root):
    if root.is_file() or root.is_symlink():
        yield root
        return
    for base,dirs,names in os.walk(root):
        dirs[:]=[d for d in dirs if d not in SKIP and not (Path(base)/d).is_junction() and not (Path(base)/d).is_symlink()]
        for file in names:
            if not file.endswith(('.pyc','.part','.lock','.tmp','.incomplete')):
                yield Path(base)/file

# RC28 changes installer mechanics; RC27 selected the same runtime versions.
# Compare against the exact previous recipe, including every unchanged input.
RC27_RECIPE_INPUTS={
    'ember_video/install_espeech.py': '954c45b4d8e32da24622058c92f518bff41310e907b0f128f6ef3e06bad96915',
    'ember_video/install_qwen.py': '7ce3fe9956c450bc894b0476f6db60b0aef20703e3e01f9477ed4e4160a16441',
    'ember_video/install_enhance.py': 'dbcdaa0703689313141a49f163e245ac5fa98a8653b82bfbc66257fe8f1803e5',
    'ember_video/install_image_video.py': 'dcec099c49551ba51fa84fcbb891f069df10518e4f58bce27ad5164e7d8cd8f9',
    'scripts/install_hebrew_asr.py': '60f041312796151f5e6182093ad09977799798630e99a34958f3414f6ccb8d41',
    'scripts/online_setup.py': '685735e99e8db32bc8689db263b573903524417c979d960d4742c67d4d875caa',
    'scripts/component_state.py': '12a93e6a973a86eb371e479620eb75e2ec9fdebdd2d162d2c0434fe3126448bf',
}

RC28_RECIPE_INPUTS = {
    'scripts/online_setup.py': '565516cca262550fffc261aeb0ca3cb7eec1b7a681c4092aa900ad834997e5d4',
    'scripts/component_state.py': '54e1162f00c3b48b19eaf45a67828c348a4a27d0a58144e667cb181451c48092',
    'ember_video/install_enhance.py': 'db97b3336a826af5a9a5a7ceef7b92dc2692b7de2c00ee435d0bd2a7338a5d27',
}

# These two import changes avoid loading the web app during standalone installs.
# Only these exact source digests have equivalent RC30 provisioning behavior.
RECIPE_EQUIVALENTS = {
    # RC38 changes only which folder recognition reads; the pinned model revisions are unchanged.
    'f1a2787adf0c018af8d56775fcb2627e80e036a45f2bc8aa144e79b2a776f66c': 'ffb23b919fb1e77f7798bf6e44754d2799807384f49845909ae1c34c80fb8804',
    # RC37 changes only how reference voices are written; starter music is unchanged.
    'ff762bbfb6bf62b183a43b35eddcef1b23df1cc3274721b846a690707e05bb26': 'bdf71e56c80d1ba032c791f41c7b328c024a199665fa53ba63eb16df249b7bb2',
    'b5ddded4cdfa74608e3d60041d644a99cd904b5e2867701dafd4a4839e8c6c5f': '2b8524a77c0cfae906ec7c6b2d74aa8d5a8706c8f5a4a71cc9bd02ed7af4aa84',
    'ac47cfd8dcb4411914ed1669eb9d3ddf6553545897059d3c6c3634900ca1c474': 'a0706453cbb77ca161a700e028a4153811ee2859bafdfcf8de3997e3f0716a41',
}
def input_digest(path):
    actual=digest(path)
    return RECIPE_EQUIVALENTS.get(actual,actual)

def recipe(name,compute,models,legacy=False):
    if not legacy:
        inputs = {
            'model-chatterbox': ('requirements-windows/snapshot-models.json',),
            'model-whisper': ('requirements-windows/snapshot-models.json',),
            'core': ('requirements.txt',),
            'shared-audio': ('requirements-windows/voice.txt','ember_video/requirements-video.txt'),
            'espeech-runtime': ('requirements-windows/espeech.txt',),
            'voice-espeech': ('requirements-windows/espeech.txt','ember_video/install_espeech.py'),
            'voice-qwen': ('requirements-windows/qwen.txt','ember_video/install_qwen.py'),
            'voice-cosyvoice': ('requirements-windows/cosyvoice.txt',),
            'voice-enhance': ('requirements-windows/enhance.txt','ember_video/install_enhance.py'),
            'image': ('requirements-windows/text-image-manifest.json','requirements-windows/vulkan-image-manifest.json'),
            'video': ('requirements-windows/i2v.txt','ember_video/install_image_video.py','ember_video/requirements-video.txt','ember_video/image_video_models.json'),
            'dubbing': ('requirements-windows/dubbing.txt','scripts/install_dubbing.py'),
            'model-hebrew-turbo': ('scripts/install_hebrew_asr.py','ember_video/transcription.py'),
            'model-hebrew-full': ('scripts/install_hebrew_asr.py','ember_video/transcription.py'),
            'pack-music': ('scripts/setup_media_packs.py',),
            'pack-sounds': ('requirements-windows/sounds.json',),
            **{item: (VISUAL_CATALOG,) for item in VISUAL_MODELS},
        }.get(name, ())
        # Increment an individual recipe's revision when inline provisioning pins change.
        revisions = {'voice-enhance': ENHANCE_REVISION, 'voice-cosyvoice': '074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc','model-ru-stress': RU_STRESS_REVISION}
        fingerprint = [name, revisions.get(name, '1'), [input_digest(ROOT/path) for path in inputs]]
        profile = ('cuda' if compute=='cuda' else 'cpu') if name=='shared-audio' else compute if name in {'image','video'} else 'system'
        return [profile, name=='shared-audio' and 'chatterbox' in models,
                hashlib.sha256(json.dumps(fingerprint).encode()).hexdigest(),str(ROOT)]

    sources=[ROOT/'scripts/online_setup.py',ROOT/'scripts/component_state.py']
    if name=='core':sources.append(ROOT/'requirements.txt')
    elif name.startswith('pack-'):sources.extend([ROOT/'scripts/setup_media_packs.py',ROOT/'requirements-windows/sounds.json'])
    else:
        sources.extend(sorted((ROOT/'requirements-windows').glob('*.txt')))
        sources.extend(sorted((ROOT/'ember_video').glob('install_*.py')))
        sources.extend([ROOT/'ember_video/requirements-video.txt',ROOT/'ember_video/image_video_models.json',
                        ROOT/'scripts/install_dubbing.py',ROOT/'scripts/install_hebrew_asr.py',ROOT/'ember_video/transcription.py'])
        sources.extend(sorted((ROOT/'requirements-windows').glob('*manifest.json')))
    overrides = RC28_RECIPE_INPUTS if legacy == 'rc28' else RC27_RECIPE_INPUTS
    hashes=[overrides.get(p.relative_to(ROOT).as_posix()) for p in sources]
    return [compute if name!='core' else 'system',name=='shared-audio' and 'chatterbox' in models,
            hashlib.sha256(''.join(old or input_digest(p) for p,old in zip(sources,hashes)).encode()).hexdigest(),str(ROOT)]

COSY_RC30='5630dc51e296de07070e23c6039048c1c50d5c215f618928e0a589339ce59391'
def extended(path):
    value=os.path.abspath(path)
    return '\\\\?\\' + value if os.name=='nt' and not value.startswith('\\\\?\\') else value

def copy_environment(source, target):
    def ignore(folder, names):
        return [n for n in names if n.endswith('.pyc') and
                (Path(folder).name=='__pycache__' or (Path(folder)/n[:-1]).is_file())]
    try:
        shutil.copytree(extended(source),extended(target),symlinks=True,ignore=ignore)
    except BaseException:
        shutil.rmtree(extended(target),ignore_errors=True)
        raise

def change_token(path, identity):
    # Windows st_ctime is creation time. Require NTFS change time as well.
    if not identity[0] or not identity[1] or identity[2]<1048576:return None
    if os.name!='nt':return list(identity)
    import ctypes, msvcrt
    try:
        with path.open('rb') as stream:
            data=(ctypes.c_longlong*5)()
            handle=ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
            if ctypes.windll.kernel32.GetFileInformationByHandleEx(handle,0,ctypes.byref(data),40) and data[3]:
                return [*identity,data[3]]
    except OSError:pass
    return None

class Journal:
    """Record only touched resources. Keep backups until native setup commits."""
    def __init__(self,event):
        self.event=event
        self.folder=STATE/('dependency-backup-'+str(time.time_ns()))
        self.entries=[]
    def commit_component(self,mark):
        # Completed components remain usable after subsequent failures.
        del self.entries[mark:]
    def save(self,p,move=False,allow_file_link=False):
        if any(p==item[0] for item in self.entries):return
        if allow_file_link:
            owned_parent(p)
        if p.is_junction() or (p.is_symlink() and not (allow_file_link and move)):
            raise ValueError('Cannot replace linked dependency: '+str(p))
        dest=self.folder/str(time.time_ns())
        self.folder.mkdir(parents=True,exist_ok=True)
        exists=os.path.lexists(p)
        if exists:
            if not move and p.is_dir():copy_environment(p,dest)
            elif not move:shutil.copy2(p,dest)
        persist(self.folder/'journal.json',[[str(x.relative_to(ROOT)),y.name,z]
                for x,y,z in self.entries+[(p,dest,exists)]])
        if exists and move:os.replace(p,dest)
        self.entries.append((p,dest,exists))
        self.event('rollback_saved',path=str(p),backup=str(dest),existing=exists)
    def restore(self,mark=0):
        errors=[]
        while len(self.entries)>mark:
            p,dest,exists=self.entries.pop()
            try:
                if exists and not os.path.lexists(dest):raise FileNotFoundError(str(dest))
                displaced=None
                if os.path.lexists(p):
                    displaced=dest.with_name(dest.name+'.failed-'+str(time.time_ns()))
                    os.replace(p,displaced)
                if exists:
                    try:os.replace(dest,p)
                    except OSError:
                        if displaced and not os.path.lexists(p):os.replace(displaced,p)
                        raise
                persist(dest.with_name(dest.name+'.restored.json'),{'path':str(p.relative_to(ROOT))})
                self.event('rollback_restored',path=str(p))
            except OSError as exc:
                errors.append(str(p));self.event('rollback_failed',path=str(p),error=str(exc))
        if errors:raise RuntimeError('Recovery required: '+str(self.folder))

class Inventory:
    def __init__(self,compute,models,event,cancel):
        self.compute,self.models,self.event,self.cancel=compute,models,event,cancel
        self.damage={}
        self.snapshot_metadata={}
        self.cache={}
        self.tokens={}
        self.saved={}
        self.prior_hits=0
        self.saved_bytes=0
        self.component=''
        self.checked_files=0
        self.checked_bytes=0
        self.repeated_checks=0
        self.unique_paths=set()
        self.scan_seconds=0.0
        self.initial_stats={}
        self.phase='preflight'
        self.last_progress=0
        self.gate=threading.RLock()
        self.measured=0
    def progress(self,path,amount=0,done=False,force=False):
        self.cancel()
        with self.gate:self.report(path,amount,done,force)
    def report(self,path,amount,done,force):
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
    @contextmanager
    def measuring(self):
        with self.gate:
            if not self.measured:self.measure_started=time.monotonic()
            self.measured+=1
        try:
            yield
        finally:
            with self.gate:
                self.measured-=1
                if not self.measured:self.scan_seconds+=time.monotonic()-self.measure_started

    @staticmethod
    def identity(stat):
        return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)

    def hash(self,path,git_blob=False):
        self.progress(path)
        before = self.identity(path.stat())
        self.initial_stats.setdefault(path, before)
        key = (path, git_blob)
        if key in self.cache and self.cache[key][0] == before and (
                path not in self.tokens or self.tokens[path]==change_token(path,before)):
            self.repeated_checks += 1
            return self.cache[key][1]
        token=change_token(path,before) if not git_blob else None
        if token and path in self.saved and self.saved[path][0]==token and self.identity(path.stat())==before and change_token(path,before)==token:
            result=self.saved[path][1]
            self.prior_hits+=1
            self.saved_bytes+=before[2]
            self.tokens[path]=token
            self.cache[key]=(before,result)
            return result
        self.tokens.pop(path,None)
        with self.measuring():
            result = self.read_hash(path, git_blob, before[2])
        if self.identity(path.stat()) != before:
            raise ValueError('Component file changed during verification: ' + str(path))
        self.cache[key] = (before, result)
        if token:
            if change_token(path,before)!=token:raise ValueError('Changed during verification: '+str(path))
            self.tokens[path]=token
        self.unique_paths.add(path)
        return result

    def verify(self, path, expected, *, category, source, manifest, revision=None,
               source_path=None, git_blob=False, expected_size=None):
        try:stat=path.stat()
        except OSError:stat=None
        if stat and not modes.S_ISREG(stat.st_mode):stat=None
        self.initial_stats.setdefault(path, self.identity(stat) if stat else None)
        actual = self.hash(path, git_blob) if stat else None
        if actual == expected and (expected_size is None or stat.st_size == expected_size):
            return True
        text_format = None
        if stat and stat.st_size <= 1024**2 and path.suffix.lower() in {'.txt', '.yaml', '.json', '.ini'}:
            data = path.read_bytes()
            text_format = dict(
                bom='utf-8' if data.startswith(b'\xef\xbb\xbf') else
                    'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else None,
                crlf=data.count(b'\r\n'), lf=data.count(b'\n')-data.count(b'\r\n'),
                cr=data.count(b'\r')-data.count(b'\r\n')
            )
        original = self.initial_stats[path]
        self.event('integrity_mismatch', component=self.component, phase=self.phase,
                   path=str(path), relative_path=path.relative_to(ROOT).as_posix(),
                   category=category, expected=expected, actual=actual,
                   algorithm='git_blob_sha1' if git_blob else 'sha256',
                   expected_size=expected_size, actual_size=stat.st_size if stat else None,
                   mtime_ns=stat.st_mtime_ns if stat else None, existed=original is not None,
                   modified=original != (self.identity(stat) if stat else None),
                   source=source, source_path=source_path, revision=revision,
                   manifest=manifest, text_format=text_format)
        return False

    def read_hash(self,path,git_blob,size):
        h=(hashlib.sha1(('blob '+str(size)+chr(0)).encode(),usedforsecurity=False)
           if git_blob else hashlib.sha256())
        with path.open('rb') as source:
            for block in iter(lambda:source.read(1024*1024),b''):
                h.update(block)
                self.progress(path,len(block))
        self.progress(path,done=True)
        return h.hexdigest()
    def hash_all(self,paths):
        """Hash several files at once. Opening many small files costs more than reading them."""
        paths=list(paths)
        with ThreadPoolExecutor(1 if os.environ.get('EMBER_SETUP_LOW_RESOURCE') else 4) as pool:
            try:return list(zip(paths,pool.map(self.hash,paths)))
            except BaseException:
                pool.shutdown(wait=True,cancel_futures=True)
                raise
    def scan(self,name):
        spec=snapshot_spec(name)
        if spec:
            root=snapshot_root(spec)
            result={}
            for relative in snapshot_metadata(name,self):
                p=root/relative
                if not snapshot_link_safe(p,root):raise ValueError('Unverified snapshot link: '+str(p))
                result[p.relative_to(ROOT).as_posix()]=self.hash(p)
            return result
        roots=envs(name)+resources(name,self.compute)
        result={}
        for root in roots:
            if root in envs(name):
                cfg=root/'pyvenv.cfg'
                if not (root/'Scripts/python.exe').is_file() or not cfg.is_file():raise ValueError('Missing environment '+str(root))
                info=dict(x.split(' = ',1) for x in cfg.read_text(encoding='utf-8',errors='replace').splitlines() if ' = ' in x)
                if (not info.get('version','').startswith('3.12.') or not (Path(info.get('home',''))/'python.exe').is_file()
                        or info.get('include-system-site-packages','false').strip().lower()!='false'):
                    raise ValueError('Incompatible Python '+str(root))
            before=len(result)
            for p,value in self.hash_all(files(root)):result[p.relative_to(ROOT).as_posix()]=value
            if before==len(result):raise ValueError('Missing component files: '+str(root))
        return result
    def ready(self,name,prior):
        self.component=name
        self.progress(name,force=True)
        self.phase='preflight'
        if name in PINNED_MODELS:
            # Pinned upstream content is stronger evidence than a legacy local receipt.
            self.damage[name]=pinned_snapshot_issues(name,self)
            return not self.damage[name]
        if name=='pack-sounds':
            self.damage[name]=sound_issues(self)
            return not self.damage[name]
        if not isinstance(prior,dict) or not isinstance(prior.get('files'),dict) or not prior.get('files'):
            self.damage[name]=upstream_issues(name,self)
            for folder in envs(name):
                self.damage[name].extend(broken_packages(folder,self.cancel,self))
            if self.damage[name]:self.event('legacy_damage',component=name,files=self.damage[name])
            if self.damage[name]:return False
            return self.adopt(name)
        try:
            saved_tokens=prior.get('tokens')
            for key,token in (saved_tokens if isinstance(saved_tokens,dict) else {}).items():
                if key in prior['files'] and isinstance(token,list):
                    self.saved[ROOT/key]=(token,prior['files'][key])
            actual=self.scan(name)
            owned = prior['files']
            if name in ('voice-enhance', 'voice-cosyvoice'):
                prefix = (VOICE/'espeech-venv').relative_to(ROOT).as_posix() + '/'
                owned = {key: value for key, value in owned.items() if not key.startswith(prefix)}
            if OWN_FILES:
                models = MODELS.relative_to(ROOT).as_posix() + '/'
                owned = {key: value for key, value in owned.items() if not key.startswith(models)}
            bad = [key for key, value in owned.items() if actual.get(key) != value]
            for key in bad:
                self.verify(ROOT/key, owned[key], category='component_receipt',
                            source='prior installation', manifest='component-receipts')
            if name=='voice-enhance':
                bad.extend(enhance_issues(self))
            if snapshot_spec(name) and prior.get('recipe')!=recipe(name,self.compute,self.models):
                bad.extend(pinned_snapshot_issues(name,self))
            current=recipe(name,self.compute,self.models)
            old=prior.get('recipe')
            comparable=list(old) if isinstance(old,list) else old
            if name=='shared-audio' and isinstance(comparable,list) and len(comparable)==4 and comparable[0] in ('amd','intel','generic','cpu'):
                comparable[0]='cpu'
            compatible=comparable==current
            if not compatible and name=='shared-audio' and 'chatterbox' not in self.models:
                compatible=comparable==recipe(name,self.compute,{'chatterbox'})
            if not compatible and not getattr(self,'focused',False):
                compatible=old in (recipe(name,self.compute,self.models,legacy=True),
                                   recipe(name,self.compute,self.models,legacy='rc28'))
            if not compatible and name=='voice-cosyvoice' and current[2]==COSY_RC30:
                # Exact historical release inputs only. Never accept an unknown pin set.
                compatible=(old==[self.compute,False,'83d4f472bf71a626afb1851fb97a8593051845d90c20e96084d22cd0ff5b0b5c',str(ROOT)]
                    and digest(ROOT/'requirements-windows/cosyvoice.txt')=='23eff00c8e234e33c0e6bd3a77fec3f11be483fef81c70f0113a336b9e1e75ea')
            if compatible and old!=current and not bad and name!='shared-audio':
                for folder in envs(name):bad.extend(broken_packages(folder,self.cancel,self))
            if not compatible and not bad and name in ('core','shared-audio','espeech-runtime'):
                # A recipe input can change without changing installed target packages.
                compatible=self.adopt(name)
            if not compatible:
                self.event('recipe_mismatch',component=name,previous=old,expected=current)
            self.damage[name]=bad
            self.event('integrity_check',component=name,checked=len(actual),changed_or_missing=bad,count=len(bad),recipe_compatible=compatible)
            return not bad and compatible
        except InterruptedError:raise
        except (OSError,ValueError) as exc:
            self.event('inventory_incomplete',component=name,error=str(exc))
            return False
    def adopt(self,name):
        """Adopt legacy content only with target package or upstream evidence.

        No application-version equality is required. Unknown legacy components
        keep the normal reconciler rather than being trusted by directory name.
        """
        from importlib import metadata
        import re
        manifests={
            'core':('requirements.txt',),
            'shared-audio':('requirements-windows/voice.txt','ember_video/requirements-video.txt'),
            'espeech-runtime':('requirements-windows/espeech.txt',),
        }
        requirements=manifests.get(name)
        environments=envs(name)
        if requirements:
            for folder in environments:
                if not (folder/'Scripts/python.exe').is_file():return False
                pins={re.sub(r'[-_.]+','-',d.metadata.get('Name','')).lower():d.version
                      for d in metadata.distributions(path=[str(folder/'Lib/site-packages')])}
                expected=[]
                for relative in requirements:
                    expected.extend(line.strip() for line in (ROOT/relative).read_text(encoding='utf-8-sig').splitlines()
                                    if line.strip() and not line.lstrip().startswith('#'))
                if name=='shared-audio':
                    expected=[x for x in expected if not x.lower().startswith(('torch==','torchaudio==','torchvision==','pytest==','pytest-asyncio==','pip=='))
                              and ('chatterbox' in self.models or not x.lower().startswith('chatterbox-tts=='))]
                    suffix='+cu124' if self.compute=='cuda' else '+cpu'
                    expected+=['torch==2.6.0'+suffix,'torchaudio==2.6.0'+suffix]
                for requirement in expected:
                    match=re.fullmatch(r'([A-Za-z0-9_.-]+)(?:\[[^]]+\])?==([^\s;]+)',requirement)
                    if not match or pins.get(re.sub(r'[-_.]+','-',match[1]).lower())!=match[2]:return False
                if broken_packages(folder,self.cancel,self):return False
        elif snapshot_spec(name):
            if upstream_issues(name,self):return False
        elif name.startswith('model-'):
            roots=resources(name,self.compute)
            if not roots:return False
            for root in roots:
                if not root.is_dir():return False
                evidence=list(upstream_files(root))
                if not evidence:return False
                if not any(p.suffix in ('.safetensors','.bin','.pt','.onnx') for p in files(root)):return False
                for path,etag in evidence:
                    if not self.verify(path,etag,category='legacy_upstream',source='Hugging Face',
                                       manifest='snapshot metadata',git_blob=len(etag)==40):return False
        else:
            return False
        self.event('legacy_adopted',component=name,method='target_dependencies_and_upstream_content',
                   application_version_independent=True)
        return True

    def capture(self,name):
        self.component=name
        self.progress(name,force=True)
        self.phase='capture'
        if name=='pack-sounds':
            bad=sound_issues(self)
            if bad:raise ValueError('Bundled sounds failed SHA-256: '+str(bad))
            return dict(recipe=recipe(name,self.compute,self.models),files=audio_manifest())
        data=self.scan(name)
        mismatches=upstream_issues(name,self)
        for folder in envs(name):
            mismatches.extend(broken_packages(folder,self.cancel,self))
        if mismatches:raise ValueError('Component integrity mismatch: '+str(mismatches))
        self.event('receipt_saved',component=name,verified_files=len(data),method='local_sha256')
        return dict(recipe=recipe(name,self.compute,self.models),files=data)

def prepare(name,inventory,journal,preserve=()):
    # Pinned files are staged, verified and journaled individually by their provisioner.
    if name in PINNED_MODELS:return
    damaged=set(inventory.damage.get(name,[]))
    for folder in envs(name):
        if folder in preserve:continue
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
        if name=='pack-sounds' or (name=='voice-enhance' and root==ENHANCE_ROOT):continue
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

def snapshot_metadata(name, inventory):
    """Use the pinned repository's Git/LFS content metadata, never Xet/cache ETags."""
    import fnmatch, re, urllib.request
    if name in inventory.snapshot_metadata:return inventory.snapshot_metadata[name]
    spec=snapshot_spec(name)
    url='https://huggingface.co/api/models/'+spec['repo']+'/revision/'+spec['revision']+'?blobs=true'
    inventory.cancel()
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/json'}),timeout=60) as response:
        raw=response.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:raise ValueError('Model metadata exceeds limit')
    info=json.loads(raw)
    if info.get('sha')!=spec['revision']:raise ValueError('Unexpected model revision')
    result={}
    for row in info.get('siblings',[]):
        path=row.get('rfilename','')
        if not any(fnmatch.fnmatchcase(path,pattern) for pattern in spec['patterns']):continue
        if not path or '\\' in path or ':' in path or any(p in ('','.','..') for p in path.split('/')):
            raise ValueError('Invalid model metadata path')
        lfs=row.get('lfs')
        pinned=spec['sha256'].get(path)
        expected=pinned or (lfs.get('sha256') if isinstance(lfs,dict) else row.get('blobId'))
        size=lfs.get('size') if isinstance(lfs,dict) else row.get('size')
        git_blob=not pinned and lfs is None
        if pinned and isinstance(lfs,dict) and lfs.get('sha256') not in (None,pinned):
            raise ValueError('Upstream SHA-256 differs from release manifest: '+path)
        if not isinstance(expected,str) or not re.fullmatch('[0-9a-f]{40}' if git_blob else '[0-9a-f]{64}',expected) or not isinstance(size,int) or size<0:
            raise ValueError('No authoritative content hash/size: '+path)
        if path in result:raise ValueError('Duplicate model metadata path')
        result[path]=(expected,size,git_blob)
    if not (set(spec['required'])|set(spec['sha256']))<=result.keys():raise ValueError('Required model files absent from pinned revision')
    inventory.snapshot_metadata[name]=result
    return result

def pinned_snapshot_issues(name,inventory):
    spec=snapshot_spec(name)
    root=snapshot_root(spec)
    bad=[]
    for relative,(expected,size,git_blob) in snapshot_metadata(name,inventory).items():
        inventory.cancel()
        path=root/relative
        if not snapshot_link_safe(path,root):
            inventory.event('snapshot_link_repair_needed',component=name,path=str(path))
            bad.append(path.relative_to(ROOT).as_posix())
            continue
        try:
            valid=inventory.verify(path,expected,category='upstream_model',source=spec['repo'],
                manifest='pinned Hugging Face Git/LFS metadata',revision=spec['revision'],
                source_path=relative,git_blob=git_blob,expected_size=size)
        except OSError as exc:
            inventory.event('snapshot_file_unreadable',component=name,path=str(path),error=str(exc))
            valid=False
        if not valid:bad.append(path.relative_to(ROOT).as_posix())
    inventory.event('model_metadata_check',component=name,files=len(snapshot_metadata(name,inventory)),invalid=len(bad))
    return bad

def upstream_issues(name,inventory):
    if snapshot_spec(name):return pinned_snapshot_issues(name,inventory)
    if name=='voice-enhance':return enhance_issues(inventory)
    bad=[]
    count=0
    for root in resources(name,inventory.compute):
        if not root.is_dir() or name=='pack-music':continue
        for p,etag in upstream_files(root):
            inventory.cancel()
            count+=1
            if not inventory.verify(p, etag, category='upstream_model', source='Hugging Face',
                                    manifest='snapshot cache metadata', git_blob=len(etag)==40):
                bad.append(p.relative_to(ROOT).as_posix())
    if count:inventory.event('model_metadata_check',component=name,files=count,invalid=len(bad))
    return bad

def broken_packages(folder,cancel,inventory=None):
    """Check installed wheel RECORD hashes before adopting untracked environments."""
    import importlib.metadata,base64
    # A bounded increase also fits the 32-bit C long used by Windows Python 3.12.
    if csv.field_size_limit()<1024**2:csv.field_size_limit(1024**2)
    site=folder/'Lib/site-packages'
    if not site.is_dir():return []
    damage=[]
    base=os.path.realpath(folder)
    parents={}
    def listing(path):
        # Resolve and list each directory once instead of querying every file several times.
        parent=os.path.dirname(path)
        if parent not in parents:
            try:
                with os.scandir(parent) as entries:links={os.path.normcase(e.name):e.is_symlink() for e in entries}
            except OSError:links={}
            parents[parent]=within(parent,base),links
        return parents[parent]
    def inside(path):
        path=os.path.normpath(path);valid,links=listing(path)
        return valid and (not links.get(os.path.normcase(os.path.basename(path))) or within(path,base))
    for package in importlib.metadata.distributions(path=[str(site)]):
        metadata=Path(package._path)
        record=metadata/'RECORD'
        entries=[]
        cancel()
        try:
            if metadata.name.endswith('.dist-info'):
                with record.open(encoding='utf-8',newline='') as source:
                    for row in csv.reader(source,strict=True):
                        if len(row)!=3 or not row[0] or any(ord(ch)<32 for ch in row[0]):
                            raise csv.Error('Invalid wheel RECORD row')
                        candidate=Path(row[0])
                        if candidate.is_absolute() or candidate.drive or not inside(site/candidate):
                            raise csv.Error('Wheel RECORD path escapes the environment')
                        entries.append((site/candidate,row[1],row[2]))
            else:entries=[(Path(package.locate_file(f)),'%s=%s'%(f.hash.mode,f.hash.value) if f.hash else '',f.size or '') for f in package.files or ()]
            source_name,source_version=package.metadata.get('Name'),package.version  # parsed on every access
            if metadata.name.endswith('.dist-info') and not entries:
                raise csv.Error('Empty wheel RECORD')
        except InterruptedError:
            raise
        except (csv.Error,OSError,ValueError,RuntimeError) as exc:
            if inventory:inventory.event('wheel_record_invalid',component=inventory.component,path=str(record),error_type=type(exc).__name__,error=str(exc))
            damage.append(record.relative_to(ROOT).as_posix())
            continue
        for path,value,size in entries:
            if not value.startswith('sha256=') or path.name.endswith('.pyc') or not inside(path):continue
            # An absent file is not listed, as in importlib.metadata.
            normal=os.path.normpath(path)
            if os.path.normcase(os.path.basename(normal)) not in listing(normal)[1]:continue
            cancel()
            value=value[7:]
            expected=base64.urlsafe_b64decode(value+'='*(-len(value)%4)).hex()
            valid=(inventory.verify(path, expected, category='python_package', source=source_name,
                                    revision=source_version, manifest=str(record), expected_size=int(size) if size else None)
                   if inventory else path.is_file() and digest(path)==expected)
            if not valid:
                damage.append(path.relative_to(ROOT).as_posix())
    return damage

