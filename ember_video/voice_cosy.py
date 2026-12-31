"""Isolated CosyVoice 3 inference, with one adapter and per-span instructions."""
def torch_device():
    from ember_video.compute_backend import torch_device as get_device
    return get_device()
def clear_cuda():
    from ember_video.compute_backend import clear_cuda as clear
    return clear()
import os,sys,json,time,gc
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]

def load(home):
    os.environ['HF_HUB_OFFLINE']='1'
    sys.path[:0]=[str(home/'cosyvoice-source'),str(home/'cosyvoice-source/third_party/Matcha-TTS')]
    from cosyvoice.cli.cosyvoice import AutoModel
    from ember_video.library_paths import folder as library_folder
    return AutoModel(model_dir=str(library_folder(home,'cosyvoice')),fp16=torch_device()=='cuda')

RUNTIME={}

def park():
    import torch
    model=RUNTIME.get("model")
    if model:
        for key in ("llm","flow","hift"):getattr(model.model,key).to("cpu")
    gc.collect();clear_cuda()

def run(folder):
    import numpy as np,soundfile as sf,torch
    from ember_video.voice_engine import HOME,reference,resolve_voice
    from ember_video.voice_training import voice_adapter
    from ember_video.voice_training_lora import merge
    from ember_video.voice_script import prepare
    from ember_video.voice_cosy_control import render_plan
    from ember_video.voice_pronunciation import apply
    from ember_video.voice_processing import process_audio,seed_take
    from ember_video.voice_cosy_join import smooth_edges,repair_onset
    from ember_video.voice_cosy_cache import conditioning
    from ember_video.voice_job_io import write_json
    spec=json.loads((folder/'spec.json').read_text(encoding='utf-8'))
    def progress(**data):write_json(folder/'cosy-progress.json',data)
    progress(stage='loading_model')
    started=time.perf_counter()
    adapter=voice_adapter(spec['voice'],'cosyvoice3',spec['language']) if spec.get('voice') else None
    adapter_key=(str(adapter),adapter.stat().st_mtime_ns) if adapter else None
    reused=RUNTIME.get('model') is not None and RUNTIME.get('adapter')==adapter_key
    if not reused:
        RUNTIME.clear();gc.collect();clear_cuda()
        model=load(HOME)
        if adapter:merge(model.model.llm,adapter)
        # Keep frontend ONNX on CPU so an idle cached model does not retain its CUDA arena.
        model.frontend.speech_tokenizer_session.set_providers(['CPUExecutionProvider'])
        model.frontend.device=torch.device('cpu')
        RUNTIME.update(model=model,adapter=adapter_key)
    model=RUNTIME['model']
    for key in ('llm','flow','hift'):getattr(model.model,key).to(torch_device())
    setup=time.perf_counter()-started
    write_json(folder/'cosy-timing.json',dict(model_reused=reused,setup_seconds=setup))
    if spec.get('preload_only'):return
    ref=reference(resolve_voice(spec['voice'],spec['language']))
    transcript_path=Path(ref).with_suffix('.transcript.txt')
    transcript=transcript_path.read_text(encoding='utf-8').strip() if transcript_path.is_file() else ''
    segments=render_plan(prepare(spec))
    write_json(folder/'delivery-plan.json',segments)
    repairs=[];conditioning_hits=0;conditioning_seconds=0
    with sf.SoundFile(folder/'output.wav','w',samplerate=model.sample_rate,channels=1,subtype='PCM_16') as stream:
        for i,segment in enumerate(segments):
            progress(stage='synthesizing',completed=i,total=len(segments),fraction=i/len(segments))
            text=apply(segment['text'],spec.get('pronunciations',{}),spec.get('letter_rules',{}))
            begin=time.perf_counter()
            use_transcript=bool(transcript and segment['style']=='neutral')
            prompt=segment['instruction']+transcript if use_transcript else segment['instruction']
            synthesize=model.inference_zero_shot if use_transcript else model.inference_instruct2
            speaker_key,reused_reference=conditioning(model,ref,prompt)
            conditioning_seconds+=time.perf_counter()-begin;conditioning_hits+=int(reused_reference)
            write_json(folder/'cosy-timing.json',dict(model_reused=reused,setup_seconds=setup,conditioning_seconds=conditioning_seconds,conditioning_hits=conditioning_hits,conditioning_requests=i+1))
            seed_take(spec,i)
            audio=list(synthesize(text,prompt,str(ref),zero_shot_spk_id=speaker_key,stream=False,text_frontend=False))
            if not audio:raise ValueError('text_invalid')
            wave=torch.cat([x['tts_speech'].cpu() for x in audio],dim=1).numpy().reshape(-1)
            if not np.isfinite(wave).all():raise ValueError('text_invalid')
            repaired,report=repair_onset(wave,model.sample_rate)
            if report['repaired']:sf.write(folder/('segment-%03d-before-declick.wav'%i),wave,model.sample_rate)
            repairs.append(dict(segment=i,**report));write_json(folder/'onset-repairs.json',repairs)
            wave=repaired
            stream.write(np.zeros(int(model.sample_rate*segment['pause_before'])))
            processed=process_audio(wave,model.sample_rate,{**spec,'speed':segment['speed']})
            stream.write(smooth_edges(processed,model.sample_rate))
            stream.write(np.zeros(int(model.sample_rate*segment['pause_after'])))
    progress(stage='finishing',fraction=.99)

def serve():
    from ember_video.voice_job_io import write_json
    import traceback
    for line in sys.stdin:
        command=json.loads(line)
        options=command if isinstance(command,dict) else {}
        folder=Path(options.get('folder',command)).resolve()
        try:
            if options.get('park_only'):park()
            else:
                run(folder)
                if not options.get('retain_gpu'):park()
            write_json(folder/'cosy-result.json',{'ok':True})
        except Exception:
            traceback.print_exc();write_json(folder/'cosy-result.json',{'ok':False});return

if __name__=='__main__':
    if sys.argv[1]=='--serve':serve()
    else:run(Path(sys.argv[1]).resolve())
