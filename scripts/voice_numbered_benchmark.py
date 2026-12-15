"""Measure shipped local modes on fixed Russian text; retain audio for comparison."""
import os,json,time
os.environ['HF_HUB_OFFLINE']='1'
import torch
from voice_engine import Engine,HOME,ROOT
catalog=json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
root=HOME/'benchmarks'/'release-0294';root.mkdir(parents=True,exist_ok=True)
engine=Engine();report=[]
for voice in ('library_denis','library_golos_ru_01'):
 for quality in ('fast','super_fast','ultra_fast','fast','super_fast','ultra_fast'):
  folder=root/str(len(report));folder.mkdir(exist_ok=True)
  torch.manual_seed(42);torch.cuda.manual_seed_all(42);start=time.perf_counter()
  result=engine.run(dict(mode='tts',voice=voice,language='ru',quality=quality,text=catalog['ui.local_voice.sample_ru']),folder)
  result.update(quality=quality,wall_seconds=time.perf_counter()-start)
  report.append(result);(root/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(result),flush=True)
