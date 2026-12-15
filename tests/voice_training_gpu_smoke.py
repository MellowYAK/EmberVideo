"""Explicit synthetic GPU acceptance; no real speaker data and no persistent voice."""
import sys,tempfile,json,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'scripts'),str(ROOT/'ember_video')]
from ember_video.voice_training_worker import train,f5_samples,chatter_samples
from voice_engine import HOME
from ember_video.voice_job_io import write_json,read_json
import numpy as np,soundfile as sf
os.environ['HF_HUB_OFFLINE']='1'
language=sys.argv[1];engine='espeech_ru' if language=='ru' else 'chatterbox'
with tempfile.TemporaryDirectory(dir=HOME/'tmp',prefix='training-synthetic-') as tmp:
    p=Path(tmp);(p/'clips').mkdir();clips=[]
    catalog=json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
    text='בדיקה קצרה של מערכת הקול.' if language=='he' else 'Проверка системы голоса.'
    for i in range(6):
        ident=f'{i:016x}';samples=np.arange(24000*4)/24000
        wave=.08*np.sin(2*np.pi*(190+i*20)*samples)*(0.4+0.6*np.sin(2*np.pi*3*samples)**2)
        sf.write(p/'clips'/(ident+'.wav'),wave,24000)
        clips.append(dict(id=ident,included=True,text=text,duration=4))
    write_json(p/'dataset.json',clips)
    train(p,dict(engine=engine,language=language,settings=dict(steps=4)))
    receipt=read_json(p/'receipt.json');assert (p/'adapter.pt').stat().st_size>1000
    import torch,gc
    from ember_video.voice_training_lora import merge
    gc.collect();torch.cuda.empty_cache()
    root,model,loss,data=(f5_samples if language=='ru' else chatter_samples)(p,dict(language=language),clips[:1])
    checkpoint=torch.load(p/'adapter.pt',map_location='cpu',weights_only=True)
    name=checkpoint['names'][0];before=model.get_submodule(name).weight.detach().clone()
    merge(model,p/'adapter.pt')
    assert not torch.equal(before,model.get_submodule(name).weight), 'Saved adapter did not change the fresh base model'
    root.to('cuda');root.eval()
    with torch.no_grad(),torch.autocast('cuda',dtype=torch.float16):assert torch.isfinite(loss(data[0]))
    receipt['fresh_base_adapter_reload_verified']=True
    print(json.dumps(receipt),flush=True)
