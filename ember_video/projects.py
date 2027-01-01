"""Local media storyboards, separate from game state and media generation."""
import json
import threading
import uuid
import time
import hashlib
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Literal
from .config import HOME, t
from .media_options import CaptionOverride,OutputSettings

router = APIRouter(prefix='/projects')
STORE = HOME / 'projects'
lock = threading.RLock()
video_lock = threading.RLock()

def video_record(ident, spec):
    """Persist a stable reference, never copy or relabel the rendered bytes."""
    project = spec.get('project', {})
    pid = project.get('id')
    if not pid or spec.get('kind') not in ('render', 'import_video'):
        return {}
    from . import media
    media.item('jobs', ident)  # Validate the public identifier.
    with video_lock:
        target = folder(pid)/'video-versions'/(ident+'.json')
        if target.exists():
            return json.loads(target.read_text(encoding='utf-8'))
        record = dict(video_job_id=ident, project_id=pid,
                      project_revision=project.get('revision'),
                      created_at=(media.item('jobs', ident)/'spec.json').stat().st_mtime,
                      media_path='media/jobs/'+ident+'/output.mp4')
        write_json(target, record)
        return record

from .animation import Layer, SubtitleWindow

class SourceFraming(BaseModel):
    frame_zoom:float=Field(default=1,ge=.25,le=4,allow_inf_nan=False)
    frame_zoom_end:float|None=Field(default=None,ge=.25,le=4,allow_inf_nan=False)
    frame_fit:Literal['cover','contain']='cover'
    frame_x:float=Field(default=.5,ge=0,le=1,allow_inf_nan=False)
    frame_y:float=Field(default=.5,ge=0,le=1,allow_inf_nan=False)
    frame_x_end:float|None=Field(default=None,ge=0,le=1,allow_inf_nan=False)
    frame_y_end:float|None=Field(default=None,ge=0,le=1,allow_inf_nan=False)

class Shot(SourceFraming):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(default_factory=lambda:uuid.uuid4().hex,pattern=r'^[a-f0-9]{32}$')
    start:float=Field(default=0,ge=0,le=600,allow_inf_nan=False)
    end:float=Field(default=5,gt=0,le=600,allow_inf_nan=False)
    image_id:str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
    clip_id:str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
    clip_start:float=Field(default=0,ge=0,le=1800,allow_inf_nan=False)
    clip_end:float|None=Field(default=None,gt=0,le=1800,allow_inf_nan=False)
    clip_speed:float=Field(default=1,ge=.5,le=2,allow_inf_nan=False)
    clip_loop:bool=False
    clip_volume:float=Field(default=0,ge=0,le=2,allow_inf_nan=False)
    effect:Literal['none','zoom_in','zoom_out','pan_left','pan_right','fade']='none'
    editorial_notes:str=Field(default='',max_length=3000)
    @model_validator(mode='after')
    def valid(self):
        if self.end<=self.start or bool(self.image_id)==bool(self.clip_id):raise ValueError(t('project_invalid'))
        return self

