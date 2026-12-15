"""Local synthetic-reference integration checks; no personal voice or campaign writes."""
import json,shutil
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from voice_engine import Engine,HOME,enroll

root=HOME/'validation/reference';root.mkdir(parents=True,exist_ok=True)
samples,sr=sf.read(HOME/'validation/he/output.wav')
# Exercise the full 34-minute ingestion path, without pretending this is voice training.
long=root/'long.wav';sf.write(long,np.resize(samples,34*60*sr),sr)
voice=enroll(long,'QA synthetic reference','general','extended')
engine=Engine();report={'enrollment':voice}
try:
    for mode in ('tts','convert'):
        folder=root/mode;folder.mkdir(exist_ok=True)
        shutil.copyfile(HOME/'validation/he/output.wav',folder/'input')
        catalog=json.loads((Path(__file__).resolve().parents[1]/'app/locales/ru.json').read_text(encoding='utf-8'))
        report[mode]=engine.run(dict(mode=mode,voice=voice['id'],quality='quality',language='he',text=catalog['ui.local_voice.sample_he']),folder)
        report[mode]['allocated_gpu_bytes_after']=torch.cuda.memory_allocated()
        assert report[mode]['duration']>1
    (root/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
finally:
    long.unlink(missing_ok=True)
    for suffix in ('.json','.wav','-extended.wav'):(HOME/'voices'/(voice['id']+suffix)).unlink(missing_ok=True)
