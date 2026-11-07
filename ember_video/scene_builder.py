"""Unsaved scene preview using the production layer compositor."""
import io,time,uuid,threading
from collections import OrderedDict
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse,Response
from pydantic import BaseModel,Field
from .config import ROOT,t
from .projects import Scene
router=APIRouter()
preview_frames=OrderedDict()
preview_lock=threading.Lock()

from .effect_templates import TemplateRequest, catalog, expand

@router.get('/scene-builder/templates')
def templates():return catalog()

@router.get('/scene-builder/project/{pid}')
def editor_project(pid:str):
    from . import projects
    from .project_handoff import build
    project=projects.read(pid)
    timing=build(project)['scenes']
    return dict(project=project,durations={s['scene_id']:s['timeline_end']-s['timeline_start'] for s in timing if s['timeline_end'] is not None and s['timeline_start'] is not None})

class TemplatePreview(TemplateRequest):
    scene_duration:float=Field(default=5,ge=1,le=600)

@router.post('/scene-builder/template-layers')
def template_layers(body:TemplatePreview):
    return {'layers':expand(body,body.scene_duration)}

class ApplyTemplate(TemplateRequest):
    revision:int=Field(ge=1)
    scene_id:str=Field(pattern=r'^[a-f0-9]{32}$')

@router.post('/projects/{pid}/apply-template')
def apply_template(pid:str,body:ApplyTemplate):
    from . import projects
    with projects.lock:
        project=projects.read(pid)
        if project['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        scene=next((s for s in project['scenes'] if s['id']==body.scene_id),None)
        if scene is None:raise HTTPException(404,t('missing'))
        duration=scene['duration']
        if scene.get('duration_mode')=='audio':
            import soundfile
            from .media import audio_path
            duration=(scene.get('audio_end') or soundfile.info(str(audio_path(scene.get('audio_job_id','')))).duration)-scene.get('audio_start',0)
        offset=scene.get('region_offset',0)
        body=body.model_copy(update={'start':body.start+offset})
        layers=expand(body,duration+offset)
        if body.image_id:
            from .media import item
            if not (item('assets',body.image_id)/'image.png').is_file():raise HTTPException(404,t('missing'))
        if len(scene.get('layers',[]))+len(layers)>16:raise HTTPException(400,t('invalid'))
        first=len(scene.get('layers',[]));scene.setdefault('layers',[]).extend(layers)
        saved=projects.save(pid,projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields}))
        return dict(project_id=pid,revision=saved['revision'],scene_id=scene['id'],layer_indices=list(range(first,first+len(layers))))

class ScenePatch(BaseModel):
    revision:int=Field(ge=1)
    scene_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    changes:dict
    layer_index:int|None=Field(default=None,ge=0,le=15)
    shot_index:int|None=Field(default=None,ge=0,le=199)

class RegionSplit(BaseModel):
    revision:int=Field(ge=1)
    scene_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    seconds:float=Field(gt=0,lt=600,allow_inf_nan=False)

from .media_options import MusicSegment
class MusicTimelineEdit(BaseModel):
    revision:int=Field(ge=1)
    segments:list[MusicSegment]=Field(max_length=100)

@router.post('/projects/{pid}/music-timeline')
def set_music_timeline(pid:str,body:MusicTimelineEdit):
    from . import projects
    from .music import read_track
    with projects.lock:
        project=projects.read(pid)
        if project['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        for segment in body.segments:read_track(segment.music_id)
        project['output']['music_segments']=[s.model_dump() for s in body.segments]
        saved=projects.save(pid,projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields}))
        return dict(project_id=pid,revision=saved['revision'],music_segments=saved['output']['music_segments'])

def split_region(project,scene_id,seconds):
    import copy
    from .media_worker import timeline
    resolved,_=timeline(project)
    index=next((i for i,s in enumerate(project['scenes']) if s['id']==scene_id),None)
    if index is None:raise HTTPException(404,t('missing'))
    duration=resolved[index]['duration']
    if seconds<1 or duration-seconds<1:raise HTTPException(400,t('region_split_invalid'))
    left=copy.deepcopy(project['scenes'][index]);right=copy.deepcopy(left)
    offset=left.get('region_offset',0);total=left.get('region_duration') or duration
    left.update(duration=seconds,duration_mode='fixed',region_duration=total)
    right.update(id=uuid.uuid4().hex,duration=duration-seconds,duration_mode='fixed',region_offset=offset+seconds,region_duration=total,transition_in=0)
    if left.get('audio_job_id'):
        import soundfile
        from .media import audio_path
        begin=left.get('audio_start',0)
        end=left.get('audio_end') or soundfile.info(str(audio_path(left['audio_job_id']))).duration
        cut=min(end,begin+seconds)
        left['audio_end']=cut
        if cut<end:right.update(audio_start=cut,audio_end=end)
        else:right.update(audio_job_id='',audio_start=0,audio_end=None)
    project['scenes'][index:index+1]=[left,right]
    return right['id']

@router.post('/projects/{pid}/split-region')
def split_saved_region(pid:str,body:RegionSplit):
    from . import projects
    with projects.lock:
        project=projects.read(pid)
        if project['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        right=split_region(project,body.scene_id,body.seconds)
        saved=projects.save(pid,projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields}))
        return dict(project_id=pid,revision=saved['revision'],scene_id=right)

