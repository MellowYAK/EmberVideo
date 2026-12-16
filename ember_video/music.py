"""Local music library, explicit metadata search and non-destructive trim recipes."""
import json
import uuid
from typing import Literal
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,model_validator
from .config import t
from .media import STORE,item,write,lock

router=APIRouter(prefix='/music')

class Track(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=200)
    description:str=Field(default='',max_length=3000)
    tags:list[str]=Field(default_factory=list,max_length=50)
    genre:str=Field(default='',max_length=100)
    category:str=Field(default='',max_length=100)
    favorite:bool=False
    culture:str=Field(default='',max_length=100)
    mood:str=Field(default='',max_length=100)
    occasion:str=Field(default='',max_length=100)
    pace:Literal['unknown','slow','medium','fast']='unknown'
    bpm:float|None=Field(default=None,ge=20,le=300,allow_inf_nan=False)
    source:str=Field(default='',max_length=2000)
    license_note:str=Field(default='',max_length=2000)
    trim_start:float=Field(default=0,ge=0,le=1800,allow_inf_nan=False)
    trim_end:float|None=Field(default=None,gt=0,le=1800,allow_inf_nan=False)
    revision:int=Field(default=0,ge=0)
    @model_validator(mode='after')
    def valid(self):
        if any(not x.strip() or len(x)>100 for x in self.tags):raise ValueError(t('invalid'))
        if self.trim_end is not None and self.trim_end<=self.trim_start:raise ValueError(t('invalid'))
        return self

def read_track(ident,archived=False):
    path=item('music',ident)/'meta.json'
    if not path.exists():raise HTTPException(404,t('missing'))
    data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('archived') and not archived:raise HTTPException(404,t('missing'))
    return data

def search(query='',genre='',culture='',mood='',occasion='',pace='',tags=None,archived=False,category='',favorites_only=False):
    result=[]
    for path in (STORE/'music').glob('*/meta.json'):
        data=json.loads(path.read_text(encoding='utf-8'))
        data.setdefault('favorite',False);data.setdefault('category','')
        if bool(data.get('archived'))!=archived:continue
        if favorites_only and not data['favorite']:continue
        if category and data['category'].casefold()!=category.casefold():continue
        if any(value and data.get(key,'').casefold()!=value.casefold() for key,value in [('genre',genre),('culture',culture),('mood',mood),('occasion',occasion),('pace',pace)]):continue
        if not {x.casefold() for x in tags or []}<={x.casefold() for x in data['tags']}:continue
        haystack=' '.join([data['name'],data['description'],data['genre'],data['category'],data['culture'],data['mood'],data['occasion'],*data['tags']]).casefold()
        if not all(word in haystack for word in query.casefold().split()):continue
        result.append(data)
    return sorted(result,key=lambda row:(not row['favorite'],row['name'].casefold()))

@router.get('')
def library(query:str='',genre:str='',culture:str='',mood:str='',occasion:str='',pace:str='',tags:str='',archived:bool=False,category:str='',favorites_only:bool=False):
    return search(query,genre,culture,mood,occasion,pace,[x.strip() for x in tags.split(',') if x.strip()],archived,category,favorites_only)

@router.get('/facets')
def facets():
    rows=search()
    return {key:sorted({v for row in rows for v in (row[key] if key=='tags' else [row[key]]) if v}) for key in ('genre','category','culture','mood','occasion','pace','tags')}

def normalize(source,target,fmt=None):
    import av
    import soundfile as sf
    total=0
    with av.open(str(source),format=fmt,options={'enable_drefs':'0','protocol_whitelist':'file'}) as container,sf.SoundFile(str(target),'w',samplerate=24000,channels=2,subtype='PCM_16') as output:
        resampler=av.AudioResampler(format='fltp',layout='stereo',rate=24000)
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                array=resampled.to_ndarray().T
                total+=len(array)
                if total>1800*24000:raise ValueError(t('music_limit'))
                output.write(array)
        for resampled in resampler.resample(None):
            array=resampled.to_ndarray().T;total+=len(array)
            if total>1800*24000:raise ValueError(t('music_limit'))
            output.write(array)
    if not total:raise ValueError(t('invalid'))
    return total/24000

@router.post('')
async def upload(file:UploadFile=File(...),metadata:str=Form(...)):
    body=Track.model_validate_json(metadata)
    ident=uuid.uuid4().hex;folder=item('music',ident);folder.mkdir(parents=True)
    original=folder/'original';size=0
    try:
        with original.open('wb') as output:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>100*1024*1024:raise ValueError(t('music_limit'))
                output.write(chunk)
        # Decoding is CPU work; keep the event loop available for cancellation/status.
        import asyncio
        duration=await asyncio.to_thread(normalize,original,folder/'audio.wav')
        if body.trim_start>=duration or (body.trim_end is not None and body.trim_end>duration):raise ValueError(t('invalid'))
        data=dict(body.model_dump(),id=ident,duration=duration,original_name=(file.filename or '')[:200],archived=False)
        data['revision']=1;write(folder/'meta.json',data)
        return data
    except Exception as error:
        # Only this just-created, failed upload is disposable.
        import shutil
        shutil.rmtree(folder)
        raise HTTPException(400,t('music_invalid')) from error

@router.post('/{ident}')
def update(ident:str,body:Track):
    with lock:
        old=read_track(ident,True)
        if old['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        if body.trim_start>=old['duration'] or (body.trim_end is not None and body.trim_end>old['duration']):raise HTTPException(400,t('invalid'))
        data={**old,**body.model_dump(),'revision':old['revision']+1}
        for key,default in [('category',''),('favorite',False)]:
            if key not in body.model_fields_set:data[key]=old.get(key,default)
        write(item('music',ident)/'meta.json',data);return data

class Favorite(BaseModel):
    favorite:bool
    revision:int=Field(ge=1)

@router.post('/{ident}/favorite')
def favorite(ident:str,body:Favorite):
    with lock:
        data=read_track(ident,True)
        if data['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        data.update(favorite=body.favorite,revision=data['revision']+1)
        write(item('music',ident)/'meta.json',data);return data

class Archive(BaseModel):
    archived:bool=True
    revision:int

@router.post('/{ident}/archive')
def archive(ident:str,body:Archive):
    with lock:
        data=read_track(ident,True)
        if data['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        data.update(archived=body.archived,revision=data['revision']+1)
        write(item('music',ident)/'meta.json',data);return data

@router.get('/{ident}/audio')
def audio(ident:str):
    read_track(ident,True)
    return FileResponse(item('music',ident)/'audio.wav',media_type='audio/wav')
