"""Bounded local image assets and asynchronous storyboard exports."""
import io
import json
import re
import subprocess
import threading
import uuid
import psutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .config import ROOT, HOME, t
from . import projects
from .media_options import CaptionOverride,OutputSettings,formats

router = APIRouter(prefix='/media')
STORE = HOME / 'media'
import os
AUDIO_HOME = Path(os.environ.get('EMBER_VOICE_HOME', ROOT / '.tools/voice'))
pool = ThreadPoolExecutor(max_workers=1)
lock = threading.RLock()

def recover():
    # A reboot must not leave a permanent queue slot or a false running indicator.
    for path in (STORE/'jobs').glob('*/status.json'):
        with lock:
            data=json.loads(path.read_text(encoding='utf-8'))
            if data.get('status') not in ('queued','running') or not data.get('owner_pid'): continue
            try:
                alive=abs(psutil.Process(data['owner_pid']).create_time()-data['owner_created'])<1
            except psutil.NoSuchProcess: alive=False
            if not alive and data.get('worker_pid'):
                try: alive=abs(psutil.Process(data['worker_pid']).create_time()-data['worker_created'])<1
                except psutil.NoSuchProcess: pass
            if not alive:
                data.update(status='failed',error_key='server.video.media_interrupted')
                write(path,data)

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    from .voice_job_io import write_json
    write_json(path,data)


def item(kind, ident):
    if not re.fullmatch('[a-f0-9]{32}', ident):
        raise HTTPException(404, t('missing'))
    return STORE / kind / ident

def asset(data, name):
    from PIL import Image, ImageOps
    if len(data) > 20*1024*1024: raise HTTPException(400,t('invalid'))
    try: source=Image.open(io.BytesIO(data))
    except Exception as error: raise HTTPException(400,t('invalid')) from error
    with source as image:
        if image.format not in ('PNG','JPEG','WEBP') or image.width*image.height > 20_000_000:
            raise HTTPException(400,t('invalid'))
        image = ImageOps.exif_transpose(image).convert('RGBA')
        ident = uuid.uuid4().hex
        folder = item('assets', ident)
        folder.mkdir(parents=True)
        image.save(folder/'image.png')
        info = dict(id=ident, name=str(name)[:200], width=image.width, height=image.height)
        write(folder/'meta.json',info)
        return info

@router.get('/assets')
def assets():
    return [json.loads(p.read_text(encoding='utf-8')) for p in (STORE/'assets').glob('*/meta.json')]

@router.post('/assets')
async def upload(file: UploadFile = File(...)):
    from starlette.concurrency import run_in_threadpool
    if Path(file.filename or '').suffix.lower() in {'.jpg','.jpeg','.png','.webp'}:
        entry=await run_in_threadpool(local_media,file)
        meta=item('assets',entry['id'])/'meta.json'
        return dict(json.loads(meta.read_text(encoding='utf-8-sig')),duplicate=entry['duplicate'])
    data = await file.read(20*1024*1024+1)
    return asset(data, file.filename or '')

