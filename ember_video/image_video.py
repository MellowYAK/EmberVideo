"""Local image animation jobs; existing image/clip IDs remain authoritative."""
import json, os, shutil, subprocess, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Literal
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from . import media, projects
from .config import ROOT, t
from .voice_job_io import read_json, write_json

router=APIRouter(prefix='/image-video')
pool=ThreadPoolExecutor(max_workers=1)
lock=threading.RLock()
# Resolve from the physical voice store so model/runtime files stay on E:.
RUNTIME=(ROOT/'.tools/voice').resolve().parent/'i2v'

OUTPUT_SIZES = {
    'standard': {'landscape': (512, 320), 'portrait': (320, 512), 'square': (384, 384)},
    'hd_fast': {'landscape': (1280, 720), 'portrait': (720, 1280), 'square': (1024, 1024)},
    'hd': {'landscape': (1280, 720), 'portrait': (720, 1280), 'square': (1024, 1024)},
}

def generation_size(quality, orientation):
    if quality == 'hd_fast':
        return {'landscape': (800, 448), 'portrait': (448, 800), 'square': (576, 576)}[orientation]
    width, height = OUTPUT_SIZES[quality][orientation]
    return ((width + 31) // 32 * 32, (height + 31) // 32 * 32)


class Generate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    image_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    source_kind:Literal['image','clip','video']='image'
    source_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    name:str=Field(min_length=1,max_length=200)
    prompt:str=Field(min_length=3,max_length=2000)
    # Empty or missing values come from the profile of the model.
    orientation:Literal['','landscape','portrait','square']='landscape'
    quality:Literal['','standard','hd_fast','hd']='standard'
    frames:int=Field(default=49,ge=0,le=400)
    seed:int|None=Field(default=42,ge=0,le=2147483647)
    project_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    model:str=Field(default='',max_length=80)
    profile:str=Field(default='',max_length=100)
    settings:dict=Field(default_factory=dict,max_length=20)
    @model_validator(mode='after')
    def valid_source(self):
        if (self.source_kind=='image' and (not self.image_id or self.source_id)) or (self.source_kind!='image' and (not self.source_id or self.image_id)):
            raise ValueError(t('invalid'))
        return self

def source_video(kind,ident):
    if kind=='clip':
        target=media.item('clips',ident)/'video.mp4'
    elif kind=='video':
        row=media.state(ident)
        if row.get('status')!='ready' or row.get('kind') not in ('render','import_video'):raise HTTPException(409,t('media_not_ready'))
        target=media.item('jobs',ident)/'output.mp4'
    else:raise HTTPException(400,t('invalid'))
    if not target.is_file():raise HTTPException(404,t('missing'))
    return target

@router.get('/sources')
def sources():
    rows=[]
    for p in (media.STORE/'clips').glob('*/meta.json'):
        row=read_json(p)
        if (p.parent/'video.mp4').is_file():rows.append(dict(kind='clip',id=p.parent.name,name=row.get('name') or p.parent.name))
    for p in (media.STORE/'jobs').glob('*/status.json'):
        row=read_json(p)
        if row.get('status')=='ready' and row.get('kind') in ('render','import_video') and (p.parent/'output.mp4').is_file():
            spec=read_json(p.parent/'spec.json');rows.append(dict(kind='video',id=p.parent.name,name=spec.get('project',{}).get('title') or p.parent.name))
    return rows

def folder(jid):return media.item('image-video',jid)

@router.get('/capabilities')
def capabilities():
    from .config import HOME
    setting=HOME/'image-video-settings.json'
    from . import visual_engines
    chosen=visual_engines.defaults()['video'];models=visual_engines.listing('video')
    row=next((m for m in models if m['id']==chosen),None)
    enabled=bool(chosen) and (read_json(setting).get('enabled',True) if setting.exists() else True)
    return dict(installed=bool(chosen),enabled=enabled,model=row['name'] if row else '',default=chosen,models=models,
                fps=row['fps'] if row else 24,frames=row['frames'] if row else [25,49,73,97],qualities=row['sizes'] if row else OUTPUT_SIZES,guide=t('i2v_guide'))

@router.get('/jobs')
def listing():
    return [status(p.parent.name) for p in sorted((media.STORE/'image-video').glob('*/status.json'),key=lambda x:x.stat().st_mtime,reverse=True)][:100]

@router.get('/jobs/{jid}')
def status(jid:str):
    p=folder(jid)/'status.json'
    if not p.exists():raise HTTPException(404,t('missing'))
    row=read_json(p)
    if row.get('error_key'):row['error']=t(row['error_key'])
    return row

@router.get('/jobs/{jid}/video')
def video(jid:str):
    row=status(jid)
    if row['status']!='ready':raise HTTPException(409,t('missing'))
    return FileResponse(media.item('clips',row['clip_id'])/'video.mp4',media_type='video/mp4')

def fit(model,body):
    """Settings the model supports. A call that names no model may carry another model's values."""
    from . import visual_engines
    row=visual_engines.describe(model);sizes,frames=row['sizes'],row['frames'];quality,count=body.quality,body.frames
    if body.model:
        if quality and quality not in sizes:raise visual_engines.EngineError('visual_size_unsupported')
        if count and count not in frames:raise visual_engines.EngineError('visual_frames_unsupported')
    else:
        if quality and quality not in sizes:quality=next(iter(sizes))
        if count and count not in frames:count=min(frames,key=lambda n:abs(n-count))
    return quality,count

@router.post('/jobs')
def create(body:Generate):
    from . import visual_engines
    from .visual_profiles import settle
    state=capabilities()
    if not state['installed']:raise HTTPException(409,t('i2v_not_installed'))
    if not state['enabled']:raise HTTPException(409,t('i2v_disabled'))
    try:
        model=visual_engines.resolve('video',body.model);quality,count=fit(model,body)
        given={k:v for k,v in dict(orientation=body.orientation,quality=quality,frames=count or None,seed=body.seed).items() if v not in ('',None)}
        chosen=settle(model,body.profile,{**given,**body.settings});values=chosen['values']
        if model in visual_engines.MODELS:visual_engines.choose_card(model)
    except visual_engines.EngineError as error:raise HTTPException(409,error.text())
    source=media.item('assets',body.image_id)/'image.png' if body.source_kind=='image' else source_video(body.source_kind,body.source_id)
    if not source.exists():raise HTTPException(404,t('missing'))
    if body.project_id:projects.read(body.project_id)
    with lock:
        if sum(x['status'] in ('queued','running') for x in listing())>=3:raise HTTPException(429,t('download_queue_full'))
        jid=uuid.uuid4().hex;p=folder(jid);p.mkdir(parents=True)
        if body.source_kind=='image':shutil.copyfile(source,p/'input.png')
        write_json(p/'spec.json',dict(body.model_dump(),model=model,**{k:values[k] for k in ('orientation','quality','frames','seed')},values=values,profile_id=chosen['profile_id'],profile_name=chosen['profile_name'],changed=chosen['changed']))
        write_json(p/'status.json',dict(id=jid,kind='image_video',status='queued',name=body.name,created_at=time.time(),project_id=body.project_id,model=model,profile_id=chosen['profile_id'],profile_name=chosen['profile_name'],changed=bool(chosen['changed'])))
        pool.submit(run,jid)
    return status(jid)

@router.get('/jobs/{jid}/spec')
def specification(jid:str):
    status(jid)
    return read_json(folder(jid)/'spec.json')

@router.post('/jobs/{jid}/cancel')
def cancel(jid:str):
    with lock:
        row=status(jid)
        if row['status'] in ('queued','running'):(folder(jid)/'cancel.request').touch()
    return row

def run(jid):
    p=folder(jid);row=read_json(p/'status.json')
    try:
        if (p/'cancel.request').exists():raise InterruptedError()
        row.update(status='running',stage='i2v_loading');write_json(p/'status.json',row)
        model=read_json(p/'spec.json').get('model') or 'ltx-2b'
        if model=='ltx-2b':
            from . import visual_engines
            env,_=visual_engines.legacy_env(model);env.update(HF_HUB_OFFLINE='1',HF_HOME=str(RUNTIME/'cache'),TEMP=str(RUNTIME/'tmp'),TMP=str(RUNTIME/'tmp'),PYTHONUTF8='1')
            with (p/'worker.log').open('w',encoding='utf-8') as log:
                subprocess.run([str(RUNTIME/'venv/Scripts/python.exe'),'-m','ember_video.image_video_worker',str(p)],cwd=ROOT,env=env,stdout=log,stderr=log,check=True,timeout=3600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        else:generate(p,model)
        if (p/'cancel.request').exists():raise InterruptedError()
        result=read_json(p/'result.json');spec=read_json(p/'spec.json')
        if spec['project_id']:projects.attach_asset(spec['project_id'],projects.AssetReference(kind='clip',asset_id=result['clip_id']))
        row.update(read_json(p/'status.json'))
        row.update(result,status='ready',stage='i2v_ready',fraction=1)
        row.pop('error_key',None);row.pop('error',None)
    except Exception as error:
        row.update(read_json(p/'status.json'))
        row.update(status='cancelled' if (p/'cancel.request').exists() else 'failed',error_key=getattr(error,'key','i2v_failed'))
    write_json(p/'status.json',row)

def generate(p,model):
    """One clip from a catalog model, stored with the same fields as LTX clips."""
    from . import visual_engines as engines
    import imageio_ffmpeg
    from PIL import Image,ImageOps
    from .image_video_worker import last_frame
    spec=read_json(p/'spec.json');started=time.monotonic();continuation=spec['source_kind']!='image'
    def check():
        if (p/'cancel.request').exists():raise InterruptedError('cancelled')
    def update(**changes):
        if changes.get('stage'):changes['stage']='i2v_'+changes['stage']
        row=read_json(p/'status.json');row.update(changes,updated_at=time.time());write_json(p/'status.json',row)
    update(stage='waiting')
    if continuation:
        update(stage='extracting');last_frame(source_video(spec['source_kind'],spec['source_id']),p/'input.png',check)
    width,height=engines.size_of(model,spec['quality'],spec['orientation'])
    with Image.open(p/'input.png') as image:ImageOps.fit(image.convert('RGB'),(width,height),method=Image.Resampling.LANCZOS).save(p/'start.png')
    raw=p/'output.avi';result=engines.run_sdcpp(model,spec,p,raw,check,update,source=p/'start.png')
    check();update(stage='saving')
    fps=engines.MODELS[model]['fps'];count=spec['frames']-(1 if continuation else 0)
    ident=uuid.uuid4().hex;out=media.item('clips',ident);out.mkdir(parents=True)
    exe=imageio_ffmpeg.get_ffmpeg_exe();options=dict(check=True,stdin=subprocess.DEVNULL,capture_output=True,timeout=600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    # A continuation starts on the last frame of its source, which must not be shown twice.
    # sd-cli writes full-range colours; players expect the normal video range.
    skip=['-vf',('trim=start_frame=1,setpts=PTS-STARTPTS,' if continuation else '')+'scale=out_range=tv,format=yuv420p']
    subprocess.run([exe,'-nostdin','-loglevel','error','-y','-i',str(raw),*skip,'-an','-c:v','libx264','-crf','16','-preset','medium','-pix_fmt','yuv420p','-r',str(fps),'-movflags','+faststart',str(out/'video.mp4')],**options)
    subprocess.run([exe,'-nostdin','-loglevel','error','-y','-i',str(out/'video.mp4'),'-frames:v','1','-q:v','3',str(out/'poster.jpg')],**options)
    info=dict(id=ident,name=spec['name'],provider='local_sdcpp',source_image_id=spec['image_id'],generation_job_id=p.name,prompt=spec['prompt'],seed=spec['seed'],duration=count/fps,width=width,height=height,
              quality=spec['quality'],upscale_method='none',generation_width=width,generation_height=height,orientation=spec['orientation'],model=model,runtime_release=engines.CATALOG['runtime']['release'],
              source_kind=spec['source_kind'],source_id=spec['source_id'],continuation=continuation,profile_name=spec.get('profile_name',''),settings=spec.get('values') or {})
    write_json(out/'meta.json',info);raw.unlink(missing_ok=True)
    write_json(p/'result.json',dict(clip_id=ident,quality=spec['quality'],width=width,height=height,duration=info['duration'],elapsed_seconds=round(time.monotonic()-started,2),generation_seconds=result['elapsed'],card=result['card'],video_url='/stock/clips/'+ident+'/video'))

def recover():
    for p in (media.STORE/'image-video').glob('*/status.json'):
        row=read_json(p)
        if row.get('status') in ('queued','running'):
            row.update(status='failed',error_key='i2v_interrupted');write_json(p,row)

class Append(BaseModel):
    model_config=ConfigDict(extra='forbid')
    clip_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    project_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    revision:int=Field(default=0,ge=0)

def clip_scenes(ident):
    from .stock_video import clip_info
    import math
    source_video('clip',ident);info=clip_info(ident)
    duration=float(info['duration'])
    if not math.isfinite(duration) or duration<1:raise HTTPException(400,t('invalid'))
    count=math.ceil(duration/600);span=duration/count
    return [projects.Scene(id=uuid.uuid4().hex,title=info.get('name') or ident,clip_id=ident,clip_start=i*span,clip_end=(i+1)*span,duration=span,clip_volume=1).model_dump() for i in range(count)]

@router.post('/append')
def append_clip(body:Append):
    """Append only; a new continuation project reuses its complete source ancestry."""
    from .stock_video import clip_info
    with projects.lock:
        extra=clip_scenes(body.clip_id)
        if body.project_id:
            current=projects.read(body.project_id)
            if current['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
            draft={k:v for k,v in current.items() if k in projects.Project.model_fields}
            draft['scenes']+=extra
            return projects.save(body.project_id,projects.Project(**draft))
        info=clip_info(body.clip_id);draft=dict(title=info.get('name') or body.clip_id,scenes=extra,output=dict(subtitles='none',orientation=info.get('orientation','landscape')))
        seen={body.clip_id};parent=info
        while parent.get('continuation') and parent.get('source_id'):
            ident=parent['source_id'];kind=parent['source_kind']
            if ident in seen:raise HTTPException(400,t('invalid'))
            seen.add(ident)
            if kind=='video':
                source=source_video(kind,ident)
                spec=read_json(media.item('jobs',ident)/'spec.json');saved=spec['project']
                if spec.get('kind')=='import_video' or not saved.get('scenes'):
                    # An imported MP4 may have no editable source scenes. Keep its bytes.
                    cid=uuid.uuid5(uuid.NAMESPACE_URL,'ember-video:'+ident).hex
                    out=media.item('clips',cid);out.mkdir(parents=True,exist_ok=True)
                    if not (out/'video.mp4').exists():
                        try:os.link(source,out/'video.mp4')
                        except OSError:shutil.copyfile(source,out/'video.mp4')
                    state=media.state(ident)
                    write_json(out/'meta.json',dict(id=cid,name=saved.get('title') or ident,provider='existing_video',source_video_job_id=ident,duration=state['duration']))
                    draft['scenes']=clip_scenes(cid)+draft['scenes']
                else:
                    draft={**{k:v for k,v in saved.items() if k in projects.Project.model_fields},'title':draft['title'],'revision':0,'scenes':saved['scenes']+draft['scenes']}
                break
            draft['scenes']=clip_scenes(ident)+draft['scenes'];parent=clip_info(ident)
        return projects.create(projects.Project(**draft))

@router.get('')
def page():return FileResponse(ROOT/'ember_video/image-video.html')

@router.get('/app.js')
def script():return FileResponse(ROOT/'ember_video/image-video.js')
