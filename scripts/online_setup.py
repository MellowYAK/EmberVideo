"""Online Windows installer; provisions dependencies, never starts Ember."""
import argparse,hashlib,json,os,shutil,subprocess,sys,urllib.request,venv,zipfile,time,threading,queue,datetime,importlib.metadata,traceback,re
from pathlib import Path
ROOT=Path(os.path.abspath(__file__)).parents[1]
if os.name=='nt':
    import ctypes
    for candidate in (ROOT,ROOT.resolve()):
        if ctypes.windll.kernel32.GetDriveTypeW(str(Path(candidate.anchor)))!=3:
            raise SystemExit('Ember Video requires a local fixed disk, not a network share.')
TOOLS=ROOT/'.tools'
VOICE=TOOLS/'voice'
MODELS=VOICE/'models'
LOCKS=ROOT/'requirements-windows'
OPTIONS=('audio','dubbing','image','video','training')
STATE=TOOLS/'setup'
CURRENT_STAGE='initializing'
CANCEL=STATE/'cancel.request'
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
def event(kind,**data):
    STATE.mkdir(parents=True,exist_ok=True)
    with (STATE/'install-events.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps(dict(timestamp=utc(),stage=CURRENT_STAGE,event=kind,**data),ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
def checkpoint(status,**data):
    atomic(STATE/'current-operation.json',dict(timestamp=utc(),stage=CURRENT_STAGE,status=status,**data))
def _packages():
    result={}
    for folder in [ROOT/'.venv']+list(VOICE.glob('*venv')):
        site=folder/'Lib/site-packages'
        if not site.exists():continue
        result[str(folder.relative_to(ROOT))]=sorted([{'name':d.metadata.get('Name','unknown'),'version':d.version} for d in importlib.metadata.distributions(path=[str(site)])],key=lambda x:x['name'].lower())
    atomic(STATE/'installed-packages.json',dict(timestamp=utc(),note='Distribution metadata observed; not an inference or import test',environments=result))
def packages():
    try:_packages()
    except Exception as exc:print('Package inventory warning: '+str(exc),flush=True)

def check_cancel():
    if CANCEL.exists():raise InterruptedError('Installation stop requested by user')
def require_space(path,minimum=512*1024**2):
    import shutil
    free=shutil.disk_usage(path).free
    if free<minimum:raise OSError(112,f'Insufficient disk space: {free/1024**3:.2f} GiB free; free space and repair.')
def run(*args,limit=7200):
    check_cancel()
    require_space(ROOT)
    args=[str(x) for x in args]
    # Commands are local installer operations. Never persist credentials in URLs.
    display=re.sub(r'(https?://)[^/\s@]+@',r'\1[redacted]@',subprocess.list2cmdline(args))
    print('EMBER_OPERATION: '+display,flush=True)
    print('> '+display,flush=True);event('command_started',command=display,timeout_seconds=limit)
    checkpoint('running',command=display,last_output=None)
    start=last=time.monotonic();last_message=None;last_notice=0
    proc=subprocess.Popen(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1)
    lines=queue.Queue()
    def reader():
        try:
            for line in proc.stdout:lines.put(line.rstrip('\r\n'))
        finally:lines.put(None)
    threading.Thread(target=reader,daemon=True).start()
    try:
        while True:
            check_cancel()
            now=time.monotonic()
            if now-start>limit:raise TimeoutError('Command exceeded '+str(limit)+' seconds: '+display)
            try:line=lines.get(timeout=1)
            except queue.Empty:
                if now-last>=60 and now-last_notice>=30:
                    last_notice=now;quiet=int(now-last)
                    print('EMBER_WAIT: '+str(quiet)+'s without child output; process has not exited. Last: '+str(last_message or '(none)'),flush=True)
                    checkpoint('waiting_for_output',command=display,seconds_without_output=quiet,last_output=last_message,pid=proc.pid)
                    event('waiting_for_output',seconds=quiet,command=display,last_output=last_message)
                continue
            if line is None:
                if proc.poll() is not None:break
                while proc.poll() is None:
                    check_cancel()
                    if time.monotonic()-start>limit:raise TimeoutError('Command exceeded time limit: '+display)
                    time.sleep(1)
                break
            print(line,flush=True)
            if line.strip():
                last=time.monotonic();last_message=line[-2000:]
                checkpoint('running',command=display,last_output=last_message,pid=proc.pid)
        if proc.returncode!=0:raise subprocess.CalledProcessError(proc.returncode,args)
        event('command_completed',command=display,exit_code=proc.returncode,seconds=round(time.monotonic()-start,1))
        checkpoint('completed',command=display,exit_code=proc.returncode)
    except BaseException as exc:
        print('EMBER_DIAG: '+CURRENT_STAGE+': '+type(exc).__name__+': '+str(exc)+'; last output: '+str(last_message or '(none)'),flush=True)
        if proc.poll() is None:
            # Only the subprocess started here, and its descendants, are targeted.
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        event('command_failed',command=display,error_type=type(exc).__name__,error=str(exc),exit_code=proc.returncode,last_output=last_message)
        checkpoint('interrupted' if isinstance(exc,InterruptedError) else 'failed',command=display,error=str(exc),last_output=last_message,exit_code=proc.returncode)
        try:packages()
        except Exception as e:print('Package inventory unavailable: '+str(e),flush=True)
        raise
def env(folder):
    exe=folder/'Scripts/python.exe'
    check_cancel()
    if not exe.is_file():
        event('venv_creation_started',path=str(folder));checkpoint('creating_environment',path=str(folder))
        venv.EnvBuilder(with_pip=True).create(folder)
        event('venv_created',path=str(folder))
    else:event('venv_reused',path=str(folder))
    return exe
def pip(py,*args,limit=7200):
    def local_arg(value):
        if isinstance(value,Path):
            try:return str(value.relative_to(ROOT))
            except ValueError:return str(value)
        return value
    run(py,'-m','pip','--disable-pip-version-check','--no-input','--timeout','60','--retries','3','--log',local_arg(STATE/'pip-detail.log'),'install','--progress-bar','off',*(local_arg(x) for x in args),limit=limit)
    packages()
def installed_pins(py):
    site=py.parent.parent/'Lib/site-packages'
    return {re.sub(r'[-_.]+','-',d.metadata.get('Name','')).lower():d.version for d in importlib.metadata.distributions(path=[str(site)])}

def missing_pins(py,lines):
    actual=installed_pins(py)
    missing=[]
    for line in lines:
        m=re.fullmatch(r'([A-Za-z0-9_.-]+)==([^\s;]+)',line.strip())
        if m and actual.get(re.sub(r'[-_.]+','-',m[1]).lower())==m[2]:
            print('Reusing '+line,flush=True)
        else:missing.append(line)
    return missing

def locks(py,name,skip=()):
    excluded=set(skip)|{'pip','pytest','pytest-asyncio','torch','torchaudio','torchvision'}
    lines=[s for s in (LOCKS/(name+'.txt')).read_text(encoding='utf-8-sig').splitlines() if s.strip() and not s.lstrip().startswith('#') and s.split('==')[0].lower().replace('_','-') not in excluded]
    lines=missing_pins(py,lines)
    # docopt is a tiny legacy source-only distribution. Avoid its extra isolated
    # build environment by installing known build tools into the Ember venv first.
    if any(re.match(r'^docopt==0[.]6[.]2$',line.strip(),re.I) for line in lines):
        print('Preparing local build tools for docopt 0.6.2',flush=True)
        pip(py,'setuptools==78.1.0','wheel==0.45.1',limit=900)
        pip(py,'--no-deps','--no-build-isolation','docopt==0.6.2',limit=900)
        lines=[line for line in lines if not re.match(r'^docopt==0[.]6[.]2$',line.strip(),re.I)]
    # Whisper's legacy source build must not depend on the newest isolated setuptools.
    whisper=[line for line in lines if line.strip().lower()=='openai-whisper==20231117']
    if whisper:
        pip(py,'setuptools==80.9.0','wheel==0.45.1',limit=900)
        pip(py,'--no-deps','--no-build-isolation',*whisper,limit=900)
        lines=[line for line in lines if line not in whisper]
    file=TOOLS/'setup'/('requirements-'+name+'.txt')
    file.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if lines:pip(py,'--no-deps','-r',file)
def link(py,paths):
    (py.parent.parent/'Lib/site-packages/ember_runtime.pth').write_text('\n'.join(str(p.resolve()) for p in paths)+'\n',encoding='utf-8')
def fetch(url,dest,digest=None):
    dest.parent.mkdir(parents=True,exist_ok=True)
    def sha(p):
        with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    if dest.is_file() and dest.stat().st_size>0 and (not digest or sha(dest)==digest):
        event('download_reused',file=str(dest),bytes=dest.stat().st_size);return dest
    tmp=dest.with_name(dest.name+'.part')
    check_cancel();event('download_started',file=str(dest),url=url)
    checkpoint('downloading',file=str(dest),url=url,bytes=0)
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'EmberVideo-Setup'}),timeout=120) as src,tmp.open('wb') as out:
        total=src.headers.get('Content-Length');done=0;last=started=time.monotonic()
        print('EMBER_OPERATION: Download '+dest.name,flush=True)
        while True:
            check_cancel();chunk=src.read(1024*1024)
            if not chunk:break
            out.write(chunk);done+=len(chunk)
            if time.monotonic()-last>=5:
                print('Downloading '+dest.name+': '+str(done)+' / '+str(total or 'unknown')+' bytes',flush=True)
                if total and total.isdigit() and done:
                    seconds=int(max(0,(int(total)-done)*(time.monotonic()-started)/done))
                    print('EMBER_ETA: '+str(datetime.timedelta(seconds=seconds)),flush=True)
                checkpoint('downloading',file=str(dest),bytes=done,total=total);last=time.monotonic()
        out.flush();os.fsync(out.fileno())
    print('EMBER_ETA: ',flush=True)
    event('download_received',file=str(dest),bytes=done,total=total)
    if digest and sha(tmp)!=digest:raise RuntimeError('Hash mismatch: '+dest.name)
    os.replace(tmp,dest);event('download_completed',file=str(dest),bytes=done,hash_verified=bool(digest));return dest
