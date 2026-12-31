"""Isolated Russian ESpeech/F5 inference using local weights and references."""
def torch_device():
    from ember_video.compute_backend import torch_device as get_device
    return get_device()
def clear_cuda():
    from ember_video.compute_backend import clear_cuda as clear
    return clear()
import json,sys,re,os,hashlib,time,gc
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))

RUNTIME={}
REFERENCES={}


def reference_transcript(audio, sr, transcribe):
    # Hash the exact conditioned samples, not a voice ID or mutable filename.
    key=hashlib.sha256(str(sr).encode()+audio.tobytes()).hexdigest()
    hit=key in REFERENCES
    if not hit:
        transcript=transcribe()
        if not transcript:raise ValueError('reference_transcription_empty')
        if len(REFERENCES)>=8:REFERENCES.pop(next(iter(REFERENCES)))
        REFERENCES[key]=transcript
    return REFERENCES[key],hit


def park():
    import torch
    for key in ('model','vocoder'):
        module=RUNTIME.get(key)
        if module is not None:module.to('cpu')
    gc.collect();clear_cuda()

def model_text(text,front):
    # ESpeech is trained with + before the stressed vowel, not combining acute.
    return re.sub(r'([аеёиоуыэюяАЕЁИОУЫЭЮЯ])\u0301',r'+\1',front.stress_text(text))

def connected_chunks(text,limit,chunker):
    """Pack complete sentences; only split oversized sentences at clause boundaries."""
    sentences=re.split(r'(?<=[.!?…])\s+',text.strip())
    units=[]
    for sentence in sentences:
        if len(sentence)<=limit:
            units.append(sentence)
        else:
            clauses=re.split(r'(?<=[,;:])\s+',sentence)
            for clause in clauses:
                units.extend(chunker(clause,limit=limit,min_sentence_chars=limit))
    result=[];current=''
    for unit in units:
        if current and len(current)+len(unit)+1>limit:
            result.append(current);current=''
        current=(current+' '+unit).strip()
    if current:result.append(current)
    return result


def speech_plan(spec,chunker,reference_text,reference_seconds):
    from speech_director import parse,aliases,render_plan
    parse(spec['text'])  # Validate before removing unsupported acting directions.
    def direction(match):
        name=match[1].partition('=')[0].strip().casefold()
        return match[0] if aliases().get(name)=='pause' else ' '
    text=re.sub(r'\[([^\[\]\n]+)\]',direction,spec['text'])
    # Leave room for inserted stress markers and the model's reference context.
    limit=max(40,min(320,int(len(reference_text)/max(1,reference_seconds)*(22-reference_seconds)*.8)))
    return render_plan({**spec,'text':text,'phrasing':'narrative'},lambda value:connected_chunks(value,limit,chunker))

def load_runtime(spec):
    import torch
    from ember_video.voice_engine import HOME
    from f5_tts.infer.utils_infer import load_model,load_vocoder
    from f5_tts.model import DiT
    from ember_video.library_paths import folder as library_folder
    weights=library_folder(HOME,'espeech')
    from ember_video.voice_training import voice_adapter
    adapter=voice_adapter(spec['voice'],'espeech_ru',spec['language']) if spec.get('voice') else None
    adapter_key=str(adapter) if adapter else ''
    model_reused='model' in RUNTIME and RUNTIME.get('adapter_key','')==adapter_key
    if not model_reused:
        RUNTIME.pop('model',None)
        if torch.cuda.is_available():clear_cuda()
        RUNTIME['model']=load_model(DiT,dict(dim=1024,depth=22,heads=16,ff_mult=2,text_dim=512,conv_layers=4),str(weights/'espeech_tts_rlv2.pt'),vocab_file=str(weights/'vocab.txt'),device=torch_device())
        if adapter:
            from ember_video.voice_training_lora import merge
            merge(RUNTIME['model'].transformer,adapter)
        RUNTIME['adapter_key']=adapter_key
        RUNTIME['vocoder']=load_vocoder(is_local=True,local_path=str(library_folder(HOME,'espeech','vocoder')),device=torch_device())
    model=RUNTIME['model'].to(torch_device());vocoder=RUNTIME['vocoder'].to(torch_device())
    return model,vocoder,model_reused

