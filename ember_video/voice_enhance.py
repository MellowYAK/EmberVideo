"""Optional, isolated Resemble Enhance post-processing."""
from pathlib import Path
import json,sys,subprocess,time,shutil,os
ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/'.tools/voice'

def available():
    from ember_video.library_paths import find
    return find(HOME,'enhance') is not None and all(p.is_file() for p in [HOME/'enhance-venv/Scripts/python.exe',HOME/'resemble-runtime/resemble_enhance/enhancer/inference.py'])

def finish(folder,result,progress,engine):
    from local_gpu_slot import acquire,release
    import soundfile as sf
    if not available():raise ValueError('enhance_unavailable')
    from ember_video.enhance_options import options
    spec=json.loads((folder/'spec.json').read_text(encoding='utf-8')) if (folder/'spec.json').exists() else {}
    settings=options(spec)
    (folder/'enhance-options.json').write_text(settings.model_dump_json(),encoding='utf-8')
    original=folder/'original.wav';shutil.copy2(folder/'output.wav',original)
    progress(stage='enhancing',fraction=None,eta_seconds=None)
    engine.unload_gpu();gpu=acquire(timeout=1800,check=lambda:progress(stage='waiting_gpu'))
    process=None;started=time.monotonic()
    try:
        with (folder/'enhance.log').open('w',encoding='utf-8') as log:
            process=subprocess.Popen([str(HOME/'enhance-venv/Scripts/python.exe'),'-X','utf8',str(Path(__file__)),str(original),str(folder/'enhanced.wav'),str(folder/'enhance-options.json')],cwd=ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            while process.poll() is None:
                progress(stage='enhancing',fraction=None,eta_seconds=None)
                if time.monotonic()-started>1800:raise TimeoutError('enhance_failed')
                time.sleep(.5)
            if process.returncode:raise RuntimeError('enhance_failed')
        progress(stage='enhancing')  # Observe cancellation before replacing output.
        (folder/'enhanced.wav').replace(folder/'output.wav')
        return {**result,'cleanup':'resemble','enhancement':settings.model_dump(),'original_audio':'original.wav','duration':sf.info(folder/'output.wav').duration,'elapsed':result.get('elapsed',0)+time.monotonic()-started}
    finally:
        if process and process.poll() is None:process.kill();process.wait()
        release(gpu)

def mix(original,processed,strength,gain=1):
    import numpy as np
    if len(original)!=len(processed) or not np.isfinite(processed).all():raise ValueError('enhance_failed')
    result=(original*(1-strength)+processed*strength)*gain
    peak=float(np.max(np.abs(result))) if len(result) else 0
    if peak>.99:result=result*(.99/peak)
    return result


def standalone(folder,progress):
    import soundfile as sf,numpy as np
    from ember_video.voice_engine import load_audio
    progress(stage='enhancing')
    wav,sr=load_audio(folder/'input',sr=44100)
    if not len(wav) or not np.isfinite(wav).all():raise ValueError('enhance_failed')
    sf.write(folder/'output.wav',wav,sr,subtype='PCM_24')
    return dict(audio='output.wav',duration=len(wav)/sr,elapsed=0,mode='enhance')


def run(source,target,settings_path=None):
    os.environ.setdefault('MPLCONFIGDIR',str(HOME/'tmp/matplotlib'))
    import torch,soundfile as sf,numpy as np
    from resemble_enhance.enhancer.inference import enhance,denoise
    from torchaudio.functional import resample
    sys.path.insert(0,str(ROOT))
    from ember_video.enhance_options import EnhanceOptions
    from ember_video.library_paths import folder as library_folder
    weights=library_folder(HOME,'enhance')
    settings=EnhanceOptions.model_validate_json(settings_path.read_text(encoding='utf-8')) if settings_path else EnhanceOptions()
    wav,sr=sf.read(source,dtype='float32',always_2d=True)
    audio=torch.from_numpy(wav.mean(axis=1))
    if settings.enhance_strength==0:
        sf.write(target,mix(audio.numpy(),audio.numpy(),0,settings.enhance_gain),sr,subtype='PCM_24');return
    if settings.enhance_method=='denoise':
        out,rate=denoise(audio,sr,'cuda',run_dir=weights)
    else:
        out,rate=enhance(audio,sr,'cuda',nfe=settings.enhance_steps,solver='midpoint',lambd=settings.enhance_denoise,tau=.5,run_dir=weights)
    values=out.detach().cpu().numpy()
    if not np.isfinite(values).all() or abs(len(values)/rate-len(audio)/sr)>.1:raise ValueError('enhance_failed')
    original=resample(audio,sr,rate).numpy() if sr!=rate else audio.numpy()
    # Preserve the source duration exactly; the model may differ by rounding samples.
    if len(values)<len(original):values=np.pad(values,(0,len(original)-len(values)))
    values=values[:len(original)]
    sf.write(target,mix(original,values,settings.enhance_strength,settings.enhance_gain),rate,subtype='PCM_24')

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else None)
