"""Local speech inference, bounded chunks and explicit reference voice enrollment."""
def torch_device():
    from ember_video.compute_backend import torch_device as get_device
    return get_device()
def clear_cuda():
    from ember_video.compute_backend import clear_cuda as clear
    return clear()
from pathlib import Path
import gc
import json
import os
import re
import sys
import time
import threading

ROOT=Path(__file__).resolve().parents[1]
HOME=Path(os.environ.get('EMBER_VOICE_HOME',ROOT/'.tools/voice'))
os.environ.setdefault('HF_HOME',str(HOME/'models'))
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from ember_video.library_paths import voices_dir
LOCK=threading.Lock()

def load_chatterbox(cls):
    from ember_video.voice_chatterbox import load
    return load(cls,HOME)

def chatterbox_file(name):
    from ember_video.voice_models import snapshot_path
    path=snapshot_path(HOME,'model-chatterbox')
    if path:return str(path/name)
    from huggingface_hub import hf_hub_download
    return hf_hub_download('ResembleAI/chatterbox',name)


# Legacy category IDs remain accepted for saved NPCs, but never alter pitch.
CATEGORIES=('general','narrator','adult_male','adult_female','elder_male','elder_female','young_male','young_female','child','wizard','witch','bartender','vampire','warrior','large','small')
PRESETS={key:(0,1) for key in CATEGORIES}
LIBRARY=ROOT/'assets/local_voices'

def profiles(include_hidden=False):
    overrides=HOME/'library-overrides.json'
    saved=json.loads(overrides.read_text(encoding='utf-8')) if overrides.exists() else {}
    values=[{'id':'general','label_key':'ui.local_voice.base_he','category':'general',**saved.get('general',{}),'language':'he','hidden':False}]
    for entry in json.loads((LIBRARY/'manifest.json').read_text(encoding='utf-8')):
        if not (LIBRARY/entry['file']).is_file():continue
        values.append({**entry,**saved.get(entry['id'],{}),'reference_audio':True})
    for p in sorted(voices_dir(HOME).glob('*.json')):
        value=json.loads(p.read_text(encoding='utf-8'));values.append(value)
    favorites=HOME/'favorites.json'
    pinned=json.loads(favorites.read_text(encoding='utf-8')) if favorites.exists() else {}
    for v in values:v['favorite']=bool(pinned.get(v['id'],False))
    values.sort(key=lambda v:not v['favorite'])
    return values if include_hidden else [v for v in values if not v.get('hidden')]

def resolve_voice(voice,language='he'):
    if voice not in PRESETS:return voice
    candidates=[v for v in profiles() if v['id']!='general' and v.get('language',language)==language]
    exact=next((v for v in candidates if v.get('category')==voice),None)
    if exact:return exact['id']
    if voice=='general' and language=='he':return 'general'
    fallback='adult_female' if voice in ('adult_female','young_female','elder_female','witch') else 'adult_male'
    match=next((v for v in candidates if v.get('category')==fallback),None)
    return (match or (candidates[0] if candidates else {'id':'general'}))['id']

def chunks(text,limit=220,min_sentence_chars=60):
    result=[];current=''
    for word in text.split():
        if len(word)>limit:
            raise ValueError('text_token_too_long')
        if current and len(current)+len(word)+1>limit:result.append(current);current=''
        current=(current+' '+word).strip()
        if len(current)>min_sentence_chars and re.search(r'[.!?\u3002\u061f]$',current):result.append(current);current=''
    if current:result.append(current)
    return result

def reference(voice,_seen=None):
    seen=set(_seen or ())
    if voice in seen:raise ValueError('voice_invalid')
    seen.add(voice)
    entry=next((v for v in profiles(True) if v['id']==voice),{})
    if entry.get('reference_revision'):return reference(entry['reference_revision'],seen)
    if entry.get('source_voice_id'):return reference(entry['source_voice_id'],seen)
    if voice in PRESETS:return None
    if voice.startswith('library_'):
        entry=next((v for v in profiles(True) if v['id']==voice),None)
        if not entry:raise ValueError('voice_invalid')
        return str(LIBRARY/entry['file'])
    if not re.fullmatch(r'voice_[a-f0-9]{24}',voice):raise ValueError('voice_invalid')
    path=voices_dir(HOME)/(voice+'.wav')
    if not path.is_file():raise ValueError('voice_missing')
    return str(path)

