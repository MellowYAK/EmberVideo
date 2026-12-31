"""Isolated Qwen worker: shares audio utilities, never imports Chatterbox."""
def torch_device():
    from ember_video.compute_backend import torch_device as get_device
    return get_device()
def clear_cuda():
    from ember_video.compute_backend import clear_cuda as clear
    return clear()
import json,sys,os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'scripts'))

MODEL=None

def move_model(model,device):
    import torch
    device=torch.device(device)
    model.model.to(device)
    tokenizer=model.model.speech_tokenizer
    tokenizer.model.to(device)
    tokenizer.device=device
    model.device=device

def run(folder):
    global MODEL
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    from ember_video.voice_engine import HOME,reference,resolve_voice,load_audio,chunks
    from ember_video.library_paths import folder as library_folder,whisper
    from ember_video.voice_processing import process_audio,seed_take
    from ember_video.voice_pronunciation import apply
    from scripts.speech_director import render_plan
    spec=json.loads((folder/'spec.json').read_text(encoding='utf-8'))
    def progress(**data):
        temp=folder/'qwen-progress.tmp'
        temp.write_text(json.dumps(data),encoding='utf-8')
        temp.replace(folder/'qwen-progress.json')
    progress(stage='loading_model')
    if MODEL is None:
        MODEL=Qwen3TTSModel.from_pretrained(str(library_folder(HOME,'qwen')),device_map=torch_device(),dtype=torch.bfloat16 if torch_device()=='cuda' else torch.float32,attn_implementation='sdpa',local_files_only=True)
    else:
        move_model(MODEL,torch_device())
    model=MODEL
    if spec.get('preload_only'):return
    ref=reference(resolve_voice(spec['voice'],spec['language']))
    # A transcript enables in-context cloning rather than speaker-vector-only synthesis.
    from faster_whisper import WhisperModel
    progress(stage='conditioning')
    asr=WhisperModel(whisper(HOME),device='cpu',compute_type='int8',download_root=str(HOME/'models/whisper'),local_files_only=True)
    lines,_=asr.transcribe(ref,language=spec['language'],beam_size=5)
    transcript=' '.join(s.text.strip() for s in lines).strip()
    del asr
    if not transcript:raise ValueError('reference_transcription_empty')
    progress(stage='loading_model')
    samples,sr=load_audio(ref)
    prompt=model.create_voice_clone_prompt(ref_audio=(samples,sr),ref_text=transcript,x_vector_only_mode=False)
    from ember_video.voice_script import prepare
    segments=render_plan(prepare(spec),chunks)
    (folder/'delivery-plan.json').write_text(json.dumps(segments,ensure_ascii=False,indent=2),encoding='utf-8')
    (folder/'qwen-reference.json').write_text(json.dumps({'transcript':transcript,'reference':Path(ref).name},ensure_ascii=False),encoding='utf-8')
    with sf.SoundFile(folder/'output.wav','w',samplerate=24000,channels=1,subtype='PCM_16') as stream:
        for i,segment in enumerate(segments):
            progress(stage='synthesizing',completed=i,total=len(segments),fraction=i/len(segments))
            text=apply(segment['text'],spec.get('pronunciations',{}),spec.get('letter_rules',{}))
            seed_take(spec,i)
            wavs,sr=model.generate_voice_clone(text=text,language={'ru':'Russian','en':'English'}[spec['language']],voice_clone_prompt=prompt,max_new_tokens=2048)
            if sr!=24000:raise ValueError('qwen_sample_rate')
            if segment['pause_before']:stream.write(np.zeros(int(sr*segment['pause_before'])))
            stream.write(process_audio(np.asarray(wavs[0]).reshape(-1),sr,{**spec,'speed':segment['speed']}))
            if i<len(segments)-1:stream.write(np.zeros(int(sr*segment['pause_after'])))
    progress(stage='finishing',fraction=.99)

def serve():
    import torch,traceback
    from ember_video.voice_job_io import write_json
    for line in sys.stdin:
        folder=Path(json.loads(line)).resolve()
        try:
            run(folder)
            move_model(MODEL,'cpu')
            clear_cuda()
            write_json(folder/'qwen-result.json',{'ok':True})
        except Exception:
            traceback.print_exc()
            write_json(folder/'qwen-result.json',{'ok':False})
            return

if __name__=='__main__':
    if sys.argv[1]=='--serve':serve()
    else:run(Path(sys.argv[1]).resolve())
