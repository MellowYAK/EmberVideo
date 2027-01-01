"""Where every project belongs and whether its video was uploaded there.

The publishing log is the evidence for uploads made by Ember. Uploads made elsewhere are marked by the person.
Nothing here contacts a platform or publishes."""
import time
from datetime import datetime,timezone
from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from . import media,projects,project_tracking,channel_history
from .config import ROOT,t
from .voice_job_io import read_json

router=APIRouter()
STATES=('uploaded','scheduled','waiting','check','not_uploaded')
KINDS=('render','import_video')
Platform=Literal['youtube','tiktok','instagram','facebook','brand','other']

class Mark(BaseModel):
    model_config=ConfigDict(extra='forbid')
    platform:Platform
    uploaded:bool=True
    video_job_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    name:str=Field(default='',max_length=100)
    channel_id:str=Field(default='',max_length=120)
    url:str=Field(default='',max_length=1000,pattern=r'^(https://[^\s"<>]+)?$')

class Destinations(BaseModel):
    model_config=ConfigDict(extra='forbid')
    destinations:list[project_tracking.Label]=Field(max_length=30)

def marks(pid):
    path=projects.folder(pid)/'upload-marks.json'
    return read_json(path) if path.exists() else []

def ready_videos(pid):
    """Finished video files of one project, newest first."""
    rows=[]
    for path in (projects.folder(pid)/'video-versions').glob('*.json'):
        row=read_json(path);folder=media.item('jobs',row['video_job_id'])
        status=folder/'status.json'
        if not (folder/'output.mp4').is_file() or not status.exists():continue
        state=read_json(status)
        if state.get('status')=='ready':rows.append(dict(id=row['video_job_id'],created_at=row['created_at'],duration=state.get('duration'),revision=row.get('project_revision')))
    return sorted(rows,key=lambda r:r['created_at'],reverse=True)

def published_state(row):
    """What the publishing log proves. A scheduled video counts as uploaded once its time has passed."""
    status=row['status'];confirmed=bool(row.get('remote_id'))
    if status=='published' and confirmed:return 'uploaded'
    if status=='scheduled' and confirmed:
        try:when=datetime.fromisoformat(str(row.get('publish_at','')).replace('Z','+00:00'))
        except ValueError:return 'scheduled'
        if when.tzinfo is None:when=when.replace(tzinfo=timezone.utc)
        return 'uploaded' if when<=datetime.now(timezone.utc) else 'scheduled'
    if status in ('uploaded','awaiting_creator'):return 'waiting'
    if status in ('publishing','unknown','published','scheduled'):return 'check'
    return 'not_uploaded'

def evidence(publications,marked):
    rows=[dict(platform=p['platform'],channel_id=p.get('channel_id',''),name=p.get('channel_name',''),video_job_id=p.get('video_job_id',''),
               state=published_state(p),url=p.get('url',''),publish_at=p.get('publish_at') or '',at=p.get('created_at') or 0,source='log') for p in publications]
    for m in marked:
        rows.append(dict(platform=m['platform'],channel_id=m['channel_id'],name=m['name'],video_job_id=m['video_job_id'],
                         state='uploaded' if m['uploaded'] else 'not_uploaded',url=m['url'],publish_at='',at=m['marked_at'],source='person'))
    return rows

def owner(places,row):
    """The place a record speaks about: the same account or name, or the only place of that platform."""
    rivals=[p for p in places if p['platform']==row['platform'] and not (p.get('channel_id') and row.get('channel_id') and p['channel_id']!=row['channel_id'])]
    exact=[p for p in rivals if row.get('channel_id') and p.get('channel_id')==row['channel_id']] or [p for p in rivals if row.get('name') and channel_history.normalize(p.get('name',''))==channel_history.normalize(row['name'])]
    if exact:return exact[0]
    return rivals[0] if len(rivals)==1 and row['platform'] not in ('brand','other') else None