class Scene(SourceFraming):
    model_config = ConfigDict(extra='forbid')
    region_offset:float=Field(default=0,ge=0,le=600,allow_inf_nan=False)
    region_duration:float|None=Field(default=None,gt=0,le=600,allow_inf_nan=False)
    editorial_notes: str = Field(default='', max_length=12000)
    shots:list[Shot]=Field(default_factory=list,max_length=200)
    audio_start:float=Field(default=0,ge=0,le=1800,allow_inf_nan=False)
    audio_end:float|None=Field(default=None,gt=0,le=1800,allow_inf_nan=False)
    music_id:str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
    music_gain:float=Field(default=.15,ge=0,le=1,allow_inf_nan=False)
    transition_in:float=Field(default=0,ge=0,le=3,allow_inf_nan=False)
    transition_kind:Literal['dissolve','page_turn']='dissolve'
    id: str = Field(pattern=r'^[a-f0-9]{32}$')
    title: str = Field(max_length=200)
    script: str = Field(default='', max_length=10000)
    image_prompt: str = Field(default='', max_length=5000)
    video_prompt: str = Field(default='', max_length=5000)
    duration: float = Field(default=5, ge=1, le=600, allow_inf_nan=False)
    image_id: str = Field(default='', pattern=r'^(|[a-f0-9]{32})$')
    clip_id: str = Field(default='', pattern=r'^(|[a-f0-9]{32})$')
    clip_start: float = Field(default=0, ge=0, allow_inf_nan=False)
    clip_loop: bool = False
    clip_speed: float = Field(default=1, ge=.5, le=2, allow_inf_nan=False)
    clip_volume: float = Field(default=0, ge=0, le=2, allow_inf_nan=False)
    clip_end: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    clip_review: dict = Field(default_factory=dict)
    audio_job_id: str = Field(default='', pattern=r'^(|[a-f0-9]{24})$')
    duration_mode: Literal['fixed','audio'] = 'fixed'
    effect: Literal['none','zoom_in','zoom_out','pan_left','pan_right','fade'] = 'none'
    caption: CaptionOverride=Field(default_factory=CaptionOverride)
    subtitle_mode: Literal['smart','manual']='smart'
    subtitle_hidden_ranges: list[SubtitleWindow]=Field(default_factory=list,max_length=64)
    layers: list[Layer]=Field(default_factory=list,max_length=16)

    @model_validator(mode='after')
    def valid_cuts(self):
        ordered=sorted(self.shots,key=lambda s:s.start)
        if len({s.id for s in ordered})!=len(ordered) or any(b.start<a.end for a,b in zip(ordered,ordered[1:])):raise ValueError(t('project_invalid'))
        if self.audio_end is not None and self.audio_end<=self.audio_start:raise ValueError(t('project_invalid'))
        return self

class Project(BaseModel):
    model_config = ConfigDict(extra='forbid')
    editorial_notes: str = Field(default='', max_length=24000)
    workflow: Literal['direct','review'] = 'direct'
    title: str = Field(min_length=1, max_length=200)
    revision: int = Field(default=0, ge=0)
    scenes: list[Scene] = Field(default_factory=list)
    audio_job_id: str = Field(default='', pattern=r'^(|[a-f0-9]{24})$')
    language: Literal['he','ru','en'] = 'he'
    output: OutputSettings=Field(default_factory=OutputSettings)

class SavedProject(Project):
    """A project as Ember returned it, so it can be changed and sent back whole."""
    id: str = ''
    monitor_url: str = ''

    def content(self):
        return Project(**self.model_dump(exclude={'id', 'monitor_url'}))

def path(pid):
    if len(pid) != 32 or any(c not in '0123456789abcdef' for c in pid):
        raise HTTPException(404, t('project_missing'))
    return STORE / (pid + '.json')

def folder(pid):
    path(pid)
    return STORE/pid

