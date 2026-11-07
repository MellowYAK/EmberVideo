"""Actual decoded frames for visual selection; no keyword-based approval."""
import hashlib
import json
import time
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Literal
from urllib.parse import urlsplit
from . import media
from .stock_video import clip_info
from .config import t

router=APIRouter(prefix='/stock-review')

def sheet(ident,start=0.0,end=None):
    from PIL import Image,ImageOps,ImageDraw
    import av
    info=clip_info(ident);end=info['duration'] if end is None else end
    if not 0<=start<end<=info['duration']:raise HTTPException(400,t('stock_clip_start_invalid'))
    times=[start+(end-start)*i/10 for i in range(10)]
    # Last sample near the end, rather than beyond the last decoded frame.
    times[-1]=max(start,end-min(.05,(end-start)/20))
    key=hashlib.sha256(json.dumps([start,end]).encode()).hexdigest()[:20]
    folder=media.item('clips',ident);target=folder/('review-'+key+'.jpg')
    reader=av.open(str(folder/'video.mp4'));stream=reader.streams.video[0]
    try:
        canvas=Image.new('RGB',(1600,690),'#181818');draw=ImageDraw.Draw(canvas)
        for i,sec in enumerate(times):
            reader.seek(max(0,int(sec/stream.time_base)),stream=stream)
            chosen=None
            for decoded in reader.decode(stream):
                chosen=decoded
                if float(decoded.time or 0)>=sec:break
            if chosen is None:raise HTTPException(400,t('stock_review_failed'))
            frame=ImageOps.contain(chosen.to_image(),(312,310))
            x=(i%5)*320;y=(i//5)*345
            canvas.paste(frame,(x+(320-frame.width)//2,y+(315-frame.height)//2))
            draw.text((x+8,y+321),f'{i+1:02d}  {sec:.3f}s',fill='white')
        canvas.save(target,quality=88)
    finally:reader.close()
    return target,dict(clip_id=ident,start=start,end=end,timestamps=times,review_key=key,guide=t('stock_review_guide'))

@router.get('/{ident}/sheet')
def get_sheet(ident:str,start:float=0,end:float|None=None):
    path,_=sheet(ident,start,end)
    return FileResponse(path,media_type='image/jpeg')

class Feedback(BaseModel):
    expected: str=Field(min_length=1,max_length=2000)
    observed: str=Field(min_length=1,max_length=3000)
    decision: str=Field(pattern='^(accepted|rejected|uncertain)$')
    start: float=Field(default=0,ge=0,allow_inf_nan=False)
    end: float|None=Field(default=None,gt=0,allow_inf_nan=False)
    context_status: Literal['unverified','corroborated','illustrative','contradicted']='unverified'
    context_note: str=Field(default='',max_length=3000)
    evidence_urls: list[str]=Field(default_factory=list,max_length=10)

@router.post('/{ident}/feedback')
def feedback(ident:str,body:Feedback):
    if body.context_status=='corroborated' and (not body.evidence_urls or not body.context_note.strip()):raise HTTPException(400,t('footage_evidence_required'))
    for url in body.evidence_urls:
        p=urlsplit(url)
        if len(url)>2000 or p.scheme!='https' or not p.hostname or p.username or p.password:raise HTTPException(400,t('invalid'))
    _,info=sheet(ident,body.start,body.end)
    data=dict(body.model_dump(),clip_id=ident,review_key=info['review_key'],created_at=time.time())
    media.write(media.item('clips',ident)/('feedback-'+str(time.time_ns())+'.json'),data)
    return data

@router.get('/{ident}/feedback')
def reviews(ident:str):
    clip_info(ident)
    paths=sorted(media.item('clips',ident).glob('feedback-*.json'),reverse=True)[:20]
    return [json.loads(p.read_text(encoding='utf-8')) for p in paths]

class Placement(BaseModel):
    project_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    revision:int=Field(ge=0)
    scene_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    start:float=Field(ge=0,le=1800,allow_inf_nan=False)
    end:float=Field(gt=0,le=1800,allow_inf_nan=False)
    speed:float=Field(default=1,ge=.5,le=2,allow_inf_nan=False)
    volume:float=Field(default=0,ge=0,le=2,allow_inf_nan=False)
    preset:Literal['keep','youtube','youtube_shorts']='keep'

@router.post('/{ident}/place')
def place(ident:str,body:Placement):
    from . import projects
    info=clip_info(ident)
    if not 0<=body.start<body.end<=info['duration']:raise HTTPException(400,t('stock_clip_start_invalid'))
    matching=[r for r in reviews(ident) if r['start']==body.start and (r['end'] if r['end'] is not None else info['duration'])==body.end]
    if not matching or matching[0]['decision']!='accepted' or matching[0].get('context_status')=='contradicted':raise HTTPException(409,t('footage_review_required'))
    review=matching[0]
    with projects.lock:
        project=projects.read(body.project_id)
        if project['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        scene=next((s for s in project['scenes'] if s['id']==body.scene_id),None)
        if scene is None:raise HTTPException(404,t('missing'))
        duration=scene['duration']
        if scene.get('duration_mode')=='audio':
            import soundfile
            duration=soundfile.info(str(media.audio_path(scene.get('audio_job_id','')))).duration
        if (body.end-body.start)/body.speed<duration-.05:raise HTTPException(400,t('footage_too_short'))
        scene.update(clip_id=ident,image_id='',clip_start=body.start,clip_end=body.end,clip_speed=body.speed,clip_volume=body.volume,clip_loop=False,clip_review=review)
        if body.preset!='keep':project['output']['preset']=body.preset
        result=projects.save(body.project_id,projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields}))
        projects.attach_asset(body.project_id,projects.AssetReference(kind='clip',asset_id=ident))
    return dict(project=result,review=review,source_url=info.get('source_url',''))