class ImportImage(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str = Field(max_length=8000)
    name: str = Field(default='', max_length=200)

class ImageBytes(BaseModel):
    model_config = ConfigDict(extra='forbid')
    data_base64: str = Field(max_length=28_000_000)
    name: str = Field(default='', max_length=200)
    project_id: str

@router.post('/assets/bytes')
def upload_bytes(body: ImageBytes):
    import base64
    projects.read(body.project_id)
    try: data=base64.b64decode(body.data_base64,validate=True)
    except ValueError as error:raise HTTPException(400,t('invalid')) from error
    result=asset(data,body.name)
    projects.attach_asset(body.project_id,projects.AssetReference(kind='image',asset_id=result['id']))
    return dict(result,project_id=body.project_id)

@router.post('/assets/import')
def import_image(body: ImportImage):
    from .media_download import download
    try: data=download(body.url)
    except Exception as error: raise HTTPException(400,t('media_import_failed')) from error
    return asset(data, body.name)

@router.get('/assets/{ident}/image')
def image(ident: str):
    path = item('assets',ident)/'image.png'
    if not path.exists(): raise HTTPException(404,t('missing'))
    return FileResponse(path, media_type='image/png')

def audio_path(jid):
    if not re.fullmatch('[a-f0-9]{24}',jid): raise HTTPException(404,t('missing'))
    folder=AUDIO_HOME/'jobs'/jid
    status=folder/'status.json'
    if not status.is_file() or json.loads(status.read_text(encoding='utf-8')).get('status')!='ready':
        raise HTTPException(400,t('media_audio_not_ready'))
    path=folder/'output.wav'
    if not path.is_file(): raise HTTPException(400,t('media_audio_not_ready'))
    return path

class AlignRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project_id: str
    revision: int

class Word(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str = Field(min_length=1,max_length=200)
    start: float = Field(ge=0,allow_inf_nan=False)
    end: float = Field(gt=0,allow_inf_nan=False)
    probability: float = Field(default=1,ge=0,le=1,allow_inf_nan=False)
    caption: CaptionOverride=Field(default_factory=CaptionOverride)
    recognized_text: str|None=Field(default=None,max_length=200)
    spelling_source: Literal['script','script_pronunciation']|None=None
    @model_validator(mode='after')
    def duration(self):
        if self.end<=self.start: raise ValueError(t('invalid'))
        return self

class WordEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int
    words: list[Word] = Field(max_length=15000)

class RenderRequest(OutputSettings):
    project_id:str=Field(default="",pattern=r"^([a-f0-9]{32})?$")
    model_config = ConfigDict(extra='forbid')
    alignment_id: str
    words_revision: int

@router.get('/formats')
def list_formats():return formats()

def run_job(folder):
    process=None
    try:
        if (folder/'cancel').exists():
            write(folder/'status.json',dict(id=folder.name,status='cancelled')); return
        with (folder/'worker.log').open('wb') as log:
            process=subprocess.Popen([str(AUDIO_HOME/'venv/Scripts/python.exe'),'-m','ember_video.media_worker',str(folder)],cwd=ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            while True:
                try: process.wait(timeout=.5); break
                except subprocess.TimeoutExpired:
                    if (folder/'cancel').exists(): process.terminate(); process.wait(timeout=15); break
        if (folder/'cancel').exists():
            (folder/'output.mp4').unlink(missing_ok=True)
            write(folder/'status.json',dict(id=folder.name,status='cancelled'))
        elif process.returncode:
            write(folder/'status.json',dict(id=folder.name,status='failed',error_key='server.video.media_failed'))
    except Exception:
        if process and process.poll() is None: process.kill(); process.wait()
        write(folder/'status.json',dict(id=folder.name,status='failed',error_key='server.video.media_failed'))
    finally:
        spec=json.loads((folder/'spec.json').read_text(encoding='utf-8')) if (folder/'spec.json').exists() else {}
        if spec.get('kind')=='import_video':
            (folder/'import.part').unlink(missing_ok=True)
            spec.pop('download_url',None)
            write(folder/'spec.json',spec)

def queue(spec):
    with lock:
        recover()
        active=sum(json.loads(p.read_text(encoding='utf-8')).get('status') in ('queued','running') for p in (STORE/'jobs').glob('*/status.json'))
        if active>=4: raise HTTPException(429,t('media_busy'))
        folder=item('jobs',uuid.uuid4().hex)
        write(folder/'spec.json',spec)
        state=dict(id=folder.name,status='queued',kind=spec['kind'],owner_pid=os.getpid(),owner_created=psutil.Process().create_time())
        if spec.get('project'):state.update(project_id=spec['project']['id'],project_revision=spec['project']['revision'])
        write(folder/'status.json',state)
        state.update(projects.video_record(folder.name,spec))
        pool.submit(run_job,folder)
        return state

@router.post('/align')
def align(body: AlignRequest):
    with projects.lock:
        path=projects.path(body.project_id)
        if not path.exists(): raise HTTPException(404,t('project_missing'))
        project=json.loads(path.read_text(encoding='utf-8'))
    if project['revision']!=body.revision: raise HTTPException(409,t('project_conflict'))
    validate_materials(project)
    return queue(dict(kind='align',project=project))

class TranscribeRequest(BaseModel):
    source_kind:Literal['download','audio','music','clip']='download'
    asset_id:str=Field(pattern=r'^[a-f0-9]{24}([a-f0-9]{8})?$')
    language:Literal['he','ru','en']='he'

@router.post('/transcribe')
def transcribe(body:TranscribeRequest):
    from .transcription import source_path
    source_path(body.source_kind,body.asset_id)
    return queue(dict(kind='transcribe',**body.model_dump()))

def validate_materials(project):
    if not project['scenes']: raise HTTPException(400,t('project_invalid'))
    if project.get('audio_job_id') and any(s.get('audio_job_id') for s in project['scenes']):
        raise HTTPException(400,t('media_audio_conflict'))
    if project.get('audio_job_id'): audio_path(project['audio_job_id'])
    for scene in project['scenes']:
        for layer in scene.get('layers',[]):
            if layer.get('kind')=='image' and not (item('assets',layer['image_id'])/'image.png').is_file():raise HTTPException(400,t('media_image_required'))
            if layer.get('sound_mode','none')!='none':
                from .sounds import source
                from .animation import AUTO_ENTRY_SOUND
                source(AUTO_ENTRY_SOUND if layer['sound_mode']=='auto' else layer.get('sound_id',''))
        if scene.get('clip_id'):
            from .stock_video import clip_info
            info=clip_info(scene['clip_id'])
            if not scene.get('clip_start',0)<(scene.get('clip_end') or info['duration'])<=info['duration']:raise HTTPException(400,t('stock_clip_start_invalid'))
        elif scene.get('image_id'):
            if not (item('assets',scene['image_id'])/'image.png').is_file():raise HTTPException(400,t('media_image_required'))
        elif not scene.get('shots'):raise HTTPException(400,t('media_image_required'))
        for shot in scene.get('shots',[]):
            if shot.get('clip_id'):
                from .stock_video import clip_info
                info=clip_info(shot['clip_id'])
                if not shot.get('clip_start',0)<(shot.get('clip_end') or info['duration'])<=info['duration']:raise HTTPException(400,t('stock_clip_start_invalid'))
            elif not (item('assets',shot['image_id'])/'image.png').is_file():raise HTTPException(400,t('media_image_required'))
        if scene.get('shots') and not (scene.get('image_id') or scene.get('clip_id')):
            ordered=sorted(scene['shots'],key=lambda row:row['start'])
            end=scene.get('region_offset',0)
            for shot in ordered:
                if shot['end']<=end:continue
                if shot['start']>end+.001:raise HTTPException(400,t('media_image_required'))
                end=shot['end']
            duration=scene['duration']
            if scene.get('duration_mode')=='audio':
                import soundfile
                duration=(scene.get('audio_end') or soundfile.info(str(audio_path(scene.get('audio_job_id','')))).duration)-scene.get('audio_start',0)
            if end<scene.get('region_offset',0)+duration-.001:raise HTTPException(400,t('media_image_required'))
        if scene.get('music_id'):
            from .music import read_track
            read_track(scene['music_id'])
        if scene.get('audio_job_id'): audio_path(scene['audio_job_id'])
        elif scene.get('duration_mode')=='audio': raise HTTPException(400,t('media_audio_not_ready'))

@router.post('/review')
def review(body: AlignRequest):
    with projects.lock:
        path=projects.path(body.project_id)
        if not path.exists(): raise HTTPException(404,t('project_missing'))
        project=json.loads(path.read_text(encoding='utf-8'))
        if project['revision']!=body.revision: raise HTTPException(409,t('project_conflict'))
        validate_materials(project)
        receipt=STORE/'approvals'/(body.project_id+'.json')
        approved=receipt.exists() and json.loads(receipt.read_text(encoding='utf-8'))['revision']==body.revision
        return dict(project=project,approved=approved,guide=t('review_guide'))

@router.post('/approve')
def approve(body: AlignRequest):
    # Approval is bound to the exact persisted revision, never supplied in Project.
    with lock:
        result=review(body)
        write(STORE/'approvals'/(body.project_id+'.json'),dict(revision=body.revision))
        return dict(project_id=body.project_id,revision=body.revision,approved=True)

def require_approval(project):
    pid=project.get('id','')
    if not pid: return
    current=json.loads(projects.path(pid).read_text(encoding='utf-8'))
    if current.get('workflow','direct')=='review' or project.get('workflow')=='review':
        receipt=STORE/'approvals'/(pid+'.json')
        if current['revision']!=project['revision'] or not receipt.exists() or json.loads(receipt.read_text(encoding='utf-8'))['revision']!=project['revision']:
            raise HTTPException(409,t('review_required'))

@router.get('/renders')
def renders():
    result=[]
    for path in (STORE/'jobs').glob('*/status.json'):
        data=json.loads(path.read_text(encoding='utf-8'))
        if data.get('status')=='ready' and data.get('kind') in ('render','import_video'):
            spec=json.loads((path.parent/'spec.json').read_text(encoding='utf-8'))
            result.append(dict(projects.video_record(path.parent.name,{**spec,'kind':data['kind']}),id=path.parent.name,video_job_id=path.parent.name,project_id=spec['project'].get('id',''),name=spec['project'].get('title',''),duration=data.get('duration')))
    return sorted(result,key=lambda r:r['created_at'],reverse=True)

class ImportVideo(BaseModel):
    model_config=ConfigDict(extra='forbid')
    download_url:str=Field(min_length=1,max_length=8000)
    name:str=Field(min_length=1,max_length=200)
    project_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    language:Literal['he','ru','en']='ru'

@router.post('/videos/import')
def import_video(body:ImportVideo):
    from urllib.parse import urlsplit
    url=urlsplit(body.download_url)
    if url.scheme!='https' or not url.hostname or url.username or url.password:
        raise HTTPException(400,t('video_import_help'))
    if body.project_id:
        path=projects.path(body.project_id)
        if not path.exists():raise HTTPException(404,t('project_missing'))
        project=json.loads(path.read_text(encoding='utf-8'))
    else:
        project=projects.create(projects.Project(title=body.name,language=body.language))
    result=queue(dict(kind='import_video',project=project,download_url=body.download_url))
    return dict(result,project_id=project['id'])

@router.get('/jobs/{ident}')
def state(ident: str):
    recover()
    path=item('jobs',ident)/'status.json'
    if not path.exists(): raise HTTPException(404,t('missing'))
    data=json.loads(path.read_text(encoding='utf-8'))
    spec_path=path.parent/'spec.json'
    if spec_path.exists():
        spec=json.loads(spec_path.read_text(encoding='utf-8'))
        data.update(projects.video_record(ident,{**spec,'kind':spec.get('kind',data.get('kind'))}))
    if data.get('error_key'): data['error']=t(data['error_key'].removeprefix('server.video.'))
    cache_path=path.parent/'scene-cache.json'
    if data.get('status')=='ready' and cache_path.is_file():data['scene_cache']=json.loads(cache_path.read_text(encoding='utf-8'))
    return data

@router.post('/jobs/{ident}/cancel')
def cancel(ident: str):
    data=state(ident)
    if data['status'] in ('queued','running'):
        (item('jobs',ident)/'cancel').touch()
        return dict(id=ident,status='cancelling')
    return data

@router.get('/jobs/{ident}/words')
def words(ident: str):
    with lock:
        path=item('jobs',ident)/'alignment.json'
        if state(ident)['status']!='ready' or not path.exists(): raise HTTPException(409,t('media_not_ready'))
        return json.loads(path.read_text(encoding='utf-8'))

@router.post('/jobs/{ident}/words')
def edit_words(ident: str, body: WordEdit):
    with lock:
        data=words(ident)
        if body.revision!=data['revision']: raise HTTPException(409,t('project_conflict'))
        previous=0
        for word in body.words:
            if word.start<previous or word.end>data['duration']+.001: raise HTTPException(400,t('invalid'))
            previous=word.end
        data.update(words=[{k:v for k,v in w.model_dump().items() if v is not None} for w in body.words],revision=data['revision']+1,reviewed=True,low_confidence=sum(w.probability<.7 for w in body.words))
        write(item('jobs',ident)/'alignment.json',data)
        spec=json.loads((item('jobs',ident)/'spec.json').read_text(encoding='utf-8'))
        if spec.get('kind')=='transcribe':
            from .media_worker import export_subtitles,cues
            export_subtitles(item('jobs',ident),cues(data['words'],'phrase'))
        return data

class CaptionEffect(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1)
    scope:Literal['all','caption','word','range']
    mode:Literal['word','phrase']='phrase'
    index:int=Field(default=0,ge=0)
    end_index:int|None=Field(default=None,ge=0)
    caption:CaptionOverride=Field(default_factory=CaptionOverride)

@router.get('/jobs/{ident}/caption-groups')
def caption_groups(ident:str,mode:Literal['word','phrase']='phrase'):
    from .media_options import caption_ranges,scene_cuts
    data=words(ident)
    return dict(revision=data['revision'],groups=[dict(index=i,first_word=a,last_word=b,text=' '.join(w['text'] for w in data['words'][a:b+1])) for i,(a,b) in enumerate(caption_ranges(data['words'],mode,scene_cuts(data.get('scenes'))))])

@router.post('/jobs/{ident}/caption-effect')
def caption_effect(ident:str,body:CaptionEffect):
    from .media_options import caption_ranges,scene_cuts
    with lock:
        data=words(ident)
        if data['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        if body.scope=='all':first,last=0,len(data['words'])-1
        elif body.scope=='caption':
            groups=caption_ranges(data['words'],body.mode,scene_cuts(data.get('scenes')))
            if body.index>=len(groups):raise HTTPException(400,t('invalid'))
            first,last=groups[body.index]
        else:first,last=body.index,body.end_index if body.scope=='range' and body.end_index is not None else body.index
        if first>last or last>=len(data['words']):raise HTTPException(400,t('invalid'))
        for word in data['words'][first:last+1]:word['caption']=body.caption.model_dump(exclude_none=True)
        return edit_words(ident,WordEdit(revision=body.revision,words=data['words']))

@router.post('/render')
def render(body: RenderRequest):
    with lock:
        data=words(body.alignment_id)
        if data['revision']!=body.words_revision: raise HTTPException(409,t('project_conflict'))
        spec=json.loads((item('jobs',body.alignment_id)/'spec.json').read_text(encoding='utf-8'))
        if spec.get('kind')!='align':raise HTTPException(409,t('media_realign'))
        pid=body.project_id or spec['project'].get('id')
        if pid:
            if spec['project'].get('id')!=pid:raise HTTPException(409,t('media_realign'))
            current=projects.read(pid)
            def timing(p):return (p.get('audio_job_id',''),[(s['id'],s.get('audio_job_id',''),s.get('duration_mode','fixed'),s.get('duration',5),s.get('audio_start',0),s.get('audio_end')) for s in p['scenes']])
            if timing(current)!=timing(spec['project']):raise HTTPException(409,t('media_realign'))
            spec['project']=current
        overrides={k:v for k,v in body.model_dump(exclude_unset=True).items() if k in OutputSettings.model_fields}
        output_settings=OutputSettings(**{**spec['project'].get('output',{}),**overrides}).model_dump()
        if pid and output_settings!=spec['project'].get('output'):
            project_data={k:v for k,v in spec['project'].items() if k in projects.Project.model_fields}
            spec['project']=projects.save(pid,projects.Project(**{**project_data,'output':output_settings}))
        require_approval(spec['project'])
        validate_materials(spec['project'])
        options={**body.model_dump(),**output_settings}
        if options['preset']=='youtube_shorts' and data['duration']>180:raise HTTPException(400,t('shorts_duration'))
        from .sounds import resolve
        options['resolved_sounds']=resolve(options['sound_effects'],data)
        music=None
        if options['music_id'] and not options.get('music_segments'):
            from .music import read_track
            music=read_track(options['music_id'])
        for segment in options.get('music_segments',[]):
            from .music import read_track
            track=read_track(segment['music_id'])
            if track.get('trim_start',0)+segment['source_start']>=(track.get('trim_end') or track['duration']):raise HTTPException(400,t('invalid'))
            if segment['start']>=data['duration'] or segment['end']>data['duration']+.001:raise HTTPException(400,t('invalid'))
        return queue(dict(kind='render',project=spec['project'],alignment=data,options=options,music=music))

@router.get('/jobs/{ident}/file/{kind}')
def output(ident: str, kind: Literal['video','srt','vtt','audio']):
    folder=item('jobs',ident)
    if state(ident)['status']!='ready': raise HTTPException(409,t('media_not_ready'))
    filename,mime={'video':('output.mp4','video/mp4'),'srt':('subtitles.srt','application/x-subrip'),'vtt':('subtitles.vtt','text/vtt'),'audio':('timeline.wav','audio/wav')}[kind]
    path=folder/filename
    if not path.exists(): raise HTTPException(404,t('missing'))
    return FileResponse(path,media_type=mime,filename=ident+'-'+filename)

_import_guard = threading.Lock()

@router.post('/local')
def local_media(file: UploadFile = File(...)):
    """Register local files through the native studio stores, without client paths."""
    import hashlib, tempfile
    from . import music, stock_video
    name = (file.filename or '').replace(chr(92), '/').split('/')[-1][:200]
    ext = Path(name).suffix.lower()
    if ext in {'.jpg','.jpeg','.png','.webp'}:
        kind, output = 'assets', 'image.png'
    elif ext in {'.wav','.mp3','.m4a','.flac','.ogg','.aac'}:
        kind, output = 'music', 'audio.wav'
    elif ext in {'.mp4','.mov','.webm','.mkv'}:
        kind, output = 'clips', 'video.mp4'
    else:
        raise HTTPException(415,t('local_format'))
    base = STORE/kind
    base.mkdir(parents=True,exist_ok=True)
    limit = (20 if kind=='assets' else 100)*1024**2
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        folder = Path(tmp)/'entry'
        folder.mkdir()
        raw = folder/'original'
        digest = hashlib.sha256()
        with raw.open('wb') as dst:
            while block := file.file.read(1024**2):
                if dst.tell()+len(block)>limit:
                    raise HTTPException(413,t('local_limit'))
                digest.update(block)
                dst.write(block)
        sha = digest.hexdigest()
        if not raw.stat().st_size:raise HTTPException(400,t('local_decode'))
        with _import_guard:
            from .local_library import duplicate
            match=duplicate(base,output,sha)
            if match:return dict(id=match,duplicate=True,kind=kind,has_audio=stock_video.clip_info(match).get('has_audio') if kind=='clips' else None)
            ident=uuid.uuid4().hex
            target=folder/output
            row=dict(id=ident,name=name,local_sha256=sha)
            try:
                if kind=='assets':
                    from PIL import Image, ImageOps
                    with Image.open(raw) as im:
                        if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>20_000_000:
                            raise ValueError()
                        img=ImageOps.exif_transpose(im).convert('RGBA')
                        img.save(target)
                        row.update(width=img.width,height=img.height)
                else:
                    import av
                    # Restrict input demuxers before decoding any untrusted playlist.
                    fmt={'.mp4':'mov','.mov':'mov','.m4a':'mov','.webm':'matroska',
                         '.mkv':'matroska'}.get(ext,ext[1:])
                    with raw.open('rb') as handle, av.open(handle,format=fmt,options={'enable_drefs':'0','protocol_whitelist':'pipe'}) as src:
                        if kind=='clips':
                            stream=src.streams.video[0]
                            duration=float(stream.duration*stream.time_base) if stream.duration else float(src.duration or 0)/1e6
                            w,h=stream.width,stream.height
                            if not 0<duration<=600 or not 0<w*h<=8300000:
                                raise ValueError()
                            passthrough=ext=='.mp4' and stream.codec_context.name=='h264' and all(a.codec_context.name=='aac' for a in src.streams.audio)
                            row.update(has_audio=bool(src.streams.audio),original_name=name)
                            next(src.decode(stream)).to_image().save(folder/'poster.jpg')
                            row.update(provider='local',provider_id=None,duration=duration,width=w,height=h,orientation=stock_video.orientation_of(w,h))
                        else:
                            next(src.decode(audio=0))
                    if kind=='music':
                        row.update(music.Track(name=name).model_dump())
                        row.update(duration=music.normalize(raw,target,fmt),original_name=name,archived=False,revision=1)
                    else:
                        if passthrough:
                            raw.rename(target)
                        else:
                            import imageio_ffmpeg
                            args=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-loglevel','error','-xerror',
                                  '-protocol_whitelist','file','-f',fmt]
                            if fmt=='mov':args+=['-enable_drefs','0']
                            args+=['-i',str(raw),'-map','0:v:0','-map','0:a:0?','-map_metadata','-1',
                                   '-t','600','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p',
                                   '-c:v','libx264','-preset','veryfast','-crf','19','-c:a','aac',
                                   '-movflags','+faststart',str(target)]
                            subprocess.run(args,check=True,timeout=1800,stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                            with av.open(str(target)) as converted:
                                if not converted.streams.video or not converted.duration:raise ValueError()
                                row.update(width=converted.streams.video[0].width,height=converted.streams.video[0].height,
                                           duration=converted.duration/av.time_base)
            except Exception as exc:
                raise HTTPException(400,t('local_decode')) from exc
            if kind in ('assets','music'):
                match=duplicate(base,output,sha,target)
                if match:return dict(id=match,duplicate=True,kind=kind,has_audio=stock_video.clip_info(match).get('has_audio') if kind=='clips' else None)
            write(folder/'meta.json',row)
            folder.rename(item(kind,ident))
            return dict(id=ident,duplicate=False,kind=kind,has_audio=row.get("has_audio"))

@router.get('/local')
def local_listing():
    """Return public card data only. Keep original file paths and private tags off this route."""
    rows=[]
    for kind,output in (('music','audio.wav'),('clips','video.mp4')):
        for meta in (STORE/kind).glob('*/meta.json'):
            if not re.fullmatch('[a-f0-9]{32}',meta.parent.name):continue
            try:
                data=json.loads(meta.read_text(encoding='utf-8-sig'))
                if not isinstance(data,dict) or data.get('archived') or not data.get('local_sha256'):continue
                if not (meta.parent/output).is_file():continue
                rows.append(dict(kind=kind,id=meta.parent.name,name=data.get('name') or meta.parent.name,
                                 has_audio=data.get('has_audio'),modified=meta.stat().st_mtime_ns))
            except (OSError,ValueError):
                continue
    return sorted(rows,key=lambda x:x['modified'],reverse=True)
