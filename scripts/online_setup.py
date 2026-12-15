"""Online Windows installer; provisions dependencies, never starts Ember."""
import argparse,hashlib,json,os,shutil,subprocess,sys,urllib.request,venv,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'.tools'
VOICE=TOOLS/'voice'
MODELS=VOICE/'models'
LOCKS=ROOT/'requirements-windows'
OPTIONS=('audio','dubbing','image','video','training')
def run(*args):
    print('>', ' '.join(map(str,args)),flush=True)
    subprocess.run([str(x) for x in args],cwd=ROOT,check=True)
def env(folder):
    exe=folder/'Scripts/python.exe'
    if not exe.is_file():venv.EnvBuilder(with_pip=True).create(folder)
    return exe
def pip(py,*args):run(py,'-m','pip','--disable-pip-version-check','install',*args)
def locks(py,name,skip=()):
    excluded=set(skip)|{'pip','pytest','pytest-asyncio'}
    lines=[s for s in (LOCKS/(name+'.txt')).read_text(encoding='utf-8-sig').splitlines() if s.strip() and not s.lstrip().startswith('#') and s.split('==')[0].lower().replace('_','-') not in excluded]
    file=TOOLS/'setup'/('requirements-'+name+'.txt')
    file.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if lines:pip(py,'--no-deps','-r',file)
def link(py,paths):
    (py.parent.parent/'Lib/site-packages/ember_runtime.pth').write_text('\n'.join(str(p.resolve()) for p in paths)+'\n',encoding='utf-8')
def fetch(url,dest,digest=None):
    dest.parent.mkdir(parents=True,exist_ok=True)
    def sha(p):
        with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    if dest.is_file() and (not digest or sha(dest)==digest):return dest
    tmp=dest.with_name(dest.name+'.part')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'EmberVideo-Setup'}),timeout=120) as src,tmp.open('wb') as out:shutil.copyfileobj(src,out,1024*1024)
    if digest and sha(tmp)!=digest:raise RuntimeError('Hash mismatch: '+dest.name)
    os.replace(tmp,dest);return dest
def snapshot(py,repo,revision=None,dest=None,cache=None,patterns=None):
    opts={'repo_id':repo}
    if revision:opts['revision']=revision
    if dest:opts['local_dir']=str(dest)
    if cache:opts['cache_dir']=str(cache)
    if patterns:opts['allow_patterns']=patterns
    run(py,'-c','import json,sys;from huggingface_hub import snapshot_download;snapshot_download(**json.loads(sys.argv[1]))',json.dumps(opts))
def core():
    py=env(ROOT/'.venv');pip(py,'-r',ROOT/'requirements.txt')
    for name in ('voice','ember-video','services','setup'):(TOOLS/name).mkdir(parents=True,exist_ok=True)
    config=TOOLS/'services/runtime.json'
    if not config.exists() and not (TOOLS/'services/host.json').exists():config.write_text('{"public_url":"http://127.0.0.1:8893"}\n',encoding='utf-8')
def base_audio(cuda):
    py=env(VOICE/'venv')
    pip(py,'torch==2.6.0','torchaudio==2.6.0','--index-url','https://download.pytorch.org/whl/'+('cu124' if cuda else 'cpu'))
    locks(py,'voice',('torch','torchaudio'))
    pip(py,'--no-deps','-r',ROOT/'ember_video/requirements-video.txt')
    snapshot(py,'Systran/faster-whisper-small',cache=MODELS/'whisper')
    snapshot(py,'ResembleAI/chatterbox',patterns=['*.safetensors','*.pt','*.json','*.model','*.txt','README.md','LICENSE*'])
    fetch('https://huggingface.co/thewh1teagle/phonikud-onnx/resolve/b806189fe1fc0085b1012b7560ffb5e8ecfd72a2/phonikud-1.0.int8.onnx',MODELS/'phonikud-1.0.int8.onnx','113afb58d3140502aa1e7691cdc6b240b56cf97e5852fc870e1a7fb5a400dd62')
    fetch('https://huggingface.co/thewh1teagle/dicta-onnx/resolve/main/dicta-1.0.int8.onnx',MODELS/'dicta-1.0.int8.onnx')
    return py
