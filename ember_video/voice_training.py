"""Local training sessions: immutable sources, reviewed transcripts and explicit activation."""
import json,re,secrets,shutil,subprocess,threading,time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal
from fastapi import APIRouter,HTTPException,UploadFile,File,Query
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field,ConfigDict
from .config import ROOT,t
from .voice_job_io import read_json,write_json
from .library_paths import training_dir,voices_dir

router=APIRouter(prefix='/voice-training');pool=ThreadPoolExecutor(max_workers=1);lock=threading.RLock()
BUSY={'preparing','training','queued'}
def home():
    import voice_engine
    return voice_engine.HOME
def folder(ident):
    if not re.fullmatch('[a-f0-9]{24}',ident):raise HTTPException(404,t('missing'))
    return training_dir(home())/ident
def read(ident):
    p=folder(ident)/'session.json'
    if not p.is_file():raise HTTPException(404,t('missing'))
    return read_json(p)
def put(row):write_json(folder(row['id'])/'session.json',row)
def release_child_lease(pid):
    lease=ROOT/'.tools/hunyuan3d/generation.lock'
    if lease.exists() and lease.read_text()==str(pid):lease.unlink(missing_ok=True)
def recover():
    for p in training_dir(home()).glob('*/session.json'):
        row=read_json(p)
        if row['status'] in BUSY:
            if row.get('worker_pid'):
                import psutil
                try:
                    process=psutil.Process(row['worker_pid']);command=process.cmdline()
                    if 'ember_video.voice_training_worker' in command and row['id'] in command:
                        process.terminate();process.wait(timeout=30)
                        release_child_lease(row['worker_pid'])
                except psutil.NoSuchProcess:release_child_lease(row['worker_pid'])
            row.update(status='interrupted',error_key='training_interrupted');put(row)

