"""Pexels search and project clip assets; credentials never enter tool responses."""
import json
import os
import time
import uuid
import threading
import urllib.request
import urllib.error
from urllib.parse import urlencode, urlsplit
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Literal
from .config import HOME, t
from . import media, projects

router=APIRouter(prefix='/stock')
API='https://api.pexels.com/v1/videos/'
LICENSE='https://www.pexels.com/license/'
cache={}
lock=threading.Lock()

def api_key():
    path=HOME/'pexels.key'
    value=os.environ.get('PEXELS_API_KEY','').strip() or (path.read_text(encoding='utf-8').strip() if path.exists() else '')
    if not value:raise HTTPException(503,t('stock_key_missing'))
    return value

def request(path,params=None):
    url=API+path+('?' + urlencode(params) if params else '')
    with lock:
        hit=cache.get(url)
        if hit and time.monotonic()-hit[0]<900:return hit[1]
    req=urllib.request.Request(url,headers={'Authorization':api_key(),'User-Agent':'EmberVideo/0.3','Accept':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=20) as response:
            data=json.loads(response.read(4*1024*1024))
    except urllib.error.HTTPError as e:
        raise HTTPException(503,t('stock_rate_limit' if e.code==429 else 'stock_api_failed')) from None
    except (OSError,ValueError):raise HTTPException(503,t('stock_api_failed')) from None
    with lock:
        if len(cache)>=100:cache.pop(next(iter(cache)))
        cache[url]=(time.monotonic(),data)
    return data

def public_url(value):
    p=urlsplit(value or '')
    return value if p.scheme=='https' and p.hostname and (p.hostname=='pexels.com' or p.hostname.endswith('.pexels.com')) and not p.username and not p.password else ''

def orientation_of(width,height):
    return 'portrait' if height>width else 'landscape' if width>height else 'square'

def normalize(row):
    files=[f for f in row.get('video_files',[]) if f.get('file_type')=='video/mp4' and public_url(f.get('link')) and 0<(f.get('width') or 0)<=3840 and 0<(f.get('height') or 0)<=3840]
    if not files:return None
    # Prefer full-HD or lower, avoiding oversized 4K downloads.
    modest=[f for f in files if max(f['width'],f['height'])<=1920]
    file=max(modest or files,key=lambda f:f['width']*f['height']) if modest else min(files,key=lambda f:f['width']*f['height'])
    return dict(provider='pexels',provider_id=int(row['id']),source_url=public_url(row.get('url')),author=row.get('user',{}).get('name',''),author_url=public_url(row.get('user',{}).get('url')),duration=row.get('duration'),width=file['width'],height=file['height'],orientation=orientation_of(file['width'],file['height']),preview_url=public_url(row.get('image')),download_url=public_url(file['link']),license_url=LICENSE)

@router.get('/search')
def search(query:str,orientation:Literal['all','portrait','landscape','square']='all',page:int=1):
    if not 1<=len(query.strip())<=200 or not 1<=page<=100:raise HTTPException(400,t('invalid'))
    params=dict(query=query.strip(),per_page=12,page=page)
    if orientation!='all':params['orientation']=orientation
    data=request('search',params)
    return dict(provider='pexels',provider_url='https://www.pexels.com',license_url=LICENSE,page=page,total_results=data.get('total_results',0),results=[x for row in data.get('videos',[]) if (x:=normalize(row)) and (orientation=='all' or x['orientation']==orientation)])

class ImportClip(BaseModel):
    provider_id:int=Field(gt=0)
    project_id:str=''

def clip_info(ident):
    path=media.item('clips',ident)/'meta.json'
    if not path.exists():raise HTTPException(404,t('missing'))
    return json.loads(path.read_text(encoding='utf-8'))

@router.get('/clips')
def listing():
    return [json.loads(p.read_text(encoding='utf-8')) for p in (media.STORE/'clips').glob('*/meta.json')]

@router.post('/import')
def import_clip(body:ImportClip):
    if body.project_id:projects.read(body.project_id)
    # Reuse existing media without another download.
    for old in listing():
        if old.get('provider_id')==body.provider_id:
            if body.project_id:projects.attach_asset(body.project_id,projects.AssetReference(kind='clip',asset_id=old['id']))
            return old
    row=normalize(request('videos/'+str(body.provider_id)))
    if not row:raise HTTPException(400,t('stock_invalid_clip'))
    import av
    from .media_download import download
    folder=media.item('clips',uuid.uuid4().hex);folder.mkdir(parents=True)
    target=folder/'video.mp4'
    try:
        download(row['download_url'],destination=target,limit=100*1024*1024)
        with av.open(str(target),options={'enable_drefs':'0','protocol_whitelist':'file'}) as source:
            stream=source.streams.video[0]
            duration=float(stream.duration*stream.time_base) if stream.duration else float(source.duration or 0)/1e6
            if not 0<duration<=600 or stream.width*stream.height>8_300_000:raise ValueError('clip')
            next(source.decode(stream)).to_image().save(folder/'poster.jpg')
            row.update(id=folder.name,name='Pexels '+str(body.provider_id),duration=duration,width=stream.width,height=stream.height,orientation=orientation_of(stream.width,stream.height))
        row.pop('download_url',None)
        media.write(folder/'meta.json',row)
    except Exception:
        # Only these verified incomplete files were created by this call.
        for name in ('video.mp4','poster.jpg','meta.json'):(folder/name).unlink(missing_ok=True)
        folder.rmdir()
        raise HTTPException(400,t('stock_import_failed')) from None
    if body.project_id:projects.attach_asset(body.project_id,projects.AssetReference(kind='clip',asset_id=row['id']))
    return row

@router.get('/clips/{ident}/{kind}')
def file(ident:str,kind:Literal['video','poster']):
    clip_info(ident)
    return FileResponse(media.item('clips',ident)/('video.mp4' if kind=='video' else 'poster.jpg'),media_type='video/mp4' if kind=='video' else 'image/jpeg')
