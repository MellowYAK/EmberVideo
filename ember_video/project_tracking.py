"""Optional project plans and channel labels, independent of render revisions."""
import time
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import HTTPException
from . import projects,media
from .config import t
from .voice_job_io import read_json

class Label(BaseModel):
    model_config=ConfigDict(extra='forbid')
    platform:Literal['youtube','tiktok','instagram','facebook','brand','other']='brand'
    name:str=Field(min_length=1,max_length=100)
    channel_id:str=Field(default='',max_length=120)

class Task(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(pattern=r'^[a-zA-Z0-9_-]{1,80}$')
    name:str=Field(min_length=1,max_length=200)
    kind:Literal['audio','image','clip','download','render','manual']
    source:Literal['','audio','video','image_video','text_image','download','image','clip']=''
    ref_id:str=Field(default='',pattern=r'^(|[a-f0-9]{24}|[a-f0-9]{32})$')
    done:bool=False
    @model_validator(mode='after')
    def valid(self):
        allowed={'audio':{'audio'},'image':{'image','text_image'},'clip':{'clip','image_video'},'download':{'download'},'render':{'video'},'manual':set()}
        if bool(self.source)!=bool(self.ref_id) or self.source and self.source not in allowed[self.kind] or self.done and self.kind!='manual':raise ValueError(t('invalid'))
        return self

class Update(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)
    labels:list[Label]|None=Field(default=None,max_length=30)
    tasks:list[Task]|None=Field(default=None,max_length=2000)

def read(pid):
    projects.read(pid);path=projects.folder(pid)/'tracking.json'
    return read_json(path) if path.exists() else dict(revision=0,labels=[],tasks=[])

@projects.router.get('/{pid}/tracking')
def get(pid:str):return read(pid)

@projects.router.post('/{pid}/tracking')
def update(pid:str,body:Update):
    with projects.lock:
        old=read(pid)
        if old['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        if body.tasks is not None:
            refs=[(x.source,x.ref_id) for x in body.tasks if x.ref_id]
            if len({x.id for x in body.tasks})!=len(body.tasks) or len(set(refs))!=len(refs) or body.tasks and not any(x.kind=='render' for x in body.tasks):raise HTTPException(400,t('tracking_plan_invalid'))
            old['tasks']=[x.model_dump() for x in body.tasks]
        if body.labels is not None:old['labels']=[x.model_dump() for x in body.labels]
        old.update(revision=old['revision']+1,updated_at=time.time())
        projects.write_json(projects.folder(pid)/'tracking-versions'/f"{old['revision']}.json",old)
        projects.write_json(projects.folder(pid)/'tracking.json',old)
        return old

def task_state(task,jobs,project):
    if task['kind']=='manual':return dict(status='ready' if task.get('done') else 'pending',progress=1 if task.get('done') else 0)
    source=task.get('source');ident=task.get('ref_id')
    if not ident:return dict(status='pending',progress=0)
    if source in ('image','clip'):
        folder=media.item('assets' if source=='image' else 'clips',ident)
        ready=(folder/('image.png' if source=='image' else 'video.mp4')).is_file()
        return dict(status='ready' if ready else 'missing',progress=1 if ready else 0)
    row=jobs.get(source+':'+ident)
    if not row:return dict(status='missing',progress=0)
    if task['kind']=='render' and (row.get('kind') not in ('render','import_video') or row.get('project_id')!=project['id'] or row.get('project_revision')!=project['revision']):return dict(status='outdated',progress=0)
    if row['status']=='ready' and not row.get('result'):return dict(status='missing',progress=0)
    return dict(status=row['status'],progress=row.get('progress') or 0,stage=row.get('stage',''))

def summaries(rows):
    from .channel_history import index,labels
    ledger=index()
    lookup={r['key']:r for r in rows};result=[]
    for project in projects.listing():
        pid=project['id'];tracking=read(pid);keys=set()
        path=projects.folder(pid)/'assets.json'
        assets=read_json(path) if path.exists() else []
        for a in assets:
            if a['kind'] in ('audio','download'):keys.add(a['kind']+':'+a['asset_id'])
        if project.get('audio_job_id'):keys.add('audio:'+project['audio_job_id'])
        for scene in project['scenes']:
            if scene.get('audio_job_id'):keys.add('audio:'+scene['audio_job_id'])
        tasks=[{**task,**task_state(task,lookup,project)} for task in tracking['tasks']]
        keys.update(x['source']+':'+x['ref_id'] for x in tasks if x.get('source') and x.get('ref_id'))
        related=[r for r in rows if r.get('project_id')==pid or r['key'] in keys]
        complete=sum(x['status']=='ready' for x in tasks);active=[r for r in related if r['status'] in ('queued','running','preparing','training','cancelling')]
        progress=sum(x['progress'] for x in tasks)/len(tasks) if tasks else None
        state='ready' if tasks and complete==len(tasks) else 'running' if active else 'failed' if any(x['status'] in ('failed','cancelled','missing') for x in tasks) else 'pending'
        videos=[r for r in related if r.get('result',{} ) and r['source']=='video' and r['kind'] in ('render','import_video') and r['status']=='ready']
        groups=[]
        for kind in ('audio','image','clip','download','manual','render'):
            group=[x for x in tasks if x['kind']==kind]
            if group:groups.append(dict(kind=kind,done=sum(x['status']=='ready' for x in group),total=len(group)))
        publications=ledger.get(pid,[])
        result.append(dict(id=pid,title=project['title'],project_revision=project['revision'],tracking=tracking,labels=labels(tracking['labels'],publications),publications=publications,progress=progress,status=state,completed=complete,total=len(tasks),groups=groups,tasks=tasks,active=active,job_keys=[r['key'] for r in related],videos=videos,updated_at=max([tracking.get('updated_at',0),projects.path(pid).stat().st_mtime]+[r['updated_at'] for r in related])))
    return sorted(result,key=lambda r:(r['status']=='running',r['updated_at']),reverse=True)