def snapshot(py,repo,revision=None,dest=None,cache=None,patterns=None):
    require_space(ROOT)
    opts={'repo_id':repo}
    if revision:opts['revision']=revision
    if dest:opts['local_dir']=str(dest)
    if cache:opts['cache_dir']=str(cache)
    if patterns:opts['allow_patterns']=patterns
    run(py,'-c','import json,sys;from huggingface_hub import snapshot_download;snapshot_download(**json.loads(sys.argv[1]))',json.dumps(opts))
def core():
    py=env(ROOT/'.venv')
    if missing_pins(py,[x for x in (ROOT/'requirements.txt').read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.startswith('#')]):
        pip(py,'-r',ROOT/'requirements.txt')
    else:print('Reusing core packages',flush=True)
    for name in ('voice','ember-video','services','setup'):(TOOLS/name).mkdir(parents=True,exist_ok=True)
    config=TOOLS/'services/runtime.json'
    if not config.exists() and not (TOOLS/'services/host.json').exists():config.write_text('{"public_url":"http://127.0.0.1:8893"}\n',encoding='utf-8')
EXTRAS=set(os.environ.get('EMBER_EXTRAS','v1,chatterbox,espeech,cosyvoice,qwen,enhance,he,asr').split(','))
def base_audio(cuda):
    py=env(VOICE/'venv')
    suffix='+cu124' if cuda else '+cpu'
    if missing_pins(py,['torch==2.6.0'+suffix,'torchaudio==2.6.0'+suffix]):
        pip(py,'torch==2.6.0'+suffix,'torchaudio==2.6.0'+suffix,'--index-url','https://download.pytorch.org/whl/'+('cu124' if cuda else 'cpu'))
    locks(py,'voice',('torch','torchaudio'))
    pip(py,'--no-deps','-r',ROOT/'ember_video/requirements-video.txt')
    if 'asr' in EXTRAS:snapshot(py,'Systran/faster-whisper-small',cache=MODELS/'whisper')
    if 'chatterbox' in EXTRAS:snapshot(py,'ResembleAI/chatterbox',patterns=['*.safetensors','*.pt','*.json','*.model','*.txt','README.md','LICENSE*'])
    if 'he' in EXTRAS:fetch('https://huggingface.co/thewh1teagle/phonikud-onnx/resolve/b806189fe1fc0085b1012b7560ffb5e8ecfd72a2/phonikud-1.0.int8.onnx',MODELS/'phonikud-1.0.int8.onnx','113afb58d3140502aa1e7691cdc6b240b56cf97e5852fc870e1a7fb5a400dd62')
    if 'he' in EXTRAS:fetch('https://github.com/thewh1teagle/dicta-onnx/releases/download/model-files-v1.0/dicta-1.0.int8.onnx',MODELS/'dicta-1.0.int8.onnx')
    return py