def voice_engines(py):
    base=VOICE/'venv/Lib/site-packages'
    for name,paths in [('espeech',[base]),('cosyvoice',[VOICE/'espeech-venv/Lib/site-packages',base]),('qwen',[base]),('enhance',[VOICE/'espeech-venv/Lib/site-packages',base,VOICE/'resemble-runtime'])]:
        exe=env(VOICE/(name+'-venv'));link(exe,paths);locks(exe,name)
    for name in ('espeech','qwen','enhance'):run(py,ROOT/('ember_video/install_'+name+'.py'))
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
    # Keep the same upstream revision as the CUDA package, not arbitrary latest code.
    local=LOCKS/'vulkan-image-manifest.json'
    if local.is_file():return json.loads(local.read_text(encoding='utf-8-sig'))
    tag='master-1025-8ee08e3'
    api='https://api.github.com/repos/leejet/stable-diffusion.cpp/releases/tags/'+tag
    request=urllib.request.Request(api,headers={'User-Agent':'EmberVideo-Setup','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(request,timeout=60) as stream: release=json.load(stream)
    assets=[a for a in release.get('assets',[]) if 'vulkan' in a.get('name','').lower() and 'win' in a['name'].lower() and 'x64' in a['name'].lower() and a['name'].endswith('.zip')]
    if not assets: raise RuntimeError('Pinned upstream release has no Windows Vulkan x64 runtime; use core/audio or CUDA profile')
    result=[]
    for a in assets:
        digest=a.get('digest') or ''
        if not digest.startswith('sha256:') or len(digest)!=71:raise RuntimeError('Vulkan release checksum unavailable: '+a['name'])
        result.append({'kind':'runtime','name':a['name'],'url':a['browser_download_url'],'sha256':digest[7:]})
    return result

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
    p=argparse.ArgumentParser();p.add_argument('--components',default='all');p.add_argument('--compute',choices=['cuda','amd','intel','generic','cpu'],default='cuda');a=p.parse_args()
    selected=set(OPTIONS if a.components=='all' else [] if a.components=='core' else a.components.split(','))
    if not selected<=set(OPTIONS):p.error('Unknown components')
    if 'training' in selected:selected.add('audio')
    requested=sorted(selected)
    omitted={}
    if a.compute!='cuda':
        for item in ('video','training'):
            if item in selected:
                selected.remove(item);omitted[item]='CUDA-only engine in this release'
        if a.compute=='cpu' and 'image' in selected:
            selected.remove('image');omitted['image']='CPU profile: use external image provider'
    if omitted: print('Unavailable components: '+json.dumps(omitted),flush=True)
    for key,path in {'PIP_CACHE_DIR':TOOLS/'cache/pip','HF_HOME':MODELS,'TORCH_HOME':TOOLS/'cache/torch','XDG_CACHE_HOME':TOOLS/'cache','TEMP':TOOLS/'tmp','TMP':TOOLS/'tmp','EMBER_VOICE_HOME':VOICE,'EMBER_VIDEO_HOME':TOOLS/'ember-video'}.items():
        path.mkdir(parents=True,exist_ok=True);os.environ[key]=str(path)
    os.environ['PYTHONUTF8']='1'
    state=TOOLS/'setup';state.mkdir(exist_ok=True);receipt=state/'online-install.json';completed=[]
    (state/'compute.json').write_text(json.dumps({'profile':a.compute,'voice_backend':'cuda' if a.compute=='cuda' else 'cpu','image_backend':'cuda' if a.compute=='cuda' else ('vulkan' if a.compute in ('amd','intel','generic') else 'external'),'unsupported':omitted},indent=2),encoding='utf-8')
    def step(name,fn):
        print('\n=== '+name+' ===',flush=True)
        try:r=fn()
        except Exception as e:
            receipt.write_text(json.dumps({'status':'failed','completed':completed,'failed':name,'error':str(e),'verified':False},indent=2),encoding='utf-8');raise
        completed.append(name);return r
    step('core',core)
    if selected&{'audio','dubbing','video'}:
        py=step('shared-audio',lambda:base_audio(a.compute=='cuda'))
        if 'audio' in selected:step('voice-engines',lambda:voice_engines(py))
        if 'dubbing' in selected:step('dubbing',lambda:dubbing(py))
        if 'video' in selected:step('video',lambda:run(py,ROOT/'ember_video/install_image_video.py'))
    if 'image' in selected:
        try:step('image',lambda:image(a.compute))
        except Exception as exc:
            if a.compute=='cuda':raise
            omitted['image']='Vulkan runtime unavailable: '+str(exc)
            selected.remove('image')
            print(omitted['image'],flush=True)
    receipt.write_text(json.dumps({'status':'installed_with_omissions' if omitted else 'installed','requested':requested,'components':sorted(selected),'unsupported':omitted,'compute':a.compute,'completed':completed,'verified':False},indent=2),encoding='utf-8')
    print('Installation actions completed. Ember was not started.',flush=True)
if __name__=='__main__':main()
