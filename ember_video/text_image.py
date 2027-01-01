"""Local text-to-image queue contract and workbench routes."""
import json,uuid,time,threading
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from .config import ROOT,t
from . import media,projects
from .voice_job_io import read_json,write_json

RUNTIME=(ROOT/'.tools/voice').resolve().parent/'t2i'
router=APIRouter(prefix='/text-image')
lock=threading.RLock()
SIZES={'fast':{'square':(768,768),'portrait':(576,1024),'landscape':(1024,576)},'quality':{'square':(1024,1024),'portrait':(768,1344),'landscape':(1344,768)}}

class Generate(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    request_id:str=Field(min_length=1,max_length=120,pattern=r'^[\w.-]+$')
    name:str=Field(min_length=1,max_length=200)
    prompt:str=Field(min_length=3,max_length=3000)
    # Empty or missing values come from the profile of the model.
    orientation:Literal['','square','portrait','landscape']='portrait'
    quality:Literal['','fast','quality']='fast'
    seed:int|None=Field(default=42,ge=0,le=2147483647)
    project_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    model:str=Field(default='',max_length=80)
    profile:str=Field(default='',max_length=100)
    settings:dict=Field(default_factory=dict,max_length=20)

def folder(ident):return media.item('text-image',ident)
def installed():
    from . import visual_engines
    try:return bool(visual_engines.resolve('image'))
    except visual_engines.EngineError:return False

def engine_request(path,data=None):
    import httpx
    from .i18n import language
    try:
        with httpx.Client(timeout=10) as client:
            headers={'X-Ember-Request':'1','X-Ember-Language':language.get()}
            r=client.get('http://127.0.0.1:8894'+path,headers=headers) if data is None else client.post('http://127.0.0.1:8894'+path,json=data,headers=headers)
        if not r.is_success:raise HTTPException(r.status_code,r.json().get('detail',t('t2i_failed')))
        return r.json()
    except httpx.HTTPError:raise HTTPException(503,t('t2i_offline'))

@router.get('/capabilities')
def capabilities():
    try:running=bool(engine_request('/health')['ok'])
    except HTTPException:running=False
    from . import visual_engines
    chosen=visual_engines.defaults()['image'];models=visual_engines.listing('image')
    row=next((m for m in models if m['id']==chosen),None)
    return dict(installed=bool(chosen),running=running,model=row['name'] if row else '',default=chosen,models=models,sizes=row['sizes'] if row else SIZES,guide=t('t2i_guide'))

@router.get('/jobs')
def listing():
    return [status(p.parent.name) for p in sorted((media.STORE/'text-image').glob('*/status.json'),key=lambda p:p.stat().st_mtime,reverse=True)][:100]

@router.get('/jobs/{ident}')
def status(ident:str):
    p=folder(ident)/'status.json'
    if not p.exists():raise HTTPException(404,t('missing'))
    row=read_json(p)
    for key in ('worker_pid','worker_created','worker_command','owner_pid'):row.pop(key,None)
    if row.get('error_key'):row['error']=t(row['error_key'])
    if row.get('image_id'):row['image_url']='/media/assets/'+row['image_id']+'/image'
    return row

@router.post('/jobs')
def create(body:Generate):return engine_request('/jobs',body.model_dump())

@router.get('/jobs/{ident}/spec')
def specification(ident:str):
    status(ident)
    return read_json(folder(ident)/'spec.json')

@router.post('/service/{action}')
def service(action:Literal['start','stop']):
    from scripts.local_services import control
    if action=='start' and not installed():raise HTTPException(409,t('t2i_not_installed'))
    try:return control('text_image_service',action)['text_image_service']
    except ValueError:raise HTTPException(409,t('busy'))

@router.post('/jobs/{ident}/cancel')
def cancel(ident:str):
    with lock:
        row=status(ident)
        if row['status'] in ('queued','running'):(folder(ident)/'cancel').touch()
        return row

@router.get('/jobs/{ident}/image')
def result(ident:str):
    row=status(ident)
    if row['status']!='ready':raise HTTPException(409,t('media_not_ready'))
    return FileResponse(media.item('assets',row['image_id'])/'image.png',media_type='image/png')

@router.get('')
def page():return FileResponse(ROOT/'ember_video/text-image.html')
@router.get('/app.js')
def javascript():return FileResponse(ROOT/'ember_video/text-image.js')
@router.get('/studio.css')
def css():return FileResponse(ROOT/'ember_video/visual-studio.css')