def decide(rows):
    """The newest word of the person wins over older log rows; otherwise the strongest proof counts."""
    said=max((r for r in rows if r['source']=='person'),key=lambda r:r['at'],default=None)
    if said:rows=[said]+[r for r in rows if r['source']=='log' and r['at']>said['at'] and r['state']!='not_uploaded']
    best=min(rows,key=lambda r:(STATES.index(r['state']),-r['at']),default=None)
    return best or dict(state='not_uploaded',url='',publish_at='',source='',video_job_id='')

def project_row(project,publications=None):
    pid=project['id'];publications=channel_history.index().get(pid,[]) if publications is None else publications
    videos=ready_videos(pid);proof=evidence(publications,marks(pid))
    places=[dict(platform=x['platform'],name=x['name'],channel_id=x.get('channel_id','')) for x in project_tracking.read(pid)['labels']]
    assigned=len(places)
    # An upload to a place nobody assigned still has to be visible.
    for row in proof:
        if row['state']!='not_uploaded' and owner(places,row) is None:
            places.append(dict(platform=row['platform'],name=row['name'],channel_id=row['channel_id']))
    def states(rows):
        result=[]
        for place in places:
            found=decide([r for r in rows if owner(places,r) is place])
            result.append(dict(place,state=found['state'],url=found['url'],publish_at=found['publish_at'],marked_by=found['source'],video_job_id=found['video_job_id']))
        return result
    destinations=states(proof)
    for video in videos:video['destinations']=states([r for r in proof if r['video_job_id']==video['id']])
    kinds=[d['state'] for d in destinations]
    if not videos and not any(k!='not_uploaded' for k in kinds):state='no_video'
    elif kinds and all(k=='uploaded' for k in kinds):state='uploaded'
    elif 'uploaded' in kinds:state='partly'
    else:state=min(kinds or ['not_uploaded'],key=STATES.index)
    approved=(projects.approval(pid) or {}).get('video_job_id')
    main=next((v['id'] for v in videos if v['id']==approved),videos[0]['id'] if videos else '')
    return dict(project_id=pid,title=project['title'],language=project.get('language'),state=state,assigned=assigned>0,destinations=destinations,
                main_video_id=main,videos=videos,updated_at=max([projects.path(pid).stat().st_mtime]+[v['created_at'] for v in videos]))

def matches(row,state,platform,query):
    if state=='uploaded' and row['state'] not in ('uploaded','partly'):return False
    if state=='not_uploaded' and row['state'] not in ('not_uploaded','partly','scheduled','waiting','check'):return False
    if state=='no_video' and row['state']!='no_video':return False
    if platform and not any(d['platform']==platform for d in row['destinations']):return False
    words=channel_history.normalize(query).split()
    text=channel_history.normalize(' '.join([row['title'],row['project_id']]+[d['name'] for d in row['destinations']]))
    return all(w in text for w in words)

def channels():
    """Accounts already connected in Ember, offered as ready destinations."""
    from . import youtube,tiktok,buffer_social
    rows=[];seen=set()
    for platform,source in (('youtube',youtube.channels),('tiktok',tiktok.channels),('tiktok',buffer_social.channels)):
        for c in source():
            if c['id'] in seen:continue
            seen.add(c['id']);rows.append(dict(platform=platform,channel_id=c['id'],name=c.get('title') or c['id']))
    return rows

