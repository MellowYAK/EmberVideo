"""Server-side YouTube/TikTok source assets and bounded batch imports."""
import json
import re
import subprocess
import sys
import time
import uuid
import threading
import psutil
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit, parse_qs
from typing import Literal
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from . import media, projects
from .config import ROOT, t

router = APIRouter(prefix='/tools/youtube')
pool = ThreadPoolExecutor(max_workers=1)
LIMIT = 512 * 1024 * 1024
queue_lock=threading.Lock()

def canonical(value):
    p = urlsplit(value.strip())
    if p.scheme != 'https' or p.username or p.password or p.port not in (None,443):
        raise ValueError(t('download_url_invalid'))
    if p.hostname in ('tiktok.com','www.tiktok.com','m.tiktok.com'):
        if re.fullmatch(r'/@[A-Za-z0-9_.-]+/video/[0-9]+/?',p.path):
            return 'https://www.tiktok.com'+p.path.rstrip('/')
        if re.fullmatch(r'/t/[A-Za-z0-9]+/?',p.path):
            return 'https://www.tiktok.com'+p.path.rstrip('/')+'/'
    if p.hostname in ('vm.tiktok.com','vt.tiktok.com') and re.fullmatch(r'/[A-Za-z0-9]+/?',p.path):
        return 'https://'+p.hostname+p.path.rstrip('/')+'/'
    if p.hostname == 'youtu.be': ident=p.path.strip('/')
    elif p.hostname in ('youtube.com','www.youtube.com','m.youtube.com'):
        ident=parse_qs(p.query).get('v',[''])[0] if p.path=='/watch' else p.path.split('/')[-1] if p.path.startswith(('/shorts/','/embed/','/live/')) else ''
    else: ident=''
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',ident):raise ValueError(t('download_url_invalid'))
    return 'https://www.youtube.com/watch?v='+ident

def folder(ident):return media.item('downloads',ident)
def read(ident):
    path=folder(ident)/'meta.json'
    if not path.exists():raise HTTPException(404,t('missing'))
    return json.loads(path.read_text(encoding='utf-8'))

@router.get('/assets')
def assets():
    return sorted([json.loads(p.read_text(encoding='utf-8')) for p in (media.STORE/'downloads').glob('*/meta.json')],key=lambda x:x['created_at'],reverse=True)

@router.get('/assets/{ident}/file')
def file(ident:str):
    row=read(ident)
    if row['status']!='ready':raise HTTPException(409,t('download_not_ready'))
    target=media.item('clips',ident)/'video.mp4' if row['mode']=='video' else folder(ident)/'audio.mp3'
    return FileResponse(target,filename=ident+target.suffix,media_type='video/mp4' if row['mode']=='video' else 'audio/mpeg')

class Batch(BaseModel):
    urls:list[str]=Field(min_length=1,max_length=20)
    mode:Literal['video','audio']='video'
    project_id:str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
    combine:bool=False

@router.post('/import')
def start(body:Batch):
    if body.combine and body.mode!='audio':raise HTTPException(400,t('download_combine_audio_only'))
    try:urls=list(dict.fromkeys(canonical(x) for x in body.urls))
    except ValueError:raise HTTPException(400,t('download_url_invalid')) from None
    if body.project_id:projects.read(body.project_id)
    rows=[]
    with queue_lock:
        if sum(x['status'] in ('queued','running') for x in assets())+len(urls)+int(body.combine)>40:raise HTTPException(429,t('download_queue_full'))
        for url in urls:
            ident=uuid.uuid4().hex
            row=dict(id=ident,source_url=url,mode=body.mode,project_id=body.project_id,status='queued',created_at=time.time(),progress=0,owner_pid=__import__('os').getpid())
            folder(ident).mkdir(parents=True);media.write(folder(ident)/'meta.json',row)
            rows.append(row);pool.submit(run,ident)
        merged=None
        if body.combine:
            ident=uuid.uuid4().hex
            merged=dict(id=ident,source_url='',mode='audio',kind='combined_audio',source_ids=[r['id'] for r in rows],name_key='server.video.download_combined_name',project_id=body.project_id,status='queued',created_at=time.time(),progress=0,owner_pid=__import__('os').getpid())
            folder(ident).mkdir(parents=True);media.write(folder(ident)/'meta.json',merged);pool.submit(run,ident)
    return dict(items=rows,combined=merged)