def write_json(target,data):
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_suffix('.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    temporary.replace(target)

@router.get('')
def listing():
    with lock:
        return [json.loads(p.read_text(encoding='utf-8')) for p in sorted(STORE.glob('*.json'), key=lambda p:p.stat().st_mtime, reverse=True)]

@router.post('')
def create(project: Project):
    return save(uuid.uuid4().hex, project, creating=True)

def save(pid, project, creating=False):
    with lock:
        target = path(pid)
        if not creating and not target.exists():
            raise HTTPException(404, t('project_missing'))
        previous = json.loads(target.read_text(encoding='utf-8')) if target.exists() else {'revision':0}
        if project.revision != previous['revision']:
            raise HTTPException(409, t('project_conflict'))
        ids = [s.id for s in project.scenes]
        if len(ids) != len(set(ids)):
            raise HTTPException(400, t('project_invalid'))
        STORE.mkdir(parents=True, exist_ok=True)
        data = dict(project.model_dump(), id=pid, revision=previous['revision']+1)
        # Preserve old projects on their first edit as well as every future draft.
        if previous['revision']:
            old=folder(pid)/'versions'/f"{previous['revision']}.json"
            if not old.exists():write_json(old,previous)
        write_json(folder(pid)/'versions'/f"{data['revision']}.json",data)
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        temp.replace(target)
        return data

class ArchiveSelection(BaseModel):
    revisions: dict[str, int] = Field(min_length=1, max_length=500)

@router.post('/archive/selected')
def archive_selected(body: ArchiveSelection):
    from . import media
    with media.lock, lock:
        for pid, revision in body.revisions.items():
            if read(pid)['revision'] != revision:
                raise HTTPException(409, t('project_conflict'))
        for status_path in (media.STORE/'jobs').glob('*/status.json'):
            status = json.loads(status_path.read_text(encoding='utf-8'))
            if status.get('project_id') in body.revisions and status.get('status') in ('queued','running','cancelling'):
                raise HTTPException(409, t('project_archive_busy'))
        archive = STORE.parent/'removed-projects'/uuid.uuid4().hex
        archive.mkdir(parents=True)
        moved = []
        try:
            for pid in body.revisions:
                for source in (folder(pid), path(pid)):
                    if source.exists():
                        destination = archive/source.name
                        source.rename(destination)
                        moved.append((source, destination))
        except OSError:
            for source, destination in reversed(moved):
                destination.rename(source)
            raise
        return {'archived': list(body.revisions)}

@router.post('/{pid}')
def update(pid: str, project: SavedProject):
    if project.id and project.id != pid:
        raise HTTPException(400, t('project_id_mismatch').format(inner=project.id, outer=pid))
    return save(pid, project.content())

@router.get('/{pid}')
def read(pid: str):
    with lock:
        target=path(pid)
        if not target.exists():raise HTTPException(404,t('project_missing'))
        return json.loads(target.read_text(encoding='utf-8'))

@router.get('/{pid}/workspace')
def workspace(pid: str):
    from . import media
    project=read(pid)
    jobs=[]
    for target in (media.STORE/'jobs').glob('*/spec.json'):
        spec=json.loads(target.read_text(encoding='utf-8'))
        if spec.get('project',{}).get('id')!=pid:continue
        status=media.state(target.parent.name)
        jobs.append(dict(status,id=target.parent.name,project_revision=spec['project'].get('revision'),created_at=target.stat().st_mtime))
    jobs.sort(key=lambda row:row['created_at'],reverse=True)
    versions=[json.loads(p.read_text(encoding='utf-8')) for p in (folder(pid)/'versions').glob('*.json')]
    if not any(v['revision']==project['revision'] for v in versions):versions.append(project)
    assets_file=folder(pid)/'assets.json'
    assets=json.loads(assets_file.read_text(encoding='utf-8')) if assets_file.exists() else []
    seen={(a['kind'],a['asset_id']) for a in assets}
    def include(kind,ident):
        if ident and (kind,ident) not in seen:
            seen.add((kind,ident));assets.append(dict(kind=kind,asset_id=ident))
    for version in versions:
        include('audio',version.get('audio_job_id'))
        for scene in version.get('scenes',[]):
            include('clip',scene.get('clip_id'))
            include('image',scene.get('image_id'));include('audio',scene.get('audio_job_id'))
            include('music',scene.get('music_id'))
            for shot in scene.get('shots',[]):
                include('image',shot.get('image_id'));include('clip',shot.get('clip_id'))
            for layer in scene.get('layers',[]):
                include('image',layer.get('image_id'));include('sound',layer.get('sound_id'))
        include('music',version.get('output',{}).get('music_id'))
        for segment in version.get('output',{}).get('music_segments',[]):include('music',segment.get('music_id'))
        for cue in version.get('output',{}).get('sound_effects',[]):include('sound',cue.get('sound_id'))
    from .project_handoff import build
    from .video_library import project_row
    from .video_templates import used_by
    return dict(uploads=project_row(project),video_template=used_by(pid),project=project,handoff=build(project),jobs=jobs,video_versions=[j for j in jobs if j.get('kind') in ('render','import_video')],versions=sorted(versions,key=lambda v:v['revision'],reverse=True),assets=assets,approved_video=approval(pid),editor_path='/?project='+pid+'#scenes')

def approval(pid):
    target=folder(pid)/'approval.json'
    return json.loads(target.read_text(encoding='utf-8')) if target.exists() else None

def video_file(pid,jid):
    from . import media
    read(pid)
    state=media.state(jid)
    if state.get('status')!='ready' or state.get('kind') not in ('render','import_video'):
        raise HTTPException(409,t('media_not_ready'))
    directory=media.item('jobs',jid)
    spec=json.loads((directory/'spec.json').read_text(encoding='utf-8'))
    if spec.get('project',{}).get('id')!=pid:raise HTTPException(409,t('project_conflict'))
    target=directory/'output.mp4'
    if not target.is_file():raise HTTPException(404,t('missing'))
    return target,spec

def file_hash(target):
    with target.open('rb') as source:return hashlib.file_digest(source,'sha256').hexdigest()

class VideoApproval(BaseModel):
    video_job_id:str=Field(pattern=r'^[a-f0-9]{32}$')

@router.post('/{pid}/approve-video')
def approve_video(pid:str,body:VideoApproval):
    target,spec=video_file(pid,body.video_job_id)
    digest=file_hash(target)
    with lock:
        old=approval(pid)
        if old and old['video_job_id']==body.video_job_id and old['sha256']==digest:return old
        data=dict(project_id=pid,video_job_id=body.video_job_id,project_revision=spec['project']['revision'],sha256=digest,approved_at=time.time())
        write_json(folder(pid)/'approvals'/(uuid.uuid4().hex+'.json'),data)
        write_json(folder(pid)/'approval.json',data)
        return data

def approved_video(pid):
    with lock:
        read(pid)
        data=approval(pid)
    if not data:raise HTTPException(409,t('project_video_unapproved'))
    target,_=video_file(pid,data['video_job_id'])
    if file_hash(target)!=data['sha256']:raise HTTPException(409,t('project_video_unapproved'))
    return data

class Restore(BaseModel):
    version:int=Field(ge=1)
    revision:int=Field(ge=1)

@router.post('/{pid}/restore')
def restore(pid:str,body:Restore):
    with lock:
        current=read(pid)
        if current['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        target=folder(pid)/'versions'/f'{body.version}.json'
        if not target.exists():raise HTTPException(404,t('missing'))
        data=json.loads(target.read_text(encoding='utf-8'))
        return save(pid,Project(**{**{k:v for k,v in data.items() if k in Project.model_fields},'revision':body.revision}))

class AssetReference(BaseModel):
    kind:Literal['image','audio','clip','download','music']
    asset_id:str=Field(pattern=r'^[a-f0-9]{24,32}$')

@router.post('/{pid}/assets')
def attach_asset(pid:str,body:AssetReference):
    from . import media
    with lock:
        read(pid)
        if body.kind=='image':
            valid=(media.item('assets',body.asset_id)/'meta.json').exists()
        elif body.kind=='music':
            from .music import read_track
            read_track(body.asset_id)
            valid=(media.item('music',body.asset_id)/'audio.wav').is_file()
        elif body.kind=='clip':
            valid=(media.item('clips',body.asset_id)/'meta.json').exists()
        elif body.kind=='download':
            from .download_tools import read as read_download
            valid=read_download(body.asset_id)['status']=='ready'
        else:
            valid=bool(re.fullmatch('[a-f0-9]{24}',body.asset_id)) and (media.AUDIO_HOME/'jobs'/body.asset_id/'status.json').exists()
        if not valid:raise HTTPException(404,t('missing'))
        target=folder(pid)/'assets.json'
        rows=json.loads(target.read_text(encoding='utf-8')) if target.exists() else []
        record=body.model_dump()
        if not any(all(row[k]==v for k,v in record.items()) for row in rows):
            rows.append(dict(record,added_at=time.time()));write_json(target,rows)
        return record
