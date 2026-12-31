"""Revisioned dubbing workspaces; long operations run outside the HTTP process."""
import json,os,threading,time,uuid,subprocess,hashlib
from concurrent.futures import ThreadPoolExecutor
from typing import Literal
from fastapi import APIRouter,HTTPException,UploadFile,File,Form
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field,ConfigDict,model_validator
from .config import ROOT,t
from . import media
from .voice_job_io import write_json as atomic_write

def write_json(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 atomic_write(path,data)

router=APIRouter(prefix='/dubbing');lock=threading.RLock();pool=ThreadPoolExecutor(max_workers=1)
BUSY=('queued','running');LANGUAGES=('ru','he','en')
def folder(ident):return media.item('dubbing',ident)
def read(ident):
 p=folder(ident)/'project.json'
 if not p.is_file():raise HTTPException(404,t('missing'))
 row=json.loads(p.read_text(encoding='utf-8'));row.setdefault('min_speed_percent',105);row.setdefault('auto_correct',True)
 if row.get('clip_id'):row['source_clip_id']=row['clip_id']
 elif (folder(ident)/'source-download.json').is_file():row['source_clip_id']=json.loads((folder(ident)/'source-download.json').read_text())['id']
 path=folder(ident)/'source-captions.json'
 if path.exists():
  from .source_captions import evidence
  captions=json.loads(path.read_text(encoding='utf-8'))
  row['source_captions']={**captions,'tracks':[{k:v for k,v in track.items() if k!='cues'} for track in captions['tracks']]}
  row['caption_evidence']=evidence(row,captions)
 return row
def save(row):write_json(folder(row['id'])/'project.json',{k:v for k,v in row.items() if k not in ('caption_evidence','source_captions')})
def state(ident,**values):
 with lock:
  row=read(ident);row.update(values,updated_at=time.time());save(row);return row
def runtime():return media.AUDIO_HOME/'dubbing-venv/Scripts/python.exe'
class Strict(BaseModel):model_config=ConfigDict(extra='forbid')
class Create(Strict):
 auto_correct:bool=True
 min_speed_percent:float=Field(default=105,ge=50,le=200,allow_inf_nan=False)
 request_id:str=Field(default='',max_length=100,pattern=r'^[a-zA-Z0-9_-]*$')
 name:str=Field(min_length=1,max_length=200)
 source_language:Literal['auto','ru','he','en','ar']='auto'
 source_languages:list[Literal['ru','he','en','ar']]=Field(default_factory=list,max_length=4)
 language_hint:str=Field(default='',max_length=1000)
 target_language:Literal['ru','he','en']='he'
 speaker_count:int=Field(default=0,ge=0,le=12)
 youtube_url:str=Field(default='',max_length=2000)
 clip_id:str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
 download_url:str=Field(default='',max_length=8000)
class Segment(Strict):
 id:str=Field(pattern=r'^[a-f0-9]{32}$')
 start:float=Field(ge=0,le=1800,allow_inf_nan=False)
 end:float=Field(gt=0,le=1800,allow_inf_nan=False)
 speaker:str=Field(pattern=r'^speaker_[0-9]{1,3}$')
 text:str=Field(default='',max_length=2000)
 translation:str=Field(default='',max_length=2000)
 uncertain:bool=False
 language:Literal['','ru','he','en','ar']=''
 @model_validator(mode='after')
 def timing(self):
  if self.end<=self.start:raise ValueError('invalid')
  return self
class Speaker(Strict):
 id:str=Field(pattern=r'^speaker_[0-9]{1,3}$')
 name:str=Field(default='',max_length=100)
 voice_id:str=Field(default='',max_length=100)
class Update(Strict):
 auto_correct:bool=True
 min_speed_percent:float=Field(default=105,ge=50,le=200,allow_inf_nan=False)
 revision:int=Field(ge=1)
 segments:list[Segment]=Field(max_length=2000)
 speakers:list[Speaker]=Field(min_length=1,max_length=24)
 target_language:Literal['ru','he','en']
 dub_gain:float=Field(default=1,ge=0,le=2,allow_inf_nan=False)
 original_gain:float=Field(default=.15,ge=0,le=1,allow_inf_nan=False)
 duck_gain:float=Field(default=.03,ge=0,le=1,allow_inf_nan=False)
class Action(Strict):
 revision:int=Field(ge=1)
 action:Literal['analyze','translate','render','subtitles']
 segment_ids:list[str]=Field(default_factory=list,max_length=2000)

@router.get('/capabilities')
def capabilities():
 from .library_paths import folder as library_folder
 p=library_folder(media.AUDIO_HOME,'dubbing')
 installed=runtime().is_file() and all((p/f).is_file() for f in ('sources.json','embedding.onnx','sherpa-onnx-pyannote-segmentation-3-0/model.onnx')) and all(any((p/pair).rglob('model.bin')) for pair in ('ru-en','en-ru','he-en','en-he'))
 return dict(installed=installed,source_platforms=['upload','youtube','tiktok'],source_url_field='youtube_url',tiktok_short_links=True,min_speed_percent_default=105,source_languages=['auto',*LANGUAGES,'ar'],multilingual_source=True,language_hints=True,target_languages=list(LANGUAGES),max_seconds=1800,max_upload_bytes=512*1024*1024,automatic_speakers=True,background_separation=False,lip_sync=False)
@router.get('')
def listing():
 rows=[]
 for p in (media.STORE/'dubbing').glob('*/project.json'):
  row=read(p.parent.name);rows.append({k:row.get(k) for k in ('id','name','status','stage','progress','revision','updated_at','error_key','output_run','output_duration','video_stretch')})
 return sorted(rows,key=lambda x:x['updated_at'],reverse=True)
@router.get('/{ident}')
def get(ident:str):return read(ident)

class Patch(Strict):
 revision:int=Field(ge=1)
 segments:list[dict]=Field(default_factory=list,max_length=2000)
 speakers:list[Speaker]|None=None
 settings:dict=Field(default_factory=dict)
@router.patch('/{ident}')
def patch(ident:str,body:Patch):
 with lock:
  row=read(ident);data={k:row[k] for k in Update.model_fields};data['revision']=body.revision
  if set(body.settings)-{'target_language','dub_gain','original_gain','duck_gain','min_speed_percent','auto_correct'}:raise HTTPException(400,t('invalid'))
  data.update(body.settings)
  if body.speakers is not None:data['speakers']=body.speakers
  edits={s.get('id'):s for s in body.segments}
  if len(edits)!=len(body.segments) or not set(edits).issubset({s['id'] for s in row['segments']}):raise HTTPException(400,t('invalid'))
  data['segments']=[{**s,**edits.get(s['id'],{})} for s in row['segments']]
  return update(ident,Update.model_validate(data))

def create(body):
 if not capabilities()['installed']:raise HTTPException(409,t('dub_not_installed'))
 from .download_tools import canonical
 if body.youtube_url:
  try:body.youtube_url=canonical(body.youtube_url)
  except ValueError:raise HTTPException(400,t('download_url_invalid')) from None
 if body.clip_id and not (media.item('clips',body.clip_id)/'video.mp4').is_file():raise HTTPException(404,t('missing'))
 if sum(bool(x) for x in (body.clip_id,body.youtube_url,body.download_url))>1:raise HTTPException(400,t('invalid'))
 ident=hashlib.sha256(body.request_id.encode()).hexdigest()[:32] if body.request_id else uuid.uuid4().hex
 fingerprint=hashlib.sha256(body.model_dump_json().encode()).hexdigest()
 if (folder(ident)/'project.json').exists():
  row=read(ident)
  if row.get('request_hash')!=fingerprint:raise HTTPException(409,t('project_conflict'))
  return row
 folder(ident).mkdir(parents=True)
 if body.download_url:
  from urllib.parse import urlsplit
  u=urlsplit(body.download_url)
  if u.scheme!='https' or not u.hostname or u.username or u.password:raise HTTPException(400,t('invalid'))
  write_json(folder(ident)/'download.json',{'url':body.download_url})
 values=body.model_dump();values.pop('download_url')
 row=dict(id=ident,revision=1,**values,request_hash=fingerprint,status='draft',stage='draft',progress=0,segments=[],speakers=[],dub_gain=1,original_gain=.15,duck_gain=.03,created_at=time.time(),updated_at=time.time(),exports=[])
 save(row);return row
@router.post('')
def create_url(body:Create):
 if not body.youtube_url and not body.clip_id and not body.download_url:raise HTTPException(400,t('invalid'))
 with lock:
  row=create(body)
  return enqueue(row['id'],Action(revision=1,action='analyze')) if row['status']=='draft' else row
@router.post('/upload')
async def upload(spec:str=Form(...),file:UploadFile=File(...)):
 body=Create.model_validate_json(spec)
 if body.youtube_url or body.clip_id or body.download_url or body.request_id:raise HTTPException(400,t('invalid'))
 row=create(body);p=folder(row['id'])/'source.upload';total=0
 try:
  with p.open('wb') as out:
   while chunk:=await file.read(1024*1024):
    total+=len(chunk)
    if total>512*1024*1024:raise HTTPException(413,t('invalid'))
    out.write(chunk)
  if not total:raise HTTPException(400,t('invalid'))
 except Exception:
  state(row['id'],status='failed',error_key='server.video.dub_failed');raise
 return enqueue(row['id'],Action(revision=1,action='analyze'))
@router.put('/{ident}')
def update(ident:str,body:Update):
 with lock:
  row=read(ident)
  if row['status'] in BUSY or row['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
  speakers={s.id for s in body.speakers};ids=[s.id for s in body.segments]
  if len(speakers)!=len(body.speakers) or len(set(ids))!=len(ids) or any(s.speaker not in speakers or s.end>row.get('duration',1800)+.01 for s in body.segments):raise HTTPException(400,t('invalid'))
  write_json(folder(ident)/'history'/f"{row['revision']}.json",row)
  previous={s['id']:s for s in row['segments']}
  data=body.model_dump()
  for s in data['segments']:
   old=previous.get(s['id'],{})
   if (s['text']!=old.get('text') or s.get('language','')!=old.get('language','') or body.target_language!=row['target_language']) and s['translation']==old.get('translation'):s['translation']=''
  row.update(data);row.update(revision=body.revision+1,status='review',updated_at=time.time());save(row);return row
@router.post('/{ident}/actions')
def enqueue(ident:str,body:Action):
 with lock:
  row=read(ident)
  if row['status'] in BUSY or row['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
  if body.action=='analyze' and row['segments']:raise HTTPException(409,t('dub_analyzed'))
  if sum(r['status'] in BUSY for r in listing())>=8:raise HTTPException(429,t('dub_busy'))
  if body.action!='analyze' and not row['segments']:raise HTTPException(400,t('invalid'))
  if not set(body.segment_ids).issubset({s['id'] for s in row['segments']}):raise HTTPException(400,t('invalid'))
  if body.action=='render':
   assignments={s['id']:s['voice_id'] for s in row['speakers']}
   if any(s['translation'].strip() and not assignments.get(s['speaker']) for s in row['segments']):raise HTTPException(400,t('dub_voice_required'))
  if body.action in ('render','subtitles') and any(s['text'].strip() and not s['translation'].strip() for s in row['segments']):raise HTTPException(400,t('dub_translation_required'))
  run_id=uuid.uuid4().hex;write_json(folder(ident)/'runs'/(run_id+'.json'),dict(project=row,action=body.model_dump()))
  import psutil
  state(ident,status='queued',stage=body.action,progress=0,error_key='',run_id=run_id,owner_pid=os.getpid(),owner_created=psutil.Process().create_time(),worker_pid=0,worker_created=0)
  (folder(ident)/'cancel').unlink(missing_ok=True)
  pool.submit(execute,ident,run_id);return read(ident)
def execute(ident,run_id):
 try:
  with (folder(ident)/'worker.log').open('ab') as log:
   proc=subprocess.Popen([str(runtime()),'-X','utf8','-m','ember_video.dubbing_worker',ident,run_id],cwd=ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   proc.wait()
  if proc.returncode and read(ident)['status'] in BUSY:state(ident,status='failed',error_key='server.video.dub_failed')
 except Exception:state(ident,status='failed',error_key='server.video.dub_failed')
@router.post('/{ident}/cancel')
def cancel(ident:str):
 read(ident);(folder(ident)/'cancel').touch();return {'ok':True}
@router.get('/{ident}/files/{kind}')
def file(ident:str,kind:Literal['source','output','audio','subtitles'],run_id:str=''):
 row=read(ident)
 if kind=='source':p=folder(ident)/'source.mp4'
 else:
  run_id=run_id or row.get('output_run','')
  if not any(e['run_id']==run_id for e in row['exports']):raise HTTPException(404,t('missing'))
  p=folder(ident)/'exports'/run_id/{'output':'output.mp4','audio':'dub.wav','subtitles':'subtitles.srt'}[kind]
 if not p.is_file():raise HTTPException(404,t('missing'))
 return FileResponse(p,filename=p.name)
def recover():
 import psutil
 def alive(pid,created):
  try:return bool(pid and created and abs(psutil.Process(pid).create_time()-created)<.01)
  except psutil.Error:return False
 for row in listing():
  data=read(row['id'])
  if data['status'] in BUSY and not alive(data.get('owner_pid'),data.get('owner_created')) and not alive(data.get('worker_pid'),data.get('worker_created')):
   state(data['id'],status='failed',error_key='server.video.dub_interrupted')
