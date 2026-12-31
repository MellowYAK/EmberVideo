"""Isolated CPU preparation and low-memory, batch-one LoRA training workers."""
import os,sys,time,secrets,json,random,hashlib,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'ember_video'),str(ROOT/'scripts')]
from voice_engine import HOME
from ember_video.voice_job_io import read_json,write_json
from ember_video.library_paths import folder,training_dir,whisper

def progress(p,stage,**data):write_json(p/'progress.json',dict(stage=stage,**data))

def prepare(p,row):
    import numpy as np,soundfile as sf
    from voice_engine import load_audio
    from faster_whisper import WhisperModel
    model=WhisperModel(whisper(HOME),device='cpu',compute_type='int8',download_root=str(HOME/'models/whisper'),local_files_only=True)
    out=p/'clips';out.mkdir(exist_ok=True);clips=[];total=0
    for index,source in enumerate(row['sources']):
        progress(p,'transcribing',completed=index,total=len(row['sources']))
        audio,sr=load_audio(p/(source['id']+'.source'));total+=len(audio)/sr
        if total>7200:raise ValueError('training_limit')
        lines,_=model.transcribe(str(p/(source['id']+'.source')),language=row['language'],beam_size=5,vad_filter=True,word_timestamps=True)
        for line in lines:
            group=[]
            def emit(words):
                if not words:return
                start=max(0,words[0].start-.08);end=min(len(audio)/sr,words[-1].end+.08)
                if not .5<=end-start<=8.5:return
                wave=audio[int(start*sr):int(end*sr)]
                if not len(wave):return
                cid=secrets.token_hex(8);sf.write(out/(cid+'.wav'),wave,sr)
                clipped=float(np.mean(np.abs(wave)>=.98));rms=float(np.sqrt(np.mean(wave**2)))
                clips.append(dict(id=cid,source_id=source['id'],start=start,end=end,duration=end-start,text=''.join(w.word for w in words).strip(),included=clipped<.01 and rms>.005,clipping=clipped,rms=rms))
            for word in line.words or []:
                if group and word.end-group[0].start>7.5:emit(group);group=[]
                group.append(word)
            emit(group)
    if not clips:raise ValueError('training_data_short')
    write_json(p/'dataset.json',clips)
    progress(p,'review',clips=len(clips),source_seconds=total,usable_seconds=sum(x['duration'] for x in clips if x['included']))

def auto_review(p,row):
    import re
    from faster_whisper import WhisperModel
    model=WhisperModel(whisper(HOME),device='cpu',compute_type='int8',download_root=str(HOME/'models/whisper'),local_files_only=True)
    clips=read_json(p/'dataset.json')
    def words(text):
        return re.findall(r"[^\W_]+",text.casefold().replace('ё','е'))
    for index,clip in enumerate(clips):
        if clip.get('reviewed'):continue
        if clip['included']:
            segments,_=model.transcribe(str(p/'clips'/(clip['id']+'.wav')),language=row['language'],beam_size=5,condition_on_previous_text=False)
            segments=list(segments)
            heard=' '.join(segment.text.strip() for segment in segments)
            clip['review_transcript']=heard
            clip['included']=bool(words(heard)) and words(heard)==words(clip['text']) and all(seg.avg_logprob>=-0.8 and seg.no_speech_prob<0.5 for seg in segments)
        clip.update(reviewed=True,review_method='clip_asr')
        progress(p,'transcribing',completed=index+1,total=len(clips))
    write_json(p/'dataset.json',clips)

def f5_samples(p,row,clips):
    import torch,soundfile as sf
    from f5_tts.infer.utils_infer import load_model
    from f5_tts.model import DiT
    from voice_russian import frontend
    from voice_espeech import model_text
    weights=folder(HOME,'espeech')
    model=load_model(DiT,dict(dim=1024,depth=22,heads=16,ff_mult=2,text_dim=512,conv_layers=4),str(weights/'espeech_tts_rlv2.pt'),vocab_file=str(weights/'vocab.txt'),device='cpu')
    model.transformer.checkpoint_activations=True
    front=frontend(HOME);data=[]
    for i,c in enumerate(clips):
        wave,sr=sf.read(p/'clips'/(c['id']+'.wav'),dtype='float32')
        assert sr==24000
        with torch.no_grad():mel=model.mel_spec(torch.from_numpy(wave)[None]).permute(0,2,1)
        data.append((mel,model_text(c['text'],front)))
        progress(p,'encoding',completed=i+1,total=len(clips))
    def loss(item):return model(item[0].to('cuda'),text=[item[1]])[0]
    return model,model.transformer,loss,data