@router.post('/projects/{pid}/edit-scene')
def edit_scene(pid:str,body:ScenePatch):
    from . import projects
    with projects.lock:
        project=projects.read(pid)
        if project['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        scene=next((s for s in project['scenes'] if s['id']==body.scene_id),None)
        if scene is None:raise HTTPException(404,t('missing'))
        if body.shot_index is not None:
            if body.layer_index is not None or 'id' in body.changes:raise HTTPException(400,t('invalid'))
            if body.shot_index>=len(scene.get('shots',[])):raise HTTPException(404,t('missing'))
            scene['shots'][body.shot_index].update(body.changes)
        elif body.layer_index is None:
            if 'id' in body.changes:raise HTTPException(400,t('invalid'))
            scene.update(body.changes)
        else:
            if body.layer_index>=len(scene.get('layers',[])):raise HTTPException(404,t('missing'))
            scene['layers'][body.layer_index].update(body.changes)
        try:validated=projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields})
        except ValueError as exc:raise HTTPException(400,t('invalid')) from exc
        saved=projects.save(pid,validated)
        return dict(project_id=pid,revision=saved['revision'],scene_id=body.scene_id)

@router.get('/scene-builder/templates/{ident}/demo')
def template_demo(ident:str):
    from PIL import Image,ImageDraw
    from .animation import draw_layers
    from .effect_templates import IDS
    if ident not in IDS:raise HTTPException(404,t('missing'))
    layers=expand(TemplateRequest(template_id=ident,image_id='a'*32,duration=.5 if ident in ('flash_cut','wipe_left','wipe_up') else 2),2)
    frames=[]
    for n in range(16):
        frame=Image.new('RGB',(240,160),(35,40,55))
        if ident in ('flash_cut','wipe_left','wipe_up'):
            background=ImageDraw.Draw(frame)
            background.rectangle((15,25,100,140),fill='#237F99')
            background.ellipse((125,30,225,130),fill='#F4AD53')
        for layer in layers:
            if layer['kind']=='image':
                overlay=Image.new('RGBA',frame.size);d=ImageDraw.Draw(overlay)
                y=int(45+max(0,1-n/4)*50);d.ellipse((95,y,145,y+50),fill='#32C6C0');d.rounded_rectangle((75,y+45,165,y+150),20,fill='#32C6C0')
                frame=Image.alpha_composite(frame.convert('RGBA'),overlay).convert('RGB')
            else:frame=draw_layers(frame,[layer],n/8)
        frames.append(frame)
    out=io.BytesIO();frames[0].save(out,'GIF',save_all=True,append_images=frames[1:],duration=125,loop=0)
    return Response(out.getvalue(),media_type='image/gif',headers={'Cache-Control':'private,max-age=3600'})

class Preview(BaseModel):
    scene:Scene
    seconds:float=Field(default=0,ge=0,le=600,allow_inf_nan=False)
    orientation:Literal['portrait','landscape','square']='portrait'

@router.get('/scene-builder')
def page():return FileResponse(ROOT/'ember_video/scene_builder.html')
@router.get('/scene-builder.js')
def script():return FileResponse(ROOT/'ember_video/scene_builder.js')
@router.get('/scene-builder.css')
def style():return FileResponse(ROOT/'ember_video/scene_builder.css')

@router.post('/scene-builder/frame')
def frame(body:Preview):
    from PIL import Image
    from .animation import draw_layers
    from .media_worker import picture
    from .media import item
    size={'portrait':(270,480),'landscape':(480,270),'square':(400,400)}[body.orientation]
    scene=body.scene.model_dump();sec=min(body.seconds,max(0,scene['duration']-1/240))
    from .scene_visual import SceneVisual
    visual=SceneVisual(scene,size)
    try:result=draw_layers(visual.frame(sec),scene['layers'],sec+scene.get('region_offset',0))
    except (OSError,ValueError) as error:raise HTTPException(400,t('invalid')) from error
    finally:visual.close()
    out=io.BytesIO();result.save(out,'JPEG',quality=88)
    return Response(out.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'no-store'})

@router.post('/scene-builder/frame-ticket')
def frame_ticket(body:Preview):
    result=frame(body);token=uuid.uuid4().hex
    with preview_lock:
        preview_frames[token]=(time.monotonic(),result.body)
        while len(preview_frames)>32:preview_frames.popitem(last=False)
    return {'url':'/scene-builder/frames/'+token}

@router.get('/scene-builder/frames/{token}')
def preview_image(token:str):
    with preview_lock:record=preview_frames.get(token)
    if not record or time.monotonic()-record[0]>300:raise HTTPException(404,t('missing'))
    return Response(record[1],media_type='image/jpeg',headers={'Cache-Control':'no-store'})

@router.get('/scene-builder/demo/{motion}')
def demo(motion:Literal['fade','pop','slide_left','slide_up','pulse','shake','typewriter','word_stack','smoke','sparks']):
    from PIL import Image
    from .animation import Layer,draw_layers
    kind=motion if motion in ('smoke','sparks') else 'text'
    layer=Layer(kind=kind,text=t('caption_example'),motion='none' if kind!='text' else motion,x=.5,y=.5,width=.85,font_size=65,color='#FFD565',end=2).model_dump()
    frames=[draw_layers(Image.new('RGB',(180,130),(35,40,55)),[layer],i/10) for i in range(20)]
    out=io.BytesIO();frames[0].save(out,'GIF',save_all=True,append_images=frames[1:],duration=100,loop=0)
    return Response(out.getvalue(),media_type='image/gif',headers={'Cache-Control':'private,max-age=3600'})
