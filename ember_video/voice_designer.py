"""Bounded, local voice identity experiments; sources remain immutable."""
import json, re, secrets, shutil, subprocess, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator
from .library_paths import voices_dir
from .voice_job_io import read_json, write_json
from .config import ROOT, t

router=APIRouter(prefix='/voice-designer')
pool=ThreadPoolExecutor(max_workers=1)
lock=threading.Lock()

def engine():
    import voice_engine
    return voice_engine

def recover():
    # Jobs belong to this server process; never leave an interrupted job queued forever.
    for path in (engine().HOME/'designs').glob('*/status.json'):
        row=read_json(path)
        if row.get('status') in ('queued','running'):
            result=path.parent/'result.json'
            write_json(path,dict(id=path.parent.name,status='ready',**read_json(result)) if result.exists() else dict(id=path.parent.name,status='failed',error_key='voice_design_failed'))

class Source(BaseModel):
    voice_id:str=Field(pattern=r'^(voice_[a-f0-9]{24}|library_[a-zA-Z0-9_]+)$')
    weight:float=Field(gt=0,le=100,allow_inf_nan=False)

class Design(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    language:Literal['ru','en']='ru'
    gender:Literal['male','female','unknown']='male'
    sources:list[Source]=Field(min_length=1,max_length=4)
    bass:float=Field(default=0,ge=-12,le=12,allow_inf_nan=False)
    mid:float=Field(default=0,ge=-12,le=12,allow_inf_nan=False)
    treble:float=Field(default=0,ge=-12,le=12,allow_inf_nan=False)

    @model_validator(mode='after')
    def unique(self):
        if not self.name.strip() or len({x.voice_id for x in self.sources})!=len(self.sources):raise ValueError('invalid')
        return self

class Favorite(BaseModel):
    favorite:bool

@router.post('/favorites/{vid}')
def favorite(vid:str,body:Favorite):
    e=engine()
    with lock:
        if vid not in {x['id'] for x in e.profiles()}:raise HTTPException(404,t('missing'))
        p=e.HOME/'favorites.json';values=read_json(p) if p.exists() else {}
        values[vid]=body.favorite;write_json(p,values)
    return dict(voice_id=vid,favorite=body.favorite)

def folder(jid):
    if not re.fullmatch('[a-f0-9]{24}',jid):raise HTTPException(404,t('missing'))
    return engine().HOME/'designs'/jid

@router.get('/jobs/{jid}')
def status(jid:str):
    p=folder(jid)/'status.json'
    if not p.exists():raise HTTPException(404,t('missing'))
    row=read_json(p)
    if row.get('error_key'):row['error']=t(row['error_key'])
    return row

@router.get('/jobs/{jid}/audio')
def audio(jid:str):
    if status(jid)['status']!='ready':raise HTTPException(409,t('missing'))
    return FileResponse(folder(jid)/'mixed.wav',media_type='audio/wav',filename='voice-sample.wav')

@router.post('/jobs')
def create(body:Design):
    e=engine();available={v['id'] for v in e.profiles()}
    if any(s.voice_id not in available for s in body.sources):raise HTTPException(404,t('missing'))
    with lock:
        root=e.HOME/'designs';root.mkdir(exist_ok=True)
        if sum(read_json(p).get('status') in ('queued','running') for p in root.glob('*/status.json'))>=4:raise HTTPException(429,t('download_queue_full'))
        jid=secrets.token_hex(12);p=folder(jid);p.mkdir()
        # Snapshot inputs before queueing: subsequent edits cannot change a recipe.
        try:
            for i,s in enumerate(body.sources):shutil.copyfile(e.reference(s.voice_id),p/f'source-{i}.wav')
            write_json(p/'recipe.json',body.model_dump())
            row=dict(id=jid,status='queued',created_at=time.time());write_json(p/'status.json',row)
        except Exception:
            # Preserve the evidence of an incomplete input snapshot.
            write_json(p/'status.json',dict(id=jid,status='failed',error_key='voice_design_failed'));raise
        pool.submit(run,jid)
    return row

def run(jid):
    p=folder(jid)
    try:
        write_json(p/'status.json',dict(id=jid,status='running'))
        with (p/'worker.log').open('w',encoding='utf-8') as log:
            subprocess.run([str(engine().HOME/'venv/Scripts/python.exe'),'-m','ember_video.voice_design_worker',str(p)],cwd=ROOT,stdout=log,stderr=log,timeout=900,check=True)
        result=read_json(p/'result.json')
        write_json(p/'status.json',dict(id=jid,status='ready',**result))
    except Exception:write_json(p/'status.json',dict(id=jid,status='failed',error_key='voice_design_failed'))

class DownloadVoice(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    language:Literal['he','ru','en']='ru'
    gender:Literal['male','female','unknown']='unknown'

class ChatVoice(DownloadVoice):
    download_url:str=Field(min_length=1,max_length=8000)

@router.post('/chat-file')
def from_chat(body:ChatVoice):
    import tempfile
    from .media_download import download
    e=engine();root=e.HOME/'tmp';root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        path=Path(tmp)/'source'
        download(body.download_url,destination=path,limit=20*1024*1024)
        v=e.enroll(path,body.name,'general','extended')
    v.update(language=body.language,gender=body.gender,source_names=[body.name])
    write_json(voices_dir(e.HOME)/(v['id']+'.json'),v)
    return v

@router.post('/downloads/{ident}')
def from_download(ident:str,body:DownloadVoice):
    from . import download_tools as d
    row=d.read(ident)
    if row['status']!='ready' or row['mode']!='audio':raise HTTPException(409,t('download_not_ready'))
    e=engine();v=e.enroll(d.folder(ident)/'audio.mp3',body.name,'general','extended')
    v.update(language=body.language,gender=body.gender,source_names=[body.name],download_id=ident,source_url=row.get('source_url',''))
    write_json(voices_dir(e.HOME)/(v['id']+'.json'),v)
    return v