def voice_engine(py,name):
    base=VOICE/'venv/Lib/site-packages'
    paths={'espeech':[base],'cosyvoice':[VOICE/'espeech-venv/Lib/site-packages',base],
           'qwen':[base],'enhance':[VOICE/'espeech-venv/Lib/site-packages',base,VOICE/'resemble-runtime']}
    exe=env(VOICE/(name+'-venv'));link(exe,paths[name]);locks(exe,name)
    if name!='cosyvoice':
        run(py,ROOT/('ember_video/install_'+name+'.py'))
        return
    folder=VOICE/'cosyvoice-source'
    if not folder.exists():run('git','clone','--no-checkout','https://github.com/QwenAudio/CosyVoice.git',folder)
    run('git','-C',folder,'checkout','--detach','074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc')
    run('git','-C',folder,'submodule','update','--init','--recursive')
    snapshot(py,'FunAudioLLM/Fun-CosyVoice3-0.5B-2512','29e01c4e8d000f4bcd70751be16fa94bf3d85a18',MODELS/'Fun-CosyVoice3-0.5B-2512')
def dubbing(py):
    exe=env(VOICE/'dubbing-venv');link(exe,[VOICE/'venv/Lib/site-packages']);locks(exe,'dubbing')
    run(py,ROOT/'scripts/install_hebrew_asr.py');run(py,ROOT/'scripts/install_hebrew_asr.py','--full')
    run(py,ROOT/'scripts/install_dubbing.py')
