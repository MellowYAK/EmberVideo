"""Standalone GPU worker. Never mixes waveform speech on top of other speech."""
import sys, os, json, copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'ember_video'),str(ROOT/'scripts')]

def normalized_weights(values):
    total=sum(values)
    if total<=0:raise ValueError('invalid')
    return [v/total for v in values]

def equalize(wave,sr,gains):
    import numpy as np
    from scipy.signal import lfilter
    result=np.asarray(wave,dtype=np.float64)
    # Three bounded peaking bands; neutral settings are bitwise unchanged.
    for freq,db in zip((120,1000,6000),gains):
        if not db:continue
        a=10**(db/40);w=2*np.pi*freq/sr;alpha=np.sin(w)/(2*.7);c=np.cos(w)
        b=np.array([1+alpha*a,-2*c,1-alpha*a]);den=np.array([1+alpha/a,-2*c,1-alpha/a])
        result=lfilter(b/den[0],den/den[0],result)
    peak=np.max(np.abs(result)) if len(result) else 0
    if peak>.95:result*=.95/peak
    return result.astype(np.float32)

def main(p):
    import torch,numpy as np,soundfile as sf
    from voice_engine import Engine,HOME,enroll,load_audio
    from local_gpu_slot import acquire,release
    from ember_video.voice_job_io import write_json
    from ember_video.voice_designer import Design
    spec=Design(**json.loads((p/'recipe.json').read_text(encoding='utf-8')))
    weights=normalized_weights([s.weight for s in spec.sources])
    if len(weights)==1:wave,sr=load_audio(p/'source-0.wav')
    else:
        os.environ['HF_HOME']=str(HOME/'models');os.environ['HF_HUB_OFFLINE']='1'
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        from chatterbox.models.tokenizers import tokenizer
        from ember_video.voice_russian import install
        from ember_video.voice_chatterbox import load,REPETITION_PENALTY
        lease=acquire(timeout=300,check=lambda:None)
        try:
            model=load(ChatterboxMultilingualTTS,HOME);Engine().activate(model)
            install(tokenizer,HOME,p);conditions=[]
            for i in range(len(weights)):
                with torch.inference_mode():model.prepare_conditionals(str(p/f'source-{i}.wav'),exaggeration=.5)
                conditions.append(copy.deepcopy(model.conds))
            def mix(tensors):
                value=sum(x*w for x,w in zip(tensors,weights))
                norm=sum(x.norm(dim=-1,keepdim=True)*w for x,w in zip(tensors,weights))
                return torch.nn.functional.normalize(value,dim=-1)*norm
            result=copy.deepcopy(conditions[0])
            result.t3.speaker_emb=mix([c.t3.speaker_emb for c in conditions])
            result.t3.cond_prompt_speech_tokens=conditions[-1].t3.cond_prompt_speech_tokens
            result.t3.cond_prompt_speech_emb=conditions[-1].t3.cond_prompt_speech_emb
            result.gen['embedding']=mix([c.gen['embedding'] for c in conditions])
            n=min(150//len(weights),*[c.gen['prompt_token'].shape[1] for c in conditions])
            result.gen['prompt_token']=torch.cat([c.gen['prompt_token'][:,:n] for c in conditions],dim=1)
            result.gen['prompt_feat']=torch.cat([c.gen['prompt_feat'][:,:2*n] for c in conditions],dim=1)
            result.gen['prompt_token_len']=torch.full_like(result.gen['prompt_token_len'],len(weights)*n)
            result.gen['prompt_feat_len']=torch.full_like(result.gen['prompt_token_len'],2*len(weights)*n)
            model.conds=result;torch.manual_seed(43129)
            catalog=json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
            text=catalog['ui.local_voice.design_sample_'+spec.language]
            with torch.inference_mode():wave=model.generate(text,language_id=spec.language,audio_prompt_path=None,exaggeration=.5,cfg_weight=.5,temperature=.65,repetition_penalty=REPETITION_PENALTY).cpu().numpy().reshape(-1)
            sr=model.sr
        finally:release(lease)
    wave=equalize(wave,sr,[spec.bass,spec.mid,spec.treble]);sf.write(p/'mixed.wav',wave,sr,subtype='PCM_16')
    v=enroll(p/'mixed.wav',spec.name,'adult_male' if spec.gender=='male' else 'adult_female' if spec.gender=='female' else 'general','extended',hidden=True)
    v.update(language=spec.language,gender=spec.gender,design_recipe=spec.model_dump(),source_names=[spec.name+'.wav'])
    from ember_video.voice_processing import Processing,save
    from ember_video.library_paths import voices_dir
    save(HOME,v['id'],Processing(model='espeech_ru' if spec.language=='ru' else 'chatterbox',quality='quality').model_dump())
    v.pop('hidden',None);write_json(voices_dir(HOME)/(v['id']+'.json'),v)
    write_json(p/'result.json',dict(voice_id=v['id'],duration=len(wave)/sr,weights=weights))

if __name__=='__main__':main(Path(sys.argv[1]))
