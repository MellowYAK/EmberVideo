"""Instruction-conditioned CosyVoice LoRA, using the upstream causal loss."""
def samples(p,row,clips):
    import gc,torch
    from ember_video.voice_engine import HOME
    from ember_video.voice_cosy import load
    from ember_video.voice_cosy_control import instruction
    from ember_video.voice_training_worker import progress
    from ember_video.voice_job_io import write_json
    engine=load(HOME)
    model=engine.model.llm.cpu().float()
    front=engine.frontend
    front.device=torch.device('cpu')
    del engine
    gc.collect();torch.cuda.empty_cache()
    cache=p/'cosy-tokens';cache.mkdir(exist_ok=True)
    data=[];styles={}
    for i,c in enumerate(clips):
        style=c.get('style','neutral');prompt=instruction(style)
        # Cache only acoustic tokens; edited transcript/instruction is retokenized.
        path=cache/(c['id']+'.pt')
        with torch.no_grad():
            if path.exists():sp=torch.load(path,weights_only=True,map_location='cpu')
            else:
                sp,_=front._extract_speech_token(str(p/'clips'/(c['id']+'.wav')))
                sp=sp.cpu().long();torch.save(sp,path)
            tt,_=front._extract_text_token(c['text'])
            it,_=front._extract_text_token(prompt)
        batch={'text_token':tt.long(),'speech_token':sp,'instruct_token':it.long()}
        for key in tuple(batch):batch[key+'_len']=torch.tensor([batch[key].shape[1]],dtype=torch.int32)
        data.append(batch);styles[style]=styles.get(style,0)+1
        progress(p,'encoding',completed=i+1,total=len(clips))
    del front;gc.collect()
    model.llm.model.config.use_cache=False
    model.llm.model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    write_json(p/'instruction-training.json',dict(styles=styles,instruct_tokens=True,base_model='Fun-CosyVoice3-0.5B-2512',model_revision='29e01c4e8d000f4bcd70751be16fa94bf3d85a18'))
    def loss(item):return model(item,torch.device('cuda'))['loss']
    return model,model,loss,data