@router.get('/my-videos/data')
def listing(state:Literal['','uploaded','not_uploaded','no_video','earlier']='',platform:str='',query:str='',offset:int=Query(0,ge=0),limit:int=Query(24,ge=1,le=100)):
    ledger=channel_history.index();stored=projects.listing();known={p['id'] for p in stored}
    rows=[project_row(p,ledger.get(p['id'],[])) for p in stored]
    # Uploads whose project is no longer on this computer keep their title and link.
    earlier=[dict(id=p['id'],title=p['title'],platform=p['platform'],name=p['channel_name'],state=published_state(p),url=p['url'],created_at=p['created_at'] or 0)
             for pid,group in ledger.items() if pid not in known for p in group if published_state(p)!='not_uploaded']
    searched=[r for r in rows if matches(r,'',platform,query)]
    words=channel_history.normalize(query).split()
    past=[r for r in earlier if (not platform or r['platform']==platform) and all(w in channel_history.normalize(r['title']+' '+r['name']) for w in words)]
    counts={'all':len(searched),'earlier':len(past),**{k:sum(matches(r,k,'','') for r in searched) for k in ('uploaded','not_uploaded','no_video')}}
    chosen=past if state=='earlier' else [r for r in searched if matches(r,state,'','')]
    chosen.sort(key=lambda r:r['created_at' if state=='earlier' else 'updated_at'],reverse=True)
    return dict(items=chosen[offset:offset+limit],total=len(chosen),next_offset=offset+limit if offset+limit<len(chosen) else None,counts=counts,channels=channels())

@router.get('/projects/{pid}/uploads')
def uploads(pid:str):return project_row(projects.read(pid))

@router.post('/projects/{pid}/destinations')
def assign(pid:str,body:Destinations):
    """Replace where the project belongs. The plan and the project itself do not change."""
    with projects.lock:
        project=projects.read(pid);unique=[]
        for row in body.destinations:
            if not any(row.platform==x.platform and row.channel_id==x.channel_id and channel_history.normalize(row.name)==channel_history.normalize(x.name) for x in unique):unique.append(row)
        project_tracking.update(pid,project_tracking.Update(revision=project_tracking.read(pid)['revision'],labels=unique))
        return project_row(project)

@router.post('/projects/{pid}/upload-mark')
def mark(pid:str,body:Mark):
    """Record what the person says about an upload. It changes nothing on the platform."""
    with projects.lock:
        project=projects.read(pid);videos=ready_videos(pid)
        ident=body.video_job_id or project_row(project)['main_video_id']
        if body.video_job_id and not any(v['id']==ident for v in videos):raise HTTPException(404,t('missing'))
        row=dict(body.model_dump(),video_job_id=ident,marked_at=time.time())
        # Without a name the person means the one place of that platform, when there is only one.
        places=project_row(project)['destinations'];known=owner(places,row);same=[p for p in places if p['platform']==row['platform']]
        if known is None and len(same)>1 and not row['name'] and not row['channel_id']:
            raise HTTPException(409,t('upload_choose_place').replace('{places}',', '.join(p['name'] for p in same)))
        if known:row.update(name=row['name'] or known['name'],channel_id=row['channel_id'] or known['channel_id'])
        old=marks(pid);projects.write_json(projects.folder(pid)/'upload-marks.json',old+[row])
        return project_row(project)

def make_poster(video,target,share=.3,seconds=None,width=540):
    import av
    with av.open(str(video)) as source:
        stream=source.streams.video[0];length=(source.duration or 0)/av.time_base
        wanted=min(max(0,length-.2),length*share if seconds is None else seconds)
        source.seek(int(wanted*av.time_base));picture=None
        for frame in source.decode(stream):
            picture=frame
            if frame.time is None or frame.time>=wanted:break
        if picture is None:raise ValueError('no_frame')
        image=picture.to_image()
    image.thumbnail((width,width*2));temporary=target.with_name(target.name+'.part')
    image.save(temporary,'JPEG',quality=84);temporary.replace(target)

@router.get('/my-videos/poster/{ident}')
def poster(ident:str):
    folder=media.item('jobs',ident);target=folder/'poster.jpg'
    if not (folder/'output.mp4').is_file():raise HTTPException(404,t('missing'))
    if not target.exists():
        try:make_poster(folder/'output.mp4',target)
        except Exception as error:raise HTTPException(404,t('missing')) from error
    return FileResponse(target,media_type='image/jpeg')

@router.get('/my-videos')
@router.get('/video-templates')
def page():return FileResponse(ROOT/'ember_video/video_library.html')
@router.get('/video-library.js')
def script():return FileResponse(ROOT/'ember_video/video_library.js')
@router.get('/video-library.css')
def style():return FileResponse(ROOT/'ember_video/video_library.css')
