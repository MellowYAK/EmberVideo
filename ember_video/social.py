"""Local publishing ledger and adapter contract. No account is connected by default."""
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from typing import Literal,Protocol
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from .config import HOME,t
from .media import item,state
from .projects import path as project_path

Platform=Literal['youtube','facebook','instagram','tiktok']
PLATFORMS=('youtube','facebook','instagram','tiktok')
router=APIRouter(prefix='/social')

class Adapter(Protocol):
    def publish(self,draft:dict,video_path,subtitle_path)->dict:...
    def comments(self,remote_id:str,cursor:str|None)->dict:...
    def reply(self,comment_id:str,text:str)->dict:...
    def edit(self,remote_id:str,metadata:dict)->dict:...

# Populated only by future account-specific, tested adapters after OAuth consent.
ADAPTERS:dict[str,Adapter]={}

class NotSubmitted(HTTPException):
    """Adapter evidence that no remote post was created; explicit retry is safe."""

def get_adapter(name, channel_id=''):
    if name in ADAPTERS:return ADAPTERS[name]
    if name=='youtube':
        from .youtube import adapter
        return adapter(channel_id)
    if name=='tiktok':
        if channel_id.startswith('bf_'):
            from .buffer_social import BufferAdapter
            return BufferAdapter(channel_id)
        from .tiktok import TikTokAdapter
        return TikTokAdapter(channel_id)
    return None