def chatter_samples(p,row,clips):
    import torch,torch.nn.functional as F,librosa
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS,punc_norm
    from ember_video.voice_chatterbox import load
    model=load(ChatterboxMultilingualTTS,HOME)
    with torch.no_grad():model.prepare_conditionals(str(p/'reference.wav'),exaggeration=.5)
    # Fixed independent reference, never the target utterance as its own prompt.
    cond=copy.deepcopy(model.conds.t3);data=[]
    if row['language']=='he':
        from voice_hebrew import frontend
        from chatterbox.models.tokenizers import tokenizer
        front=frontend('dicta',HOME)
        tokenizer._dicta=front
    for i,c in enumerate(clips):
        wave,_=librosa.load(p/'clips'/(c['id']+'.wav'),sr=16000)
        with torch.no_grad():tokens,length=model.s3gen.tokenizer([wave])
        tokens=tokens[:,:int(length[0])].long()
        speech=F.pad(F.pad(tokens,(1,0),value=model.t3.hp.start_speech_token),(0,1),value=model.t3.hp.stop_speech_token)
        text=front.add_diacritics(c['text']) if row['language']=='he' else c['text']
        tt=model.tokenizer.text_to_tokens(punc_norm(text),language_id=row['language'])
        tt=F.pad(F.pad(tt,(1,0),value=model.t3.hp.start_text_token),(0,1),value=model.t3.hp.stop_text_token)
        data.append((tt,speech))
        progress(p,'encoding',completed=i+1,total=len(clips))
    t3=model.t3
    # Acoustic networks aren't needed for backpropagation. Keep them off the GPU.
    del model
    t3.tfmr.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    def loss(item):
        tt,sp=(x.to('cuda') for x in item);cc=copy.deepcopy(cond).to(device='cuda')
        # Autoregressive teacher forcing: predict NEXT speech token, never self-token.
        output=t3(t3_cond=cc,text_tokens=tt,text_token_lens=torch.tensor([tt.shape[1]],device='cuda'),speech_tokens=sp[:,:-1],speech_token_lens=torch.tensor([sp.shape[1]-1],device='cuda'),training=True)
        return F.cross_entropy(output.speech_logits.reshape(-1,output.speech_logits.shape[-1]).float(),sp[:,1:].reshape(-1))
    return t3,t3,loss,data

def train(p,row):
    import torch,shutil
    from local_gpu_slot import acquire,release
    from ember_video.voice_training_lora import attach,save
    if not torch.cuda.is_available():raise RuntimeError('training_no_gpu')
    torch.manual_seed(43129)
    clips=[c for c in read_json(p/'dataset.json') if c['included']]
    if len(clips)<5 or max(c['duration'] for c in clips)<3:raise ValueError('training_data_short')
    reference=max(clips,key=lambda c:c['duration']);clips.remove(reference)
    random.Random(43129).shuffle(clips)
    shutil.copyfile(p/'clips'/(reference['id']+'.wav'),p/'reference.wav')
    count=max(1,len(clips)//10);validation=clips[:count];train_clips=clips[count:]
    write_json(p/'split.json',dict(reference=reference['id'],train=[x['id'] for x in train_clips],validation=[x['id'] for x in validation]))
    def check():
        if (p/'cancel').exists():raise RuntimeError('training_cancelled')
    lease=acquire(timeout=600,check=check)
    try:
        progress(p,'loading_model')
        if row['engine']=='cosyvoice3':
            from ember_video.voice_cosy_training import samples
        else:samples=f5_samples if row['engine']=='espeech_ru' else chatter_samples
        root,model,loss,data=samples(p,row,train_clips+validation)
        names=attach(model);root.to('cuda');root.train()
        params=[v for v in model.parameters() if v.requires_grad]
        optimizer=torch.optim.AdamW(params,lr=1e-4)
        scaler=torch.amp.GradScaler('cuda');torch.cuda.reset_peak_memory_stats()
        steps=row['settings']['steps'];started=time.monotonic();optimizer.zero_grad(set_to_none=True)
        train_data=data[:len(train_clips)];valid_data=data[len(train_clips):];metrics=[]
        for step in range(steps):
            if (p/'cancel').exists():raise RuntimeError('training_cancelled')
            with torch.autocast('cuda',dtype=torch.float16):value=loss(train_data[step%len(train_data)])
            if not torch.isfinite(value):raise RuntimeError('training_failed')
            scaler.scale(value/4).backward()
            if (step+1)%4==0 or step+1==steps:
                scaler.unscale_(optimizer);torch.nn.utils.clip_grad_norm_(params,1)
                scaler.step(optimizer);scaler.update();optimizer.zero_grad(set_to_none=True)
            progress(p,'training',completed=step+1,total=steps,loss=float(value.detach()),peak_vram_mb=round(torch.cuda.max_memory_allocated()/1024**2),elapsed=round(time.monotonic()-started))
        root.eval()
        with torch.no_grad(),torch.autocast('cuda',dtype=torch.float16):
            for item in valid_data[:10]:metrics.append(float(loss(item)))
        save(model,names,p/'adapter.pt')
        write_json(p/'receipt.json',dict(engine=row['engine'],language=row['language'],steps=steps,validation_loss=sum(metrics)/len(metrics),train_clips=len(train_clips),validation_clips=len(validation),rank=8,base_model={'espeech_ru':'espeech_tts_rlv2','cosyvoice3':'Fun-CosyVoice3-0.5B-2512'}.get(row['engine'],'chatterbox_v3'),dataset_sha256=hashlib.sha256((p/'dataset.json').read_bytes()).hexdigest(),quality_verified=False,peak_vram_mb=round(torch.cuda.max_memory_allocated()/1024**2)))
        progress(p,'trained',completed=steps,total=steps)
    finally:release(lease)

if __name__=='__main__':
    os.environ['HF_HUB_OFFLINE']='1';os.environ['HF_HOME']=str(HOME/'models')
    ident,action=sys.argv[1:];p=training_dir(HOME)/ident
    try:
        row=read_json(p/'session.json')
        {'prepare':prepare,'auto_review':auto_review,'train':train}[action](p,row)
    except Exception as exc:
        key='training_memory' if 'out of memory' in str(exc).lower() else str(exc) if str(exc) in ('training_no_gpu','training_cancelled','training_data_short','training_limit') else 'training_failed'
        write_json(p/'failure.json',dict(error_key=key))
        raise
