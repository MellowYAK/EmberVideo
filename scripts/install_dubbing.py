"""Install isolated CPU dubbing dependencies and retain upstream model evidence."""
import sys,json,subprocess,urllib.request,zipfile,tarfile,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import os
AUDIO_HOME=Path(os.environ.get('EMBER_VOICE_HOME',ROOT/'.tools/voice'))
base=AUDIO_HOME/'dubbing-venv';models=AUDIO_HOME/'models/dubbing';models.mkdir(parents=True,exist_ok=True)
python=base/'Scripts/python.exe'
if not python.exists():subprocess.run([sys.executable,'-m','venv',str(base)],check=True)
(base/'Lib/site-packages/ember-voice.pth').write_text(str((AUDIO_HOME/'venv/Lib/site-packages').resolve())+'\n')
subprocess.run([str(python),str(ROOT/'scripts/setup_pip_progress.py'),'install','sherpa-onnx==1.12.40','sentencepiece'],check=True)
expected=['ru-en.argosmodel','en-ru.argosmodel','he-en.argosmodel','en-he.argosmodel','ar-en.argosmodel','segmentation.tar.bz2','embedding.onnx']
ready={name for name in expected if (models/name).is_file()}
def report():print(f'EMBER_TRANSFER: {len(ready)}|{len(expected)}|closed',flush=True)
report()
def fetch(url,name):
 p=models/name
 if not p.is_file() or not p.stat().st_size:
  import shutil
  tmp=p.with_suffix(p.suffix+'.part')
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=90) as response,tmp.open('wb') as output:shutil.copyfileobj(response,output)
  tmp.replace(p)
 ready.add(name);report()
 return p
index=json.load(urllib.request.urlopen('https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json'))
evidence=[]
for src,dst in [('ru','en'),('en','ru'),('he','en'),('en','he'),('ar','en')]:
 row=next(r for r in index if r['from_code']==src and r['to_code']==dst)
 p=fetch(row['links'][0],src+'-'+dst+'.argosmodel');target=models/(src+'-'+dst)
 target.mkdir(exist_ok=True)
 with zipfile.ZipFile(p) as z:
   for member in z.infolist():
    dest=(target/member.filename).resolve()
    if not dest.is_relative_to(target.resolve()):raise ValueError('archive_path')
    if member.is_dir():continue
    with z.open(member) as f:expected_hash=hashlib.file_digest(f,'sha256').hexdigest()
    if dest.is_file():
     with dest.open('rb') as f:
      if hashlib.file_digest(f,'sha256').hexdigest()==expected_hash:continue
    z.extract(member,target)
 evidence.append(dict(**row,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
url='https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2'
p=fetch(url,'segmentation.tar.bz2')
with tarfile.open(p) as archive:archive.extractall(models,filter='data')
evidence.append(dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
url='https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_eres2net_sv_en_voxceleb_16k.onnx'
p=fetch(url,'embedding.onnx');evidence.append(dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(models/'sources.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print('ready')
