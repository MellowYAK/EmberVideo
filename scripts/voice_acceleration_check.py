"""Local synthetic multilingual/reference regression; retains WAVs for listening."""
import os,json,time,shutil,hashlib
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
import torch
import voice_engine
from voice_engine import Engine,HOME,ROOT
catalog=json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
root=HOME/'validation/acceleration';root.mkdir(parents=True,exist_ok=True)
engine=Engine();report={}
for mode in ('baseline','quality','fast','quality_return'):
    os.environ['EMBER_VOICE_DISABLE_ACCELERATION']='1' if mode=='baseline' else '0'
    for language in ('he','ru','en'):
        folder=root/(mode+'-'+language);folder.mkdir(exist_ok=True)
        torch.manual_seed(42);torch.cuda.manual_seed_all(42)
        start=time.perf_counter()
        result=engine.run(dict(mode='tts',text=catalog['ui.local_voice.sample_'+language],language=language,voice='general',quality='fast' if mode=='fast' else 'quality'),folder)
        result['wall_seconds']=time.perf_counter()-start
        result['sha256']=hashlib.sha256((folder/'output.wav').read_bytes()).hexdigest()
        result['cuda_allocated_after']=torch.cuda.memory_allocated()
        report[folder.name]=result
        (root/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(folder.name,result,flush=True)
assert report['quality-he']['sha256']==report['quality_return-he']['sha256']
# Exercise CFG with a synthetic reference, without enrolling a user voice.
original=voice_engine.reference
voice_engine.reference=lambda _:str(root/'baseline-he/output.wav')
folder=root/'fast-reference';folder.mkdir(exist_ok=True)
try:
    report[folder.name]=engine.run(dict(mode='tts',text=catalog['ui.local_voice.sample_he'],language='he',voice='qa',quality='fast'),folder)
finally:voice_engine.reference=original
for name,result in report.items():
    folder=root/name;shutil.copyfile(folder/'output.wav',folder/'input')
    language=name.rsplit('-',1)[-1];language='he' if language=='reference' else language
    result['transcription']=engine.run(dict(mode='transcribe',language=language,quality='quality'),folder)['text']
    (root/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