@contextmanager
def database():
    HOME.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(HOME/'social.sqlite',timeout=20)
    db.row_factory=sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS publications(id TEXT PRIMARY KEY,data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS comments(publication_id TEXT,id TEXT,data TEXT,PRIMARY KEY(publication_id,id));
    CREATE TABLE IF NOT EXISTS replies(request_id TEXT PRIMARY KEY,publication_id TEXT,comment_id TEXT,data TEXT);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,publication_id TEXT,created REAL,kind TEXT,data TEXT);''')
    try:
        with db:yield db
    finally:db.close()

def event(db,ident,kind,data):
    db.execute('INSERT INTO events(publication_id,created,kind,data) VALUES(?,?,?,?)',(ident,time.time(),kind,json.dumps(data,ensure_ascii=False)))

def load(db,ident):
    row=db.execute('SELECT data FROM publications WHERE id=?',(ident,)).fetchone()
    if not row:raise HTTPException(404,t('missing'))
    return json.loads(row['data'])

def save(db,data):db.execute('INSERT OR REPLACE INTO publications VALUES(?,?)',(data['id'],json.dumps(data,ensure_ascii=False)))

def legacy_id():
    from .youtube import legacy_channel
    return (legacy_channel() or {}).get('id','')


def pin_channel(body):
    if body.platform == 'youtube' and 'youtube' not in ADAPTERS:
        from .youtube import select_channel,status
        if body.channel_id or status()['connected']:
            body.channel_id=select_channel(body.channel_id)['id']
    elif body.platform == 'tiktok':
        if body.tiktok_delivery == 'automatic':
            if 'privacy' not in body.model_fields_set:
                body.privacy = 'public'
            if not body.channel_id:
                from .buffer_social import channels
                available = channels()
                if len(available) == 1:
                    body.channel_id = available[0]['id']
            if not body.channel_id.startswith('bf_'):
                raise HTTPException(409,t('tiktok_auto_destination'))
        elif body.channel_id.startswith('bf_') or body.publish_at:
            raise HTTPException(400,t('tiktok_inbox_destination'))
        if body.channel_id.startswith('bf_'):
            from .buffer_social import select_channel
        else:
            from .tiktok import select_channel
        body.channel_id=select_channel(body.channel_id)['id']
    elif body.platform != 'youtube':
        body.channel_id=''


def publication_adapter(data):
    if data['platform']=='youtube' and 'youtube' not in ADAPTERS:
        # Existing publications predate selectors and belong to the legacy channel.
        data['channel_id']=data.get('channel_id') or legacy_id()
        if not data['channel_id']:
            raise HTTPException(409,t('youtube_choose_channel'))
        return get_adapter('youtube',data['channel_id'])
    return get_adapter(data['platform'],data.get('channel_id',''))


@router.get('/connections')
def connections():
    rows=[]
    for name in PLATFORMS:
        connected=bool(ADAPTERS.get(name))
        channel_rows=[]
        if name=='youtube':
            from .youtube import status
            info=status();connected=connected or info['connected'];channel_rows=info['channels']
        if name=='tiktok':
            from .tiktok import status
            info=status();connected=info['connected'];channel_rows=info['channels']
            from .buffer_social import channels
            channel_rows=channel_rows+channels();connected=bool(channel_rows)
        channel_rows=[dict(c,can_schedule=name=='youtube' or c['id'].startswith('bf_')) for c in channel_rows]
        rows.append(dict(platform=name,channels=channel_rows,connected=connected,status='connected' if connected else 'not_connected',can_publish=connected,can_comments=connected and name!='tiktok',can_edit=connected and name=='youtube',can_delete=connected and name=='youtube',can_schedule=connected and (name=='youtube' or any(c['can_schedule'] for c in channel_rows)),can_disclose_ai=connected and name=='youtube',can_download_source=connected and name=='youtube',guide=t('buffer_guide') if name=='tiktok' and any(c.get('provider')=='buffer' for c in channel_rows) else t('social_'+name)))
    return rows

class Draft(BaseModel):
    model_config=ConfigDict(extra='forbid')
    project_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    video_job_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    channel_id:str=Field(default='',pattern=r'^(UC[A-Za-z0-9_-]{22}|tt_[a-f0-9]{32}|bf_[a-f0-9]{24})?$')
    platform:Platform
    tiktok_delivery:Literal['automatic','inbox']='automatic'
    title:str=Field(min_length=1,max_length=200)
    description:str=Field(default='',max_length=5000)
    tags:list[str]=Field(default_factory=list,max_length=50)
    language:Literal['he','ru','en']='he'
    privacy:Literal['private','unlisted','public']='private'
    publish_at:str|None=None
    timezone:str='Asia/Jerusalem'
    contains_synthetic_media:bool|None=None
    include_captions:bool=True
    reply_guidance:str=Field(default='',max_length=4000)
    revision:int=Field(default=0,ge=0)

@router.get('/publications')
def publications(project_id:str=''):
    with database() as db:rows=[json.loads(row['data']) for row in db.execute('SELECT data FROM publications')]
    for row in rows:
        if row['platform']=='youtube' and not row.get('channel_id'):
            row['channel_id']=legacy_id()
    return [row for row in rows if not project_id or row['project_id']==project_id]

def validate_draft(body):
    if body.publish_at:
        from .youtube import normalize_schedule
        if body.platform != 'youtube' and not (body.platform=='tiktok' and (body.channel_id or '').startswith('bf_')):
            raise HTTPException(400,t('social_schedule_unsupported'))
        body.publish_at=normalize_schedule(body.publish_at,body.timezone)
        if body.platform=='youtube':body.privacy='private'
    from .projects import approved_video
    approved=approved_video(body.project_id)
    if body.video_job_id and body.video_job_id!=approved['video_job_id']:raise HTTPException(409,t('project_video_unapproved'))
    body.video_job_id=approved['video_job_id']
    if body.platform=='youtube' and (len(body.title)>100 or sum(len(tag)+2 for tag in body.tags)>500):raise HTTPException(400,t('invalid'))
    if not project_path(body.project_id).is_file():raise HTTPException(404,t('project_missing'))
    info=state(body.video_job_id)
    if info.get('status')!='ready' or info.get('kind') not in ('render','import_video'):raise HTTPException(409,t('media_not_ready'))
    spec=json.loads((item('jobs',body.video_job_id)/'spec.json').read_text(encoding='utf-8'))
    if spec['project'].get('id')!=body.project_id:raise HTTPException(409,t('project_conflict'))
    if any(len(tag)>100 for tag in body.tags):raise HTTPException(400,t('invalid'))

@router.post('/publications')
def create(body:Draft):
    pin_channel(body)
    validate_draft(body)
    data=dict(body.model_dump(),id=uuid.uuid4().hex,status='draft',created_at=time.time())
    data['revision']=1
    with database() as db:save(db,data);event(db,data['id'],'draft_created',{})
    return data

@router.post('/publications/{ident}')
def update(ident:str,body:Draft):
    with database() as db:
        data=load(db,ident)
        if data['revision']!=body.revision or data['status']!='draft':raise HTTPException(409,t('project_conflict'))
        if not body.channel_id: body.channel_id=data.get('channel_id','') or (legacy_id() if body.platform=='youtube' else '')
        pin_channel(body)
        validate_draft(body)
        data.update(body.model_dump(),revision=body.revision+1)
        save(db,data);event(db,ident,'draft_updated',{})
    return data

@router.post('/publications/{ident}/publish')
def publish(ident:str):
    with database() as db:
        db.execute('BEGIN IMMEDIATE');data=load(db,ident)
        if data['status'] in ('published','scheduled','uploaded','awaiting_creator'):return data
        if data['platform']=='tiktok':
            automatic=data.get('tiktok_delivery','automatic')=='automatic'
            if automatic != data.get('channel_id','').startswith('bf_'):
                raise HTTPException(409,t('tiktok_auto_destination' if automatic else 'tiktok_inbox_destination'))
        adapter=publication_adapter(data)
        if not adapter:raise HTTPException(409,t('social_not_connected'))
        if data['status']!='draft':raise HTTPException(409,t('social_unknown'))
        if data.get('project_id'):
            from .projects import approved_video
            if approved_video(data['project_id'])['video_job_id']!=data['video_job_id']:
                raise HTTPException(409,t('project_video_unapproved'))
        if data.get('publish_at'):
            from .youtube import normalize_schedule
            normalize_schedule(data['publish_at'],data.get('timezone','Asia/Jerusalem'))
        data['status']='publishing';save(db,data);event(db,ident,'publish_started',{})
    try:
        folder=item('jobs',data['video_job_id'])
        result=adapter.publish(data,folder/'output.mp4',folder/'subtitles.srt' if data['include_captions'] else None)
        if not result.get('remote_id'):raise ValueError('missing_remote_id')
    except NotSubmitted as exc:
        with database() as db:
            data=load(db,ident)
            data['status']='draft';save(db,data)
            event(db,ident,'not_submitted',{'detail':exc.detail})
        raise
    except Exception as exc:
        with database() as db:
            data=load(db,ident)
            data['status']='unknown';save(db,data)
            # Never persist response bodies, signed upload URLs or credentials.
            evidence={'exception_type':type(exc).__name__}
            response=getattr(exc,'response',None)
            if response is not None:evidence['http_status']=response.status_code
            event(db,ident,'publish_unknown',evidence)
        raise HTTPException(502,t('social_unknown'))
    with database() as db:
        data=load(db,ident)
        data.update(status=result.get('status') or ('scheduled' if data.get('publish_at') else 'published'),remote_id=result['remote_id'],url=result.get('url',''))
        save(db,data);event(db,ident,data['status'],result)
    return data

@router.get('/publications/{ident}/comments')
def comments(ident:str):
    with database() as db:
        publication=load(db,ident)
        result=dict(comments=[json.loads(x['data']) for x in db.execute('SELECT data FROM comments WHERE publication_id=?',(ident,))],replies=[json.loads(x['data']) for x in db.execute('SELECT data FROM replies WHERE publication_id=?',(ident,))])
    if publication.get('platform')=='youtube' and publication.get('remote_id'):
        from .comment_inbox import list_threads
        result['inbox']=list_threads(channel_id=publication.get('channel_id') or legacy_id(),video_id=publication['remote_id'],offset=0,limit=100)
        result['guide']=t('inbox_guide')
    return result

@router.post('/publications/{ident}/sync')
def sync_comments(ident:str):
    with database() as db:data=load(db,ident)
    if not data.get('remote_id'):
        return dict(comments(ident),sync=dict(status='not_published',message=t('comments_not_published'),complete=False))
    adapter=publication_adapter(data)
    if not adapter:raise HTTPException(409,t('social_not_connected'))
    try:result=adapter.comments(data['remote_id'],data.get('comment_cursor'))
    except HTTPException as exc:
        reason={t('youtube_comments_disabled'):'disabled',t('youtube_comments_missing'):'unavailable'}.get(exc.detail) if isinstance(exc.detail,str) else None
        if not reason:raise
        # Retain cached comments/replies; do not imply a successful empty refresh.
        return dict(comments(ident),sync=dict(status=reason,message=exc.detail,complete=False))
    with database() as db:
        for row in result.get('comments',[]):
            db.execute('INSERT OR REPLACE INTO comments VALUES(?,?,?)',(ident,row['id'],json.dumps(row,ensure_ascii=False)))
        data=load(db,ident);data['comment_cursor']=result.get('cursor');save(db,data)
        event(db,ident,'comments_synced',dict(count=len(result.get('comments',[]))))
    return dict(comments(ident),sync=dict(status='synced',complete=not bool(result.get('cursor')),has_more=bool(result.get('cursor'))))

class Reply(BaseModel):
    request_id:str=Field(min_length=8,max_length=100)
    comment_id:str=Field(min_length=1,max_length=200)
    text:str=Field(min_length=1,max_length=5000)

@router.post('/publications/{ident}/reply')
def reply(ident:str,body:Reply):
    with database() as db:
        db.execute('BEGIN IMMEDIATE');data=load(db,ident)
        adapter=publication_adapter(data)
        if not adapter:raise HTTPException(409,t('social_not_connected'))
        previous=db.execute('SELECT data FROM replies WHERE request_id=?',(body.request_id,)).fetchone()
        if previous:
            old=json.loads(previous['data'])
            if old['publication_id']!=ident or old['text']!=body.text or old['comment_id']!=body.comment_id:raise HTTPException(409,t('project_conflict'))
            return old
        for attempted in db.execute('SELECT data FROM replies WHERE comment_id=?',(body.comment_id,)):
            prior=json.loads(attempted['data'])
            if prior['status'] in ('sending','unknown') or (prior['status']=='sent' and prior['text']==body.text):
                raise HTTPException(409,t('inbox_already_handled'))
        if not db.execute('SELECT 1 FROM comments WHERE publication_id=? AND id=?',(ident,body.comment_id)).fetchone():raise HTTPException(404,t('missing'))
        record=dict(body.model_dump(),publication_id=ident,status='sending',created_at=time.time())
        db.execute('INSERT INTO replies VALUES(?,?,?,?)',(body.request_id,ident,body.comment_id,json.dumps(record)))
    try:result=adapter.reply(body.comment_id,body.text);record.update(status='sent',remote_id=result['id'])
    except Exception:record['status']='unknown'
    with database() as db:
        db.execute('UPDATE replies SET data=? WHERE request_id=?',(json.dumps(record,ensure_ascii=False),body.request_id))
        event(db,ident,'reply_'+record['status'],dict(comment_id=body.comment_id))
    return record

@router.get('/publications/{ident}/events')
def history(ident:str):
    with database() as db:
        load(db,ident)
        return [dict(row) for row in db.execute('SELECT created,kind,data FROM events WHERE publication_id=? ORDER BY id',(ident,))]