def run(ident):
    if read(ident)['status']=='cancelled':return
    try:
        proc=subprocess.Popen([sys.executable,'-m','ember_video.download_tools',ident],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        deadline=time.monotonic()+1800
        while proc.poll() is None:
            if (folder(ident)/'cancel').exists() or time.monotonic()>deadline:
                try:
                    process=psutil.Process(proc.pid)
                    for child in process.children(recursive=True):child.kill()
                    process.kill()
                except psutil.NoSuchProcess:pass
                proc.wait(timeout=10)
                raise subprocess.SubprocessError()
            time.sleep(.25)
        if proc.returncode:raise subprocess.SubprocessError()
    except (subprocess.SubprocessError,OSError):
        row=read(ident)
        if row['status'] not in ('ready','cancelled'):row.update(status='cancelled' if (folder(ident)/'cancel').exists() else 'failed',error_key='server.video.download_failed');media.write(folder(ident)/'meta.json',row)

@router.post('/assets/{ident}/cancel')
def cancel(ident:str):
    row=read(ident)
    if row['status'] in ('queued','running'):
        (folder(ident)/'cancel').touch()
        if row['status']=='queued':row.update(status='cancelled');media.write(folder(ident)/'meta.json',row)
    return read(ident)

@router.get('/assets/{ident}')
def status(ident:str):return read(ident)

def recover():
    for row in assets():
        if row['status'] in ('queued','running') and not psutil.pid_exists(row.get('owner_pid',0)):
            row.update(status='failed',error_key='server.video.download_failed')
            media.write(folder(row['id'])/'meta.json',row)

@router.post('/assets/{ident}/attach/{pid}')
def attach(ident:str,pid:str):
    row=read(ident)
    if row['status']!='ready':raise HTTPException(409,t('download_not_ready'))
    return projects.attach_asset(pid,projects.AssetReference(kind='clip' if row['mode']=='video' else 'download',asset_id=ident))

class LibraryAudio(BaseModel):
    kind:Literal['music','sound']='music'
    name:str=Field(min_length=1,max_length=200)
    tags:list[str]=Field(default_factory=list,max_length=40)
    folder:str=Field(default='imports',min_length=1,max_length=150)
    description:str=Field(default='',max_length=2000)


@router.post('/assets/{ident}/library')
def save_to_library(ident:str,body:LibraryAudio):
    from . import music
    row=read(ident)
    if row['status']!='ready' or row['mode']!='audio':
        raise HTTPException(409,t('download_music_ready'))
    if any(not tag.strip() or len(tag)>100 for tag in body.tags):raise HTTPException(400,t('invalid'))
    target=media.item('music' if body.kind=='music' else 'sounds',ident)
    with media.lock:
        if (target/'meta.json').exists():
            from . import sounds
            existing=music.read_track(ident,True) if body.kind=='music' else sounds.read(ident)
            return dict(existing,library_kind=body.kind)
        target.mkdir(parents=True,exist_ok=True)
        try:
            duration=music.normalize(folder(ident)/'audio.mp3',target/'audio.wav')
            track=music.Track(name=body.name,tags=body.tags,description=body.description,source=row.get('source_url',''),license_note=row.get('license') or '')
            data=dict(track.model_dump(),id=ident,duration=duration,revision=1,archived=False,
                      source_asset_id=ident,source_ids=row.get('source_ids',[]),source_metadata=row,
                      original_name='audio.mp3')
            if body.kind=='sound':data.update(folder=body.folder,category='imports',library_kind='sound')
            media.write(target/'meta.json',data)
        except Exception as error:
            # Only our incomplete conversion is disposable; source remains intact.
            (target/'audio.wav').unlink(missing_ok=True)
            raise HTTPException(400,t('music_invalid')) from error
    return dict(data,library_kind=body.kind)


class Quiet:
    def debug(self,*args):pass
    info=warning=error=debug

def options():
    return dict(quiet=True,no_warnings=True,logger=Quiet(),noplaylist=True,socket_timeout=25,retries=2,fragment_retries=2,cachedir=False,js_runtimes={'node':{}},remote_components=[])

@router.get('/search')
def search(query:str,count:int=5):
    if not query.strip() or len(query)>200 or not 1<=count<=20:raise HTTPException(400,t('invalid'))
    from yt_dlp import YoutubeDL
    try:
        with YoutubeDL({**options(),'extract_flat':True,'skip_download':True}) as y:
            result=y.extract_info('ytsearch'+str(count)+':'+query,download=False)
        return dict(results=[dict(id=x['id'],title=x.get('title'),duration=x.get('duration'),channel=x.get('channel'),source_url=canonical('https://youtu.be/'+x['id'])) for x in result.get('entries',[]) if x and re.fullmatch(r'[A-Za-z0-9_-]{11}',x.get('id',''))])
    except Exception:raise HTTPException(502,t('download_search_failed')) from None

def worker(ident):
    from yt_dlp import YoutubeDL
    import imageio_ffmpeg
    import av
    row=read(ident);work=folder(ident)
    if row.get('kind')=='combined_audio':
        return merge_audio(ident)
    def check():
        if (work/'cancel').exists():raise InterruptedError()
    def hook(data):
        check()
        if data.get('downloaded_bytes',0)>LIMIT or sum(p.stat().st_size for p in work.glob('source.*') if p.is_file())>LIMIT:raise ValueError('limit')
        row['progress']=min(95,round(95*data.get('downloaded_bytes',0)/max(1,data.get('total_bytes') or data.get('total_bytes_estimate') or LIMIT)))
        media.write(work/'meta.json',row)
    def match(info,*,incomplete=False):
        if info.get('is_live') or (info.get('duration') or 0)>1800:return t('download_limit')
        return None
    row.update(status='running');media.write(work/'meta.json',row)
    try:
        check()
        opts={**options(),'format':'bestvideo[ext=mp4][vcodec^=avc1][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4][height<=1080]' if row['mode']=='video' else 'bestaudio/best','ffmpeg_location':imageio_ffmpeg.get_ffmpeg_exe(),'merge_output_format':'mp4','outtmpl':str(work/'source.%(ext)s'),'max_filesize':LIMIT,'match_filter':match,'progress_hooks':[hook]}
        with YoutubeDL(opts) as y:
            info=y.extract_info(canonical(row['source_url']),download=True)
            source=__import__('pathlib').Path(y.prepare_filename(info))
            from .source_captions import collect
            captions=collect(info,y,work,check)
            row['source_captions_status']=captions['status']
        check()
        if not source.is_file() or source.stat().st_size>LIMIT:raise ValueError('limit')
        row.update(name=info.get('title','')[:200],channel=info.get('channel',''),license=info.get('license',''),tags=info.get('tags',[])[:50],upload_date=info.get('upload_date'),description=(info.get('description') or '')[:5000])
        if row['mode']=='audio':
            output=work/'audio.mp3'
            cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(source),'-vn','-c:a','libmp3lame','-b:a','192k',str(output)]
            subprocess.run(cmd,check=True,timeout=300,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with av.open(str(output)) as probe:row['duration']=float(probe.duration or 0)/1e6
        else:
            output=media.item('clips',ident)/'video.mp4';output.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(source),'-c','copy','-movflags','+faststart',str(output)],check=True,timeout=300,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with av.open(str(output)) as probe:
                s=probe.streams.video[0];duration=float(probe.duration or 0)/1e6
                if not 0<duration<=1800 or s.width*s.height>8_300_000:raise ValueError('limit')
                next(probe.decode(s)).to_image().save(output.parent/'poster.jpg')
                meta=dict(id=ident,name=row['name'],provider='tiktok' if urlsplit(row['source_url']).hostname.endswith('tiktok.com') else 'youtube',provider_id=info['id'],source_url=row['source_url'],duration=duration,width=s.width,height=s.height,orientation='portrait' if s.height>s.width else 'landscape' if s.width>s.height else 'square',license=row['license'])
                media.write(output.parent/'meta.json',meta);row.update(duration=duration,clip_id=ident)
        check()
        row.update(status='ready',progress=100);media.write(work/'meta.json',row)
        if row['project_id']:attach(ident,row['project_id'])
        source.unlink(missing_ok=True)
    except Exception as error:
        row.update(status='cancelled' if (work/'cancel').exists() else 'failed',error_key='server.video.download_failed',error_type=type(error).__name__)
        media.write(work/'meta.json',row)