class Create(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    name:str=Field(min_length=1,max_length=100)
    language:Literal['he','ru']
    engine:Literal['auto','chatterbox','espeech_ru','cosyvoice3']='auto'
    accent:str=Field(default='',max_length=200)
    voice_id:str=Field(default='',pattern=r'^(voice_[a-f0-9]{24})?$')

@router.get('/sessions')
def sessions():
    return sorted([read_json(p) for p in training_dir(home()).glob('*/session.json')],key=lambda x:x['created_at'],reverse=True)

@router.post('/sessions')
def create(body:Create):
    engine=body.engine if body.engine!='auto' else ('espeech_ru' if body.language=='ru' else 'chatterbox')
    if engine in ('cosyvoice3','espeech_ru') and body.language!='ru':raise HTTPException(400,t('invalid'))
    sources=[]
    if body.voice_id:
        import voice_engine as e
        values={v['id']:v for v in e.profiles(True)};v=values.get(body.voice_id)
        if not v:raise HTTPException(404,t('missing'))
        seen=set()
        while v.get('reference_revision') or v.get('source_voice_id'):
            if v['id'] in seen:raise HTTPException(400,t('invalid'))
            seen.add(v['id']);v=values.get(v.get('reference_revision') or v['source_voice_id'])
            if not v:raise HTTPException(404,t('missing'))
        if v.get('training_id'):
            prior=read(v['training_id'])
            for s in prior['sources']:
                path=folder(prior['id'])/(s['id']+'.source')
                if path.is_file():sources.append((s['id'],path,s['name']))
        else:
            for i in range(v.get('source_count',0)):
                path=voices_dir(home())/'sources'/v['id']/str(i)
                if path.is_file():sources.append((str(i),path,(v.get('source_names') or [])[i] if i<len(v.get('source_names',[])) else str(i)))
        if not sources:raise HTTPException(400,t('training_originals_required'))
    ident=secrets.token_hex(12);p=folder(ident);p.mkdir(parents=True)
    row=dict(body.model_dump(exclude={'engine'}),id=ident,status='draft',revision=1,created_at=time.time(),sources=[],engine=engine,experimental=True)
    for _,path,name in sources:
        sid=secrets.token_hex(8);shutil.copyfile(path,p/(sid+'.source'));row['sources'].append(dict(id=sid,name=name))
    put(row);return row

@router.get('/sessions/{ident}')
def get(ident,offset:int=Query(default=0,ge=0),limit:int=Query(default=0,ge=0,le=100)):
    row=read(ident);p=folder(ident)
    if (p/'progress.json').exists():row['progress']=read_json(p/'progress.json')
    if (p/'dataset.json').exists():
        clips=read_json(p/'dataset.json');row['clip_count']=len(clips)
        row['clips']=clips[offset:offset+limit] if limit else clips
    row['guide']=t('training_guide');return row

@router.post('/sessions/{ident}/sources')
async def upload(ident:str,file:list[UploadFile]=File(...)):
    with lock:
        row=read(ident)
        if row['status']!='draft' or not 1<=len(file)<=20 or len(row['sources'])+len(file)>20:raise HTTPException(409,t('training_state'))
        # Streams are bounded, and an interrupted upload never becomes an active source.
        added=[]
        try:
            for f in file:
                sid=secrets.token_hex(8);path=folder(ident)/(sid+'.source');added.append(path);size=0
                with path.open('wb') as out:
                    while chunk:=await f.read(1024*1024):
                        size+=len(chunk)
                        if size>256*1024*1024:raise HTTPException(413,t('training_limit'))
                        out.write(chunk)
                if not size:raise HTTPException(400,t('invalid'))
            row['sources'] += [dict(id=p.stem,name=(f.filename or p.name)[:200]) for p,f in zip(added,file)]
            row['revision']+=1;put(row)
        except Exception:
            for p in added:p.unlink(missing_ok=True)
            raise
    return row

class EditClip(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    id:str=Field(pattern=r'^[a-f0-9]{16}$')
    text:str=Field(max_length=1000)
    included:bool=True
    style:Literal['neutral','happy','sad','angry','tired','bored','sarcastic','curious','surprised','whisper','calm','storytelling','punchline']|None=None
class Review(BaseModel):
    revision:int
    partial:bool=False
    clips:list[EditClip]=Field(min_length=1,max_length=4000)
@router.post('/sessions/{ident}/review')
def review(ident:str,body:Review):
    with lock:
        row=read(ident)
        if row['status']!='review' or row['revision']!=body.revision:raise HTTPException(409,t('training_state'))
        clips=read_json(folder(ident)/'dataset.json');edits={c.id:c for c in body.clips}
        ids={c['id'] for c in clips}
        if len(edits)!=len(body.clips) or not set(edits)<=ids or (not body.partial and set(edits)!=ids):raise HTTPException(400,t('invalid'))
        for c in clips:
            if c['id'] not in edits:continue
            edit=edits[c['id']]
            if edit.included and not edit.text:raise HTTPException(400,t('empty'))
            c.update(text=edit.text,included=edit.included,reviewed=True)
            if edit.style is not None:c['style']=edit.style
        write_json(folder(ident)/'dataset.json',clips)
        row.update(reviewed=all(c.get('reviewed') for c in clips),revision=row['revision']+1);put(row);return row

@router.get('/sessions/{ident}/clips/{clip_id}')
def clip_audio(ident:str,clip_id:str):
    read(ident)
    if not re.fullmatch('[a-f0-9]{16}',clip_id):raise HTTPException(404,t('missing'))
    path=folder(ident)/'clips'/(clip_id+'.wav')
    if not path.is_file():raise HTTPException(404,t('missing'))
    return FileResponse(path,media_type='audio/wav')

class Train(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int
    steps:int=Field(default=500,ge=1,le=5000)
    max_minutes:int=Field(default=60,ge=1,le=480)

def queue(ident,action,body=None):
    with lock:
        row=read(ident)
        expected='draft' if action=='prepare' else 'review'
        if row['status']!=expected:raise HTTPException(409,t('training_state'))
        if action=='prepare' and not row['sources']:raise HTTPException(400,t('empty'))
        if action=='train':
            if row['revision']!=body.revision or not (folder(ident)/'dataset.json').is_file():raise HTTPException(409,t('training_review_required'))
            chosen=[c for c in read_json(folder(ident)/'dataset.json') if c['included']]
            if len(chosen)<5 or sum(c['duration'] for c in chosen)<20 or max(c['duration'] for c in chosen)<3:raise HTTPException(400,t('training_data_short'))
            row['settings']=body.model_dump()
            if not row.get('reviewed'):action='auto_review'
        if any(x['status'] in BUSY for x in sessions()):raise HTTPException(409,t('media_busy'))
        (folder(ident)/'cancel').unlink(missing_ok=True)
        row.update(status='preparing' if action=='prepare' else 'training',revision=row['revision']+1,error_key=None);put(row)
        pool.submit(run,ident,action);return row
@router.post('/sessions/{ident}/prepare')
def prepare(ident:str):return queue(ident,'prepare')
@router.post('/sessions/{ident}/train')
def train(ident:str,body:Train):return queue(ident,'train',body)
@router.post('/sessions/{ident}/cancel')
def cancel(ident:str):
    with lock:
        row=read(ident)
        if row['status'] in BUSY:(folder(ident)/'cancel').touch()
    return row
@router.post('/sessions/{ident}/retry')
def retry(ident:str):
    with lock:
        row=read(ident)
        if row['status'] not in ('failed','cancelled','interrupted'):raise HTTPException(409,t('training_state'))
        row.update(status='review' if (folder(ident)/'dataset.json').exists() else 'draft',revision=row['revision']+1,error_key=None);put(row)
        return row

def run(ident,action):
    p=folder(ident);row=read(ident)
    process=None
    runtime={'espeech_ru':'espeech-venv','cosyvoice3':'cosyvoice-venv'}.get(row['engine'],'venv') if action=='train' else 'venv'
    try:
        (p/'failure.json').unlink(missing_ok=True)
        with (p/'worker.log').open('w',encoding='utf-8') as log:
            process=subprocess.Popen([str(home()/runtime/'Scripts/python.exe'),'-m','ember_video.voice_training_worker',ident,action],cwd=ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            with lock:
                row=read(ident);row['worker_pid']=process.pid;put(row)
            deadline=time.monotonic()+(row.get('settings',{}).get('max_minutes',120)*60 if action=='train' else 7200)
            while process.poll() is None:
                if (p/'cancel').exists() or time.monotonic()>deadline:
                    process.terminate();process.wait(timeout=30)
                    raise RuntimeError('training_cancelled' if (p/'cancel').exists() else 'training_timeout')
                time.sleep(.5)
            if process.returncode:
                failure=read_json(p/'failure.json') if (p/'failure.json').exists() else {}
                raise RuntimeError(failure.get('error_key','training_failed'))
        with lock:
            row=read(ident)
            if action=='auto_review':
                row.update(status='review',reviewed=True,revision=row['revision']+1)
                put(row)
                queue(ident,'train',Train(**dict(row['settings'],revision=row['revision'])))
            else:
                row.update(status='review' if action=='prepare' else 'trained',revision=row['revision']+1)
                put(row)
    except Exception as exc:
        with lock:
            key=str(exc) if str(exc) in ('training_cancelled','training_timeout','training_memory','training_no_gpu','training_failed','training_data_short','training_limit') else 'training_failed'
            row=read(ident);row.update(status='cancelled' if key=='training_cancelled' else 'failed',error_key=key,revision=row['revision']+1);put(row)
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill();process.wait(timeout=30)
            # A forcibly stopped worker cannot run its own finally. Remove only
            # this child's lease after confirmed exit, never another GPU user's.
            release_child_lease(process.pid)

@router.post('/sessions/{ident}/register')
def register(ident:str):
    with lock:
        row=read(ident)
        if row.get('trained_voice_id'):return row
        if row['status']!='trained':raise HTTPException(409,t('training_state'))
        from voice_engine import enroll
        p=folder(ident)
        if not (p/'adapter.pt').is_file():raise HTTPException(409,t('training_state'))
        v=enroll(p/'reference.wav',row['name'],'general',hidden=True)
        v.update(language=row['language'],training_id=ident,training_engine=row['engine'],accent=row['accent'],training_review='needs_listening')
        from .voice_processing import Processing,save
        save(home(),v['id'],Processing(model=row['engine'],quality='quality').model_dump())
        v.pop('hidden',None);write_json(voices_dir(home())/(v['id']+'.json'),v)
        row['trained_voice_id']=v['id'];put(row);return row

def voice_adapter(voice_id,engine,language):
    """Resolve trusted, locally-created training receipts only. Never accept a client path."""
    import voice_engine
    v=next((v for v in voice_engine.profiles() if v['id']==voice_id),{})
    ident=v.get('training_id')
    if not ident:return None
    row=read(ident)
    if row['engine']!=engine or row['language']!=language:raise ValueError('training_model_mismatch')
    path=folder(ident)/'adapter.pt'
    if row['status']!='trained' or not path.is_file():raise ValueError('training_state')
    return path
