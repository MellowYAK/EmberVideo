"""Explicit local-only model smoke test; no campaign mutation or paid requests."""
import os,json,sys,shutil
from pathlib import Path
from voice_engine import Engine,HOME
os.environ['HF_HUB_OFFLINE']='1'
root=HOME/'validation';root.mkdir(exist_ok=True)
catalog=json.loads((Path(__file__).resolve().parents[1]/'app/locales/ru.json').read_text(encoding='utf-8'))
engine=Engine();report={}
for language in ('he','ru','en'):
    folder=root/language;folder.mkdir(exist_ok=True)
    report[language]=engine.run(dict(mode='tts',text=catalog['ui.local_voice.sample_'+language],language=language,voice='general',quality='quality'),folder)
    shutil.copyfile(folder/'output.wav',folder/'input')
    report[language]['transcription']=engine.run(dict(mode='transcribe',language=language,quality='quality'),folder)
    (root/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:{'duration':v['duration'],'elapsed':v['elapsed']} for k,v in report.items()}))