def vulkan_release():
    # Publisher digest obtained from GitHub expanded-assets for master-1025-8ee08e3.
    # No release API or mutable latest selection is needed during installation.
    local=LOCKS/'vulkan-image-manifest.json'
    return json.loads(local.read_text(encoding='utf-8-sig'))

def image(compute):
    runtime=TOOLS/'t2i';runtime.mkdir(parents=True,exist_ok=True)
    entries=json.loads((LOCKS/'text-image-manifest.json').read_text(encoding='utf-8-sig'))
    if compute!='cuda':entries=vulkan_release()+[e for e in entries if e['kind']=='model']
    for entry in entries:
        if entry['kind']=='runtime':
            archive=fetch(entry['url'],runtime/'downloads'/entry['name'],entry['sha256'])
            target=runtime/('bin-cuda' if compute=='cuda' else 'bin-vulkan');target.mkdir(exist_ok=True)
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    if not (target/info.filename).resolve().is_relative_to(target.resolve()):raise ValueError('Unsafe archive')
                z.extractall(target)
        else:fetch(entry['url'],runtime/entry['name'],entry['sha256'])
    binary_dir=runtime/('bin-cuda' if compute=='cuda' else 'bin-vulkan')
    exe=binary_dir/'sd-cli.exe'
    if not exe.exists():
        candidates=list(binary_dir.rglob('sd-cli.exe'))
        if not candidates:raise FileNotFoundError('sd-cli.exe')
        for f in candidates[0].parent.iterdir():
            if f.is_file():shutil.copy2(f,binary_dir/f.name)
    (runtime/'installed.json').write_text(json.dumps({'executable':str(exe),'release':'master-1025-8ee08e3','backend':'cuda' if compute=='cuda' else 'vulkan','validated':False},indent=2),encoding='utf-8')