def run(folder):
    started=time.perf_counter()
    import numpy as np,soundfile as sf,torch
    from ember_video.voice_engine import HOME,reference,resolve_voice,load_audio,chunks
    os.environ.setdefault('MPLCONFIGDIR',str(HOME/'tmp/matplotlib'))
    os.environ.setdefault('WANDB_MODE','disabled')
    from ember_video.library_paths import whisper
    from ember_video.voice_russian import frontend
    from ember_video.voice_pronunciation import apply
    from ember_video.voice_processing import process_audio,seed_take
    from ember_video.voice_tail import inspect_tail
    from ember_video.voice_script import prepare
    from speech_director import render_plan
    spec=json.loads((folder/'spec.json').read_text(encoding='utf-8'))
    if spec['language']!='ru':raise ValueError('model_language')
    def progress(**data):
        from ember_video.voice_job_io import write_json
        write_json(folder/'espeech-progress.json',data)
    if spec.get('preload_only'):
        progress(stage='loading_model');load_runtime(spec);return
    progress(stage='conditioning')
    ref=reference(resolve_voice(spec['voice'],'ru'))
    audio,sr=load_audio(ref)
    # Use a short contiguous prompt and transcribe precisely that same clip.
    audio=audio[:12*sr]
    # Match the user-approved trial: condition on a quiet reference ending.
    audio=np.concatenate([audio,np.zeros(int(sr*.35),dtype=audio.dtype)])
    ref_path=folder/'espeech-reference.wav';sf.write(ref_path,audio,sr)
    from faster_whisper import WhisperModel
    if 'asr' not in RUNTIME:RUNTIME['asr']=WhisperModel(whisper(HOME),device='cpu',compute_type='int8',download_root=str(HOME/'models/whisper'),local_files_only=True)
    asr=RUNTIME['asr']
    def transcribe():
        lines,_=asr.transcribe(str(ref_path),language='ru',beam_size=5)
        return ' '.join(s.text.strip() for s in lines).strip()
    transcript,reference_reused=reference_transcript(audio,sr,transcribe)
    front=frontend(HOME);ref_text=model_text(transcript,front)
    from f5_tts.infer.utils_infer import infer_process
    progress(stage='loading_model')
    model,vocoder,model_reused=load_runtime(spec)
    setup_seconds=time.perf_counter()-started
    segments=speech_plan(prepare(spec),chunks,ref_text,len(audio)/sr)
    (folder/'delivery-plan.json').write_text(json.dumps(segments,ensure_ascii=False,indent=2),encoding='utf-8')
    records=dict(engine='espeech_ru',reference_end_silence_seconds=.35,reference_transcript=transcript,reference_text=ref_text,segments=[])
    # Explicit user aliases continue to override the conservative default.
    aliases={'СССР':'э́с э́с э́с э́р','ссср':'э́с э́с э́с э́р',**spec.get('pronunciations',{})}
    with sf.SoundFile(folder/'output.wav','w',samplerate=24000,channels=1,subtype='PCM_16') as stream:
        for i,segment in enumerate(segments):
            text=apply(segment['text'],aliases,spec.get('letter_rules',{}));spoken=model_text(text,front)
            records['segments'].append(dict(input=text,output=spoken))
            (folder/'russian-pronunciation.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
            progress(stage='synthesizing',completed=i,total=len(segments),fraction=i/len(segments))
            seed_take(spec,i)
            wav,rate,_=infer_process(str(ref_path),ref_text,spoken,model,vocoder,nfe_step=48 if spec.get('quality')=='quality' else 32,cross_fade_duration=0.0,speed=1.0,show_info=lambda *a:None,progress=None,device=torch_device())
            if rate!=24000:raise ValueError('espeech_sample_rate')
            raw=np.asarray(wav).reshape(-1)
            wav,tail=inspect_tail(raw,rate,text,asr)
            if tail['action']=='trimmed':sf.write(folder/('segment-%03d-original.wav'%i),raw,rate,subtype='PCM_16')
            records['segments'][-1]['tail_cleanup']=tail
            (folder/'russian-pronunciation.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
            if segment['pause_before']:stream.write(np.zeros(int(24000*segment['pause_before'])))
            stream.write(process_audio(np.asarray(wav).reshape(-1),24000,{**spec,'speed':segment['speed']}))
            if i<len(segments)-1:stream.write(np.zeros(int(24000*segment['pause_after'])))
    progress(stage='finishing',fraction=.99)
    (folder/'espeech-timing.json').write_text(json.dumps(dict(model_reused=model_reused,reference_reused=reference_reused,setup_seconds=setup_seconds,total_seconds=time.perf_counter()-started)),encoding='utf-8')


def serve():
    from ember_video.voice_job_io import write_json
    import traceback
    # Parent closes stdin at idle shutdown; no independent orphan daemon.
    for line in sys.stdin:
        folder=Path(json.loads(line)).resolve()
        try:
            run(folder)
            park()  # Release CUDA tensors before acknowledging completion/lease release.
            write_json(folder/'espeech-result.json',{'ok':True})
        except Exception:
            traceback.print_exc()
            write_json(folder/'espeech-result.json',{'ok':False})
            return  # Failed runtime cannot be reused.


if __name__=='__main__':
    if sys.argv[1]=='--serve':serve()
    else:run(Path(sys.argv[1]).resolve())