def load_audio(source,sr=24000):
    """Decode browser WebM/Opus and file audio without a system ffmpeg executable."""
    import av,numpy as np
    pieces=[];count=0
    with av.open(str(source)) as container:
        resampler=av.AudioResampler(format='fltp',layout='mono',rate=sr)
        for frame in container.decode(audio=0):
            for output in resampler.resample(frame):
                values=output.to_ndarray().reshape(-1);count+=len(values)
                if count>3600*sr:raise ValueError('input_too_long')
                pieces.append(values)
        for output in resampler.resample(None):pieces.append(output.to_ndarray().reshape(-1))
    audio=np.concatenate(pieces) if pieces else np.array([],dtype=np.float32)
    if len(audio)>3600*sr:raise ValueError('input_too_long')
    return audio,sr

def enroll(source,name,category,mode='quick',hidden=False):
    import numpy as np,soundfile as sf,secrets,shutil
    sources=list(source) if isinstance(source,(list,tuple)) else [source]
    if not 1<=len(sources)<=20:raise ValueError('reference_count')
    selected=[];best=None;best_score=None;total=0;durations=[];segment_sources=[]
    # Decode one file at a time; never create a prompt across file boundaries.
    for source_index,path in enumerate(sources):
        audio,sr=load_audio(path)
        total+=len(audio);durations.append(len(audio)/sr)
        minimum=1 if mode=='extended' and len(sources)>1 else 3
        if len(audio)<minimum*sr or total>3600*sr:raise ValueError('reference_duration')
        source_segments=[]
        for block in np.array_split(audio,min(max(1,32//len(sources)),max(1,len(audio)//(10*sr)))):
            if len(block)<minimum*sr:continue
            n=min(10*sr,len(block))
            candidates=range(0,max(1,len(block)-n+1),sr)
            clean=[i for i in candidates if np.mean(np.abs(block[i:i+n])>.98)<.01 and np.mean(block[i:i+n]**2)>.000025]
            if not clean:continue
            def score_at(i):
                candidate=block[i:i+n]
                frames=np.array_split(candidate,max(1,len(candidate)//max(1,int(sr*.02))))
                rms=np.array([np.sqrt(np.mean(f*f)) for f in frames])
                occupancy=float(np.mean(rms>max(.005,float(np.max(rms))*.1)))
                # Prefer usable, sustained, unclipped speech, not loudness.
                return (round(occupancy,2),-float(np.mean(np.abs(candidate)>.98)),len(candidate))
            pos=max(clean,key=score_at)
            clip=block[pos:pos+n].copy();score=score_at(pos)
            peak=float(np.max(np.abs(clip)))
            if peak>.95:clip*=.95/peak
            source_segments.append(clip)
            if len(clip)>=3*sr and (best_score is None or score>best_score):best=clip;best_score=score;best_source=source_index
        if not source_segments:raise ValueError('reference_silent')
        selected.extend(source_segments)
        segment_sources.extend([source_index]*len(source_segments))
    if best is None:raise ValueError('reference_duration')
    vid='voice_'+secrets.token_hex(12);folder=voices_dir(HOME);folder.mkdir(parents=True,exist_ok=True)
    sf.write(folder/(vid+'.wav'),best,sr,subtype='PCM_16')
    if mode=='extended':sf.write(folder/(vid+'-extended.wav'),np.concatenate(selected),sr,subtype='PCM_16')
    archive=folder/'sources'/vid;archive.mkdir(parents=True)
    for index,path in enumerate(sources):shutil.copyfile(path,archive/str(index))
    data=dict(id=vid,name=name,category=category,reference_seconds=len(best)/sr,source_seconds=total/sr,source_count=len(sources),source_durations=durations,mode=mode,analyzed_segments=len(selected),segment_seconds=[len(c)/sr for c in selected] if mode=='extended' else [],segment_sources=segment_sources if mode=='extended' else [],selection_version=2,reference_source_index=best_source)
    if hidden:data['hidden']=True
    from ember_video.voice_job_io import write_json
    write_json(folder/(vid+'.json'),data)
    return data

class Engine:
    def __init__(self):self.tts=None;self.vc=None;self.asr=None;self.condition_cache={};self.espeech_worker=None;self.cosy_worker=None;self.qwen_worker=None;self.active_model=None

    def select_model(self,model):
        prefs=HOME/'engine-control.json'
        multiple=prefs.exists() and json.loads(prefs.read_text(encoding='utf-8')).get('allow_multiple',False)
        if not multiple:
            for name,key in [('cosyvoice3','cosy_worker'),('espeech_ru','espeech_worker'),('qwen3_1_7b','qwen_worker')]:
                worker=getattr(self,key)
                if worker and name!=model:
                    worker.close()
                    setattr(self,key,None)
            if model!='chatterbox' and self.tts is not None:
                self.tts=None
                self.training_adapter_key=''
                self.condition_cache.clear()
            if model!='convert':
                self.vc=None
        self.active_model=model

    def preload(self,model,folder,voice=None,language='he'):
        from local_gpu_slot import acquire,release
        from ember_video.voice_job_io import write_json
        gpu=acquire(timeout=1800)
        try:
            self.select_model(model)
            if model=='chatterbox':
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                from ember_video.voice_training import voice_adapter
                adapter=voice_adapter(voice,model,language) if voice else None
                key=str(adapter) if adapter else ''
                if self.tts is None or getattr(self,'training_adapter_key','')!=key:
                    self.tts=None;self.condition_cache.clear();gc.collect()
                    self.tts=load_chatterbox(ChatterboxMultilingualTTS)
                    if adapter:
                        from ember_video.voice_training_lora import merge
                        merge(self.tts.t3,adapter)
                    self.training_adapter_key=key
            elif model in ('cosyvoice3','espeech_ru','qwen3_1_7b'):
                from ember_video.voice_warm_worker import WarmWorker
                prefix={'cosyvoice3':'cosy','espeech_ru':'espeech','qwen3_1_7b':'qwen'}[model]
                key=prefix+'_worker';runtime='cosyvoice' if prefix=='cosy' else prefix
                worker=getattr(self,key)
                if worker is None:
                    worker=WarmWorker([str(HOME/(runtime+'-venv/Scripts/python.exe')),'-X','utf8',str(ROOT/('ember_video/voice_'+prefix+'.py')),'--serve'],ROOT,HOME/(prefix+'-runtime.log'),prefix=prefix)
                    setattr(self,key,worker)
                folder.mkdir(parents=True,exist_ok=True)
                write_json(folder/'spec.json',dict(preload_only=True,voice=voice,language=language))
                worker.run(folder,lambda **kw:None)
            else:raise ValueError('model_unavailable')
        except BaseException:
            self.clear_models();raise
        finally:
            self.unload_gpu();release(gpu)

    def clear_models(self):
        for key in ('espeech_worker','cosy_worker','qwen_worker'):
            worker=getattr(self,key,None)
            if worker:worker.close()
            setattr(self,key,None)
        self.tts=None;self.vc=None;self.asr=None;self.condition_cache.clear()
        self.training_adapter_key='';self.active_model=None
        import torch
        gc.collect();clear_cuda()

    def unload_gpu(self):
        import torch
        for model in (self.tts,self.vc):
            if model:
                for key in ('t3','s3gen','ve'):
                    module=getattr(model,key,None)
                    if module is not None:module.to('cpu')
                if getattr(model,'conds',None):model.conds.to('cpu')
                # Conversion conditioning contains CUDA tensors outside nn.Modules.
                if hasattr(model,'ref_dict'):model.ref_dict=None
                model.device='cpu'
        gc.collect();clear_cuda()

    def activate(self,model):
        for key in ('t3','s3gen','ve'):
            module=getattr(model,key,None)
            if module is not None:module.to(torch_device())
        if getattr(model,'conds',None):model.conds.to(torch_device())
        model.device=torch_device()

    def run(self,spec,folder,progress=lambda **kw:None):
        progress(stage='loading_runtime',fraction=None,eta_seconds=None)
        import numpy as np,soundfile as sf,librosa
        from local_gpu_slot import acquire,release
        started=time.perf_counter();mode=spec['mode']
        with LOCK:
            if mode=='edit':
                from voice_processing import process_audio
                wav,sr=load_audio(folder/'input')
                wav=process_audio(wav,sr,spec)
                sf.write(folder/'output.wav',wav,sr,subtype='PCM_16')
                return dict(audio='output.wav',duration=len(wav)/sr,elapsed=time.perf_counter()-started)
            # CPU int8 transcription preserves VRAM for the current 3D job.
            if mode=='transcribe':
                from faster_whisper import WhisperModel
                progress(stage='loading_model')
                if self.asr is None:
                    from ember_video.voice_models import snapshot_path
                    path=snapshot_path(HOME,'model-whisper')
                    self.asr=WhisperModel(str(path) if path else 'small',device='cpu',compute_type='int8',download_root=str(HOME/'models/whisper'))
                segments,info=self.asr.transcribe(str(folder/'input'),language=spec.get('language') or None,vad_filter=True,beam_size=5 if spec.get('quality')=='quality' else 1)
                lines=[]
                for segment in segments:
                    lines.append(dict(start=segment.start,end=segment.end,text=segment.text));progress(stage='transcribing',seconds=segment.end,total_seconds=info.duration,fraction=min(.99,segment.end/max(.01,info.duration)),eta_seconds=(time.perf_counter()-started)*max(0,info.duration-segment.end)/max(.01,segment.end))
                return dict(text=' '.join(s['text'].strip() for s in lines),segments=lines,language=info.language,elapsed=time.perf_counter()-started)
            progress(stage='waiting_gpu',fraction=None,eta_seconds=None)
            batch_gpu=getattr(self,'batch_gpu',None) if spec.get('model')=='cosyvoice3' else None
            gpu=batch_gpu or acquire(timeout=1800,check=lambda:progress(stage='waiting_gpu'))
            try:
                self.select_model(spec.get('model','chatterbox') if mode=='tts' else 'convert')
                voice=resolve_voice(spec.get('voice','general'),spec.get('language','he'));ref=reference(voice)
                pitch,speed=PRESETS.get(voice,(0,1));pitch+=float(spec.get('pitch',0));speed*=float(spec.get('speed',1))
                out=folder/'output.wav'
                if mode=='tts' and spec.get('model')=='espeech_ru':
                    from ember_video.voice_warm_worker import WarmWorker
                    self.unload_gpu()
                    progress(stage='loading_model')
                    if self.espeech_worker is None:
                        self.espeech_worker=WarmWorker([str(HOME/'espeech-venv/Scripts/python.exe'),'-X','utf8',str(ROOT/'ember_video/voice_espeech.py'),'--serve'],ROOT,HOME/'espeech-runtime.log')
                    self.espeech_worker.run(folder,progress)
                elif mode=='tts' and spec.get('model')=='cosyvoice3':
                    from ember_video.voice_warm_worker import WarmWorker
                    if self.cosy_worker is None:
                        self.cosy_worker=WarmWorker([str(HOME/'cosyvoice-venv/Scripts/python.exe'),'-X','utf8',str(ROOT/'ember_video/voice_cosy.py'),'--serve'],ROOT,HOME/'cosy-runtime.log',prefix='cosy')
                    self.cosy_worker.run(folder,progress,retain_gpu=batch_gpu is not None)
                elif mode=='tts' and spec.get('model')=='qwen3_1_7b':
                    from ember_video.voice_warm_worker import WarmWorker
                    self.unload_gpu()
                    if self.qwen_worker is None:
                        self.qwen_worker=WarmWorker([str(HOME/'qwen-venv/Scripts/python.exe'),'-X','utf8',str(ROOT/'ember_video/voice_qwen.py'),'--serve'],ROOT,HOME/'qwen-runtime.log',prefix='qwen')
                    self.qwen_worker.run(folder,progress)
                elif mode=='tts':
                    progress(stage='loading_model')
                    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                    if spec.get('language')=='he':
                        from voice_hebrew import frontend
                        from chatterbox.models.tokenizers import tokenizer
                        tokenizer._dicta=frontend(spec.get('hebrew_frontend','dicta'),HOME)
                    if spec.get('language')=='ru':
                        from ember_video.voice_russian import install as install_russian
                        from chatterbox.models.tokenizers import tokenizer
                        install_russian(tokenizer,HOME,folder)
                    from ember_video.voice_training import voice_adapter
                    adapter=voice_adapter(spec['voice'],'chatterbox',spec.get('language','he'))
                    adapter_key=str(adapter) if adapter else ''
                    if getattr(self,'training_adapter_key','')!=adapter_key:
                        self.tts=None;self.condition_cache.clear();gc.collect()
                    if self.tts is None:
                        self.tts=load_chatterbox(ChatterboxMultilingualTTS)
                        if adapter:
                            from ember_video.voice_training_lora import merge
                            merge(self.tts.t3,adapter)
                        self.training_adapter_key=adapter_key
                    if not adapter and os.environ.get('EMBER_VOICE_DISABLE_ACCELERATION')!='1':
                        from voice_acceleration import install
                        # CUDA graphs and half precision need a CUDA device.
                        cuda=torch_device()=='cuda'
                        install(self.tts,graph=cuda,cache_tokens=768)
                        if cuda and spec.get('quality','fast')!='quality':self.tts.t3.half()
                        else:
                            import torch
                            if next(self.tts.t3.parameters()).dtype!=torch.float32:
                                # Widening FP16 alone cannot recover the original FP32 weights.
                                from safetensors.torch import load_file
                                self.tts.t3.float()
                                self.tts.t3.load_state_dict(load_file(chatterbox_file('t3_mtl23ls_v3.safetensors')))
                    self.activate(self.tts)
                    progress(stage='conditioning')
                    # Restore a stable base voice after a custom reference request.
                    if not ref:
                        from chatterbox.mtl_tts import Conditionals
                        self.tts.conds=Conditionals.load(chatterbox_file('conds.pt'),map_location='cpu').to(torch_device())
                    else:
                        import copy,torch
                        key=(ref,Path(ref).stat().st_mtime_ns,float(spec.get('expression',.5)))
                        accelerated=spec.get('quality') in ('super_fast','ultra_fast')
                        if accelerated and key in self.condition_cache:
                            self.tts.conds=copy.deepcopy(self.condition_cache[key]).to(torch_device())
                        else:
                            with torch.inference_mode():self.tts.prepare_conditionals(ref,exaggeration=float(spec.get('expression',.5)))
                            if accelerated:
                                if len(self.condition_cache)>=4:self.condition_cache.pop(next(iter(self.condition_cache)))
                                self.condition_cache[key]=copy.deepcopy(self.tts.conds).to('cpu')
                        source_voice=Path(ref).stem
                        extended=voices_dir(HOME)/(source_voice+'-extended.wav')
                        if spec.get('quality')=='quality' and extended.exists():
                            import torch
                            samples,_=librosa.load(extended,sr=16000)
                            # Embedding averages preserve speaker identity across several utterances;
                            # the linguistic/decoder prompt remains a short continuous clean clip.
                            metadata=json.loads((voices_dir(HOME)/(source_voice+'.json')).read_text(encoding='utf-8'))
                            lengths=metadata.get('segment_seconds',[])
                            if lengths:
                                boundaries=np.rint(np.cumsum([0]+lengths)*16000).astype(int)
                                fragments=[samples[a:b] for a,b in zip(boundaries[:-1],boundaries[1:])]
                            else:
                                fragments=[samples[i:i+160000] for i in range(0,len(samples),160000) if len(samples[i:i+160000])>=48000]
                            with torch.inference_mode():
                                embeddings=self.tts.ve.embeds_from_wavs(fragments,sample_rate=16000)
                                combined=self.tts.ve.utt_to_spk_embed(embeddings)
                                self.tts.conds.t3.speaker_emb=torch.from_numpy(combined).unsqueeze(0).to(torch_device())
                    from voice_processing import process_audio
                    from voice_profiles import PROFILES,decoder_profile
                    from speech_director import render_plan
                    from ember_video.voice_script import prepare
                    segments=render_plan(prepare(spec),lambda text:chunks(text,min_sentence_chars=160 if spec.get('quality')=='fast' else 60))
                    parts=[segment['text'] for segment in segments];sr=self.tts.sr
                    (folder/'delivery-plan.json').write_text(json.dumps(segments,ensure_ascii=False,indent=2),encoding='utf-8')
                    with sf.SoundFile(out,'w',samplerate=sr,channels=1,subtype='PCM_16') as stream:
                        for i,text in enumerate(parts):
                            segment=segments[i]
                            from voice_pronunciation import apply as pronounce
                            text=pronounce(text,spec.get('pronunciations',{}),spec.get('letter_rules',{}))
                            if segment['pause_before']:stream.write(np.zeros(int(sr*segment['pause_before'])))
                            from voice_progress import observe_generation
                            from ember_video.voice_chatterbox import REPETITION_PENALTY
                            with decoder_profile(self.tts,spec.get('quality','fast')),observe_generation(self.tts,progress,i,parts):
                                from ember_video.voice_processing import seed_take
                                seed_take(spec,i)
                                wav=self.tts.generate(text,language_id=spec.get('language','he'),audio_prompt_path=None,exaggeration=segment['expression'],cfg_weight=PROFILES[spec.get('quality','fast')]['cfg'] if ref else 0,temperature=.65,repetition_penalty=REPETITION_PENALTY).detach().cpu().numpy().reshape(-1)
                            progress(stage='finishing',eta_seconds=None)
                            wav=process_audio(wav,sr,{**spec,'pitch':pitch,'speed':segment['speed']})
                            stream.write(wav)
                            if i<len(parts)-1:stream.write(np.zeros(int(sr*segment['pause_after'])))
                            progress(completed=i+1,total=len(parts),fraction=(i+1)/len(parts)*.98)
                elif mode=='convert':
                    if not ref:raise ValueError('conversion_reference_required')
                    from chatterbox.vc import ChatterboxVC
                    progress(stage='loading_model')
                    if self.vc is None:
                        # The installer cache has no 'main' ref, so from_pretrained fails offline.
                        from ember_video.voice_chatterbox import checkpoint
                        self.vc=ChatterboxVC.from_local(checkpoint(HOME),device='cpu')
                    self.activate(self.vc)
                    self.vc.set_target_voice(ref)
                    audio,sr=load_audio(folder/'input');sr_out=self.vc.sr;step=20*sr
                    if len(audio)>3600*sr:raise ValueError('input_too_long')
                    with sf.SoundFile(out,'w',samplerate=sr_out,channels=1,subtype='PCM_16') as stream:
                        for start in range(0,len(audio),step):
                            progress(stage='converting',fraction=start/max(1,len(audio)))
                            clip=folder/'chunk.wav';sf.write(clip,audio[start:start+step],sr)
                            from functools import partial
                            from unittest.mock import patch
                            backend=self.vc.s3gen
                            inference=partial(backend.inference,n_cfm_timesteps=spec.get('conversion_steps',10))
                            with patch.object(backend,'inference',inference):
                                wav=self.vc.generate(str(clip)).detach().cpu().numpy().reshape(-1)
                            # Short fades eliminate discontinuities at bounded segment edges.
                            fade=min(int(sr_out*.01),len(wav)//2)
                            if fade:wav[:fade]*=np.linspace(0,1,fade);wav[-fade:]*=np.linspace(1,0,fade)
                            stream.write(wav);progress(seconds=min(start+step,len(audio))/sr,total_seconds=len(audio)/sr,fraction=min(.99,(start+step)/len(audio)),eta_seconds=(time.perf_counter()-started)*max(0,len(audio)-start-step)/max(1,start+step))
                    (folder/'chunk.wav').unlink(missing_ok=True)
                else:raise ValueError('mode_invalid')
                info=sf.info(out)
                return dict(audio='output.wav',voice_id=voice,duration=info.duration,elapsed=time.perf_counter()-started)
            finally:
                if batch_gpu is None:self.unload_gpu();release(gpu)