def main():
    p=argparse.ArgumentParser();p.add_argument('--components',default='all');p.add_argument('--compute',choices=['cuda','amd','intel','generic','cpu'],default='cpu');a=p.parse_args()
    selected=set(OPTIONS if a.components=='all' else [] if a.components=='core' else a.components.split(','))
    if not selected<=set(OPTIONS):p.error('Unknown components')
    if 'training' in selected:selected.add('audio')
    # Dubbing requires shared audio but not all optional voice overlays.
    requested=sorted(selected)
    omitted={}
    if a.compute!='cuda':
        for item in ('video','training'):
            if item in selected:
                selected.remove(item);omitted[item]='CUDA-only engine in this release'
        if a.compute=='cpu' and 'image' in selected:
            selected.remove('image');omitted['image']='CPU profile: use external image provider'
    if omitted: print('Unavailable components: '+json.dumps(omitted),flush=True)
    for key,path in {'HF_HOME':MODELS,'TORCH_HOME':TOOLS/'cache/torch','XDG_CACHE_HOME':TOOLS/'cache','EMBER_VOICE_HOME':VOICE,'EMBER_VIDEO_HOME':TOOLS/'ember-video'}.items():
        path.mkdir(parents=True,exist_ok=True);os.environ[key]=str(path)
    os.environ['PIP_NO_CACHE_DIR']='1'
    os.environ['PYTHONUTF8']='1'
    if a.compute!='cuda':
        # Inherit constraints in every nested pip invocation, including overlay installers.
        constraints=TOOLS/'setup'/'non-cuda-constraints.txt'
        constraints.parent.mkdir(parents=True,exist_ok=True)
        constraints.write_text('torch==2.6.0+cpu\ntorchaudio==2.6.0+cpu\ntorchvision==0.21.0+cpu\n',encoding='utf-8')
        os.environ['PIP_CONSTRAINT']=str(constraints)
        os.environ['PIP_EXTRA_INDEX_URL']='https://download.pytorch.org/whl/cpu'
        os.environ['CUDA_VISIBLE_DEVICES']='-1'
        os.environ['HIP_VISIBLE_DEVICES']='-1'

    state=TOOLS/'setup';state.mkdir(exist_ok=True);receipt=state/'online-install.json';completed=[]
    (state/'compute.json').write_text(json.dumps({'profile':a.compute,'voice_backend':'cuda' if a.compute=='cuda' else 'cpu','image_backend':'cuda' if a.compute=='cuda' else ('vulkan' if a.compute in ('amd','intel','generic') else 'external'),'unsupported':omitted},indent=2),encoding='utf-8')
    def step(name,fn):
        global CURRENT_STAGE
        CURRENT_STAGE=name
        check_cancel()
        print('\n=== '+name+' ===',flush=True)
        event('stage_started')
        atomic(receipt,{'status':'installing','current_stage':name,'completed':completed,'requested':requested,'compute':a.compute,'unsupported':omitted,'timestamp':utc(),'verified':False})
        checkpoint('running')
        try:r=fn()
        except BaseException as e:
            status='interrupted' if isinstance(e,(InterruptedError,KeyboardInterrupt)) else 'failed'
            print('EMBER_DIAG: '+name+': '+type(e).__name__+': '+str(e),flush=True)
            event('stage_failed',error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
            atomic(receipt,{'status':status,'completed':completed,'failed':name,'error':str(e),'error_type':type(e).__name__,'requested':requested,'compute':a.compute,'timestamp':utc(),'verified':False})
            try:packages()
            except Exception as err:print('Package inventory unavailable: '+str(err),flush=True)
            raise
        completed.append(name)
        event('stage_completed')
        atomic(receipt,{'status':'installing','current_stage':None,'completed':completed,'requested':requested,'compute':a.compute,'unsupported':omitted,'timestamp':utc(),'verified':False})
        packages();return r
    step('core',core)
    if 'music' in EXTRAS or 'captions' in EXTRAS:
        from copper_media import install
        step('media',lambda:install(ROOT,EXTRAS))
    if 'dubbing' in selected:EXTRAS.add('asr')
    if selected&{'audio','dubbing','video'}:
        py=step('shared-audio',lambda:base_audio(a.compute=='cuda'))
        if 'audio' in selected:
            all_voice_ok=True
            for name in ('espeech','qwen','cosyvoice','enhance'):
                if name not in EXTRAS:continue
                try:step('voice-'+name,lambda name=name:voice_engine(py,name))
                except Exception as exc:
                    if isinstance(exc,InterruptedError):raise
                    all_voice_ok=False
                    omitted['voice-'+name]=str(exc)
                    print('Optional engine '+name+' incomplete: '+str(exc),flush=True)
            if all_voice_ok:completed.append('voice-engines')
            else:selected.discard('audio')
        if 'dubbing' in selected:
            try:step('dubbing',lambda:dubbing(py))
            except Exception as exc:
                if a.compute=='cuda' or isinstance(exc,InterruptedError):raise
                omitted['dubbing']=str(exc);selected.remove('dubbing')
                print('Dubbing unavailable: '+str(exc),flush=True)
        if 'video' in selected:step('video',lambda:run(py,ROOT/'ember_video/install_image_video.py'))
        if 'training' in selected:
            omitted['training']='Training capability must be validated in the installed voice engine; no separate training installer available'
            selected.remove('training')
    if 'image' in selected:
        try:step('image',lambda:image(a.compute))
        except Exception as exc:
            if a.compute=='cuda' or isinstance(exc,InterruptedError):raise
            omitted['image']='Vulkan runtime unavailable: '+str(exc)
            selected.remove('image')
            print(omitted['image'],flush=True)
    atomic(receipt,{'status':'installed_with_omissions' if omitted else 'installed','requested':requested,'components':sorted(selected),'unsupported':omitted,'compute':a.compute,'completed':completed,'timestamp':utc(),'verified':False})
    event('provisioning_completed',completed=completed,omitted=omitted)
    checkpoint('completed');packages()
    print('Installation actions completed. Ember was not started.',flush=True)
if __name__=='__main__':main()
