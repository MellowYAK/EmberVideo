import json,os,sys
from pathlib import Path
from voice_engine import Engine,HOME,profiles
os.environ['HF_HUB_OFFLINE']='1'
root=HOME/'validation/library';root.mkdir(parents=True,exist_ok=True)
catalog=json.loads(Path('app/locales/ru.json').read_text(encoding='utf-8'))
engine=Engine();report=json.loads((root/'report.json').read_text(encoding='utf-8')) if (root/'report.json').exists() else {}
for v in profiles():
 if v['id']=='general':continue
 if len(sys.argv)>1 and v['id'] not in sys.argv[1:]:continue
 folder=root/v['id'];folder.mkdir(exist_ok=True)
 spec=dict(mode='tts',text=catalog['ui.local_voice.sample_'+v['language']],language=v['language'],voice=v['id'],quality='fast')
 result=engine.run(spec,folder)
 report[v['id']]=result
 (root/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(v['id'],result,flush=True)