def merge_audio(ident):
    """Concatenate completed sources in user order; never silently omit a failure."""
    import imageio_ffmpeg
    import av
    row=read(ident);work=folder(ident)
    try:
        if (work/'cancel').exists():raise InterruptedError()
        row.update(status='running');media.write(work/'meta.json',row)
        sources=[read(source_id) for source_id in row['source_ids']]
        if any(s['status']!='ready' or s['mode']!='audio' for s in sources):
            row['error_key']='server.video.download_merge_sources_failed';raise ValueError('sources')
        if sum(s['duration'] for s in sources)>7200:
            row['error_key']='server.video.download_merge_limit';raise ValueError('duration')
        args=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error']
        segments=[]
        for source in sources:
            path=folder(source['id'])/'audio.mp3'
            args+=['-i',str(path)]
            segments.append(dict(asset_id=source['id'],source_url=source['source_url'],name=source.get('name','')))
        filters=';'.join(f'[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]' for i in range(len(sources)))
        filters+=';'+''.join(f'[a{i}]' for i in range(len(sources)))+f'concat=n={len(sources)}:v=0:a=1[out]'
        output=work/'audio.mp3'
        args+=['-filter_complex',filters,'-map','[out]','-c:a','libmp3lame','-b:a','192k',str(output)]
        subprocess.run(args,check=True,timeout=600,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if (work/'cancel').exists():raise InterruptedError()
        if output.stat().st_size>LIMIT:raise ValueError('size')
        with av.open(str(output)) as probe:duration=float(probe.duration or 0)/1e6
        row.update(status='ready',progress=100,duration=duration,segments=segments)
        media.write(work/'meta.json',row)
        if row['project_id']:attach(ident,row['project_id'])
    except Exception as error:
        row.update(status='cancelled' if (work/'cancel').exists() else 'failed',error_type=type(error).__name__)
        row.setdefault('error_key','server.video.download_failed');media.write(work/'meta.json',row)

if __name__=='__main__':worker(sys.argv[1])
