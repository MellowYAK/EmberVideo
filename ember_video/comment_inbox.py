"""Shared, durable YouTube conversation cache. Network work never holds a DB lock."""
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from . import youtube
from .config import t
from .social import database

router = APIRouter(prefix='/social/inbox')
sync_lock = threading.Lock()
request_lock = threading.Lock()
sync_again = threading.Event()


def init():
    with database() as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS inbox_threads(channel_id TEXT,id TEXT,data TEXT,PRIMARY KEY(channel_id,id));
        CREATE TABLE IF NOT EXISTS inbox_sync(channel_id TEXT PRIMARY KEY,data TEXT);''')


def save_status(channel, **data):
    data.update(channel_id=channel,updated_at=time.time(),owner_pid=os.getpid())
    with database() as db:
        db.execute('INSERT OR REPLACE INTO inbox_sync VALUES(?,?)',(channel,json.dumps(data)))


def normalize(comment):
    s=comment['snippet']
    return dict(id=comment['id'],text=s.get('textOriginal',s.get('textDisplay','')),
                author=s.get('authorDisplayName',''),author_channel_id=s.get('authorChannelId',{}).get('value',''),
                published_at=s.get('publishedAt',''),updated_at=s.get('updatedAt',s.get('publishedAt','')),
                parent_id=s.get('parentId'))


def conversation(channel, thread):
    s=thread['snippet']; top=normalize(s['topLevelComment'])
    replies=[]; cursor=None; seen=set()
    if s.get('totalReplyCount',0):
        while True:
            params=dict(part='snippet',parentId=top['id'],maxResults=100,textFormat='plainText')
            if cursor:params['pageToken']=cursor
            page=youtube.api('GET','comments',channel_id=channel,params=params)
            replies.extend(normalize(c) for c in page.get('items',[]))
            cursor=page.get('nextPageToken')
            if not cursor:break
            if cursor in seen:raise HTTPException(502,t('inbox_pagination'))
            seen.add(cursor)
    replies.sort(key=lambda r:(r['published_at'],r['id']))
    revision=hashlib.sha256(json.dumps([top,replies],sort_keys=True).encode()).hexdigest()
    return dict(id=thread['id'],channel_id=channel,video_id=s.get('videoId',''),top=top,replies=replies,
                revision=revision,can_reply=s.get('canReply',False),complete=True,available=True,synced_at=time.time())


def save_thread(row):
    with database() as db:
        db.execute('INSERT OR REPLACE INTO inbox_threads VALUES(?,?,?)',
                   (row['channel_id'],row['id'],json.dumps(row,ensure_ascii=False)))


def sync_channel(channel):
    cid=channel['id']; count=0; cursor=None; seen=set(); started=time.time()
    save_status(cid,status='running',threads=0,started_at=started)
    try:
        while True:
            params=dict(part='snippet',allThreadsRelatedToChannelId=cid,maxResults=100,textFormat='plainText',order='time')
            if cursor:params['pageToken']=cursor
            page=youtube.api('GET','commentThreads',channel_id=cid,params=params)
            items=page.get('items',[])
            vids=list({r['snippet'].get('videoId','') for r in items if r['snippet'].get('videoId')})
            videos={}
            for i in range(0,len(vids),50):
                result=youtube.api('GET','videos',channel_id=cid,params={'part':'snippet','id':','.join(vids[i:i+50])})
                videos.update({v['id']:v['snippet'] for v in result.get('items',[])})
            for item in items:
                row=conversation(cid,item)
                row['video']=videos.get(row['video_id'],{})
                save_thread(row); count+=1
                save_status(cid,status='running',threads=count,started_at=started)
            save_status(cid,status='running',threads=count,started_at=started)
            cursor=page.get('nextPageToken')
            if not cursor:break
            if cursor in seen:raise HTTPException(502,t('inbox_pagination'))
            seen.add(cursor)
        with database() as db:
            for stored in db.execute('SELECT id,data FROM inbox_threads WHERE channel_id=?',(cid,)).fetchall():
                row=json.loads(stored['data'])
                if row['synced_at']<started:
                    row['available']=False
                    db.execute('UPDATE inbox_threads SET data=? WHERE channel_id=? AND id=?',(json.dumps(row),cid,row['id']))
        save_status(cid,status='complete',threads=count,started_at=started)
    except Exception as exc:
        save_status(cid,status='failed',threads=count,started_at=started,
                    error=exc.detail if isinstance(exc,HTTPException) and isinstance(exc.detail,str) else t('inbox_sync_failed'))


def connection_signature(channels):
    return {(c['id'],c.get('connected_at',0)) for c in channels}


def run_sync():
    released=False
    try:
        while True:
            channels=youtube.channels()
            signature=connection_signature(channels)
            for channel in channels:
                save_status(channel['id'],status='queued',threads=0,started_at=time.time())
            # A slow or expired account must not delay every other channel.
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(sync_channel,channels))
            with request_lock:
                changed=signature!=connection_signature(youtube.channels())
                if sync_again.is_set() or changed:
                    sync_again.clear()
                    continue
                sync_lock.release();released=True
                return
    finally:
        if not released:
            with request_lock:sync_lock.release()


@router.post('/sync')
def start_sync():
    init()
    with request_lock:
        if sync_lock.acquire(blocking=False):
            sync_again.clear()
            try:
                for channel in youtube.channels():
                    save_status(channel['id'],status='queued',threads=0,started_at=time.time())
                threading.Thread(target=run_sync,daemon=True).start()
            except Exception:
                sync_lock.release();raise
        else:
            # Explicit new requests are coalesced into one fresh pass.
            sync_again.set()
    return sync_status()


@router.get('/status')
def sync_status():
    init()
    connected=youtube.channels()
    with database() as db:stored={r['channel_id']:json.loads(r['data']) for r in db.execute('SELECT channel_id,data FROM inbox_sync')}
    running=sync_lock.locked();rows=[]
    for channel in connected:
        row=stored.get(channel['id'],dict(channel_id=channel['id'],status='never',threads=0))
        if channel.get('connected_at',0)>row.get('started_at',0):
            row=dict(channel_id=channel['id'],status='never',threads=0)
        if row['status'] in ('running','queued') and not running:row.update(status='interrupted',error=t('inbox_interrupted'))
        rows.append(row)
    return dict(running=running,channels=rows,resync_pending=sync_again.is_set(),scope='all_connected_youtube_channels',guide=t('inbox_guide'))


def decorate(row,db):
    messages=[row['top']]+row['replies']; cid=row['channel_id']
    own=[r for r in messages if r['author_channel_id']==cid]
    external=[r for r in messages if r['author_channel_id']!=cid]
    latest_owner=max((r['published_at'] for r in own),default='')
    latest_external=max((r['published_at'] for r in external),default='')
    attempts=[json.loads(r['data']) for r in db.execute('SELECT data FROM replies WHERE comment_id=?',(row['top']['id'],))]
    unresolved=any(r['status'] in ('sending','unknown') for r in attempts)
    sent_after_sync=any(r['status']=='sent' and r.get('created_at',0)>row['synced_at'] for r in attempts)
    row.update(owner_replied=bool(own),other_people_replied=any(r['author_channel_id']!=cid for r in row['replies']),
               needs_reply=bool(external and latest_external>latest_owner and row['available'] and row['can_reply'] and not unresolved and not sent_after_sync),
               reply_attempts=attempts,reply_blocked=unresolved)
    row['reply_publication_id']='inbox:'+cid+':'+row['id']+':'+row['revision']
    row['publications']=[]
    for r in db.execute('SELECT data FROM publications'):
        p=json.loads(r['data'])
        if p.get('platform')=='youtube' and p.get('remote_id')==row['video_id']:
            context={k:p.get(k) for k in ('id','project_id','title','description','reply_guidance')}
            if p.get('project_id'):
                from .projects import path
                try:
                    project=json.loads(path(p['project_id']).read_text(encoding='utf-8'))
                    context['script']=project.get('script',project.get('text','')) or '\n\n'.join(dict.fromkeys(s.get('script','') for s in project.get('scenes',[]) if s.get('script')))
                except (OSError,ValueError,HTTPException):pass
            row['publications'].append(context)
    return row


@router.get('/threads')
def list_threads(channel_id:str='',needs_reply:bool=False,offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100),video_id:str=''):
    init()
    with database() as db:
        rows=[decorate(json.loads(r['data']),db) for r in db.execute('SELECT data FROM inbox_threads'+(' WHERE channel_id=?' if channel_id else ''),(channel_id,) if channel_id else ())]
    if video_id:rows=[r for r in rows if r['video_id']==video_id]
    if needs_reply:rows=[r for r in rows if r['needs_reply']]
    rows.sort(key=lambda r:max([r['top']['published_at']]+[m['published_at'] for m in r['replies']]),reverse=True)
    total=len(rows)
    return dict(threads=rows[offset:offset+limit],total=total,next_offset=offset+limit if offset+limit<total else None,sync=sync_status())


@router.get('/thread')
def get_thread(channel_id:str,thread_id:str):
    init()
    with database() as db:
        r=db.execute('SELECT data FROM inbox_threads WHERE channel_id=? AND id=?',(channel_id,thread_id)).fetchone()
        if not r:raise HTTPException(404,t('missing'))
        return decorate(json.loads(r['data']),db)


class InboxReply(BaseModel):
    channel_id:str
    thread_id:str
    revision:str
    request_id:str=Field(min_length=8,max_length=100)
    text:str=Field(min_length=1,max_length=5000)


@router.post('/reply')
def reply(body:InboxReply):
    row=get_thread(body.channel_id,body.thread_id)
    with database() as db:
        previous=db.execute('SELECT data FROM replies WHERE request_id=?',(body.request_id,)).fetchone()
        if previous:
            old=json.loads(previous['data'])
            if old.get('channel_id')!=body.channel_id or old['comment_id']!=row['top']['id'] or old['text']!=body.text:raise HTTPException(409,t('project_conflict'))
            return old
    # Refresh only this conversation before external send, preventing a stale
    # cache from answering a conversation somebody has already handled.
    page=youtube.api('GET','commentThreads',channel_id=body.channel_id,params={'part':'snippet','id':body.thread_id,'textFormat':'plainText'})
    if not page.get('items'):raise HTTPException(404,t('missing'))
    fresh=conversation(body.channel_id,page['items'][0]);fresh['video']=row['video'];save_thread(fresh)
    if fresh['revision']!=body.revision:raise HTTPException(409,t('inbox_changed'))
    if not fresh['can_reply']:raise HTTPException(409,t('inbox_cannot_reply'))
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        previous=db.execute('SELECT data FROM replies WHERE request_id=?',(body.request_id,)).fetchone()
        if previous:
            old=json.loads(previous['data'])
            if old.get('channel_id')!=body.channel_id or old['comment_id']!=fresh['top']['id'] or old['text']!=body.text:raise HTTPException(409,t('project_conflict'))
            return old
        current=decorate(fresh,db)
        if current['reply_blocked'] or not current['needs_reply']:raise HTTPException(409,t('inbox_already_handled'))
        # Serialize sends for the same conversation across all chats and old tools.
        recent=[r for r in current['reply_attempts'] if r.get('revision')==body.revision and r['status']=='sent']
        if recent:raise HTTPException(409,t('inbox_already_handled'))
        record=dict(body.model_dump(),publication_id='inbox:'+body.channel_id,comment_id=fresh['top']['id'],status='sending',created_at=time.time())
        db.execute('INSERT INTO replies VALUES(?,?,?,?)',(body.request_id,record['publication_id'],record['comment_id'],json.dumps(record)))
    try:
        result=youtube.YouTubeAdapter(body.channel_id).reply(record['comment_id'],body.text)
        record.update(status='sent',remote_id=result['id'])
    except Exception:
        record['status']='unknown'
    with database() as db:db.execute('UPDATE replies SET data=? WHERE request_id=?',(json.dumps(record,ensure_ascii=False),body.request_id))
    return record


@router.get('/page')
def inbox_page():
    from fastapi.responses import HTMLResponse
    from .config import ROOT
    source=(ROOT/'ember_video/comment_inbox.html').read_text(encoding='utf-8')
    from .i18n import language
    return HTMLResponse(source.replace('__LANG__',language.get()).replace('__DIR__','rtl' if language.get()=='he' else 'ltr'))


@router.get('/labels')
def labels():
    from .i18n import catalog
    return {'empty_list':catalog()['ui.local_voice.shell_inbox_empty'],**{k:t('inbox_'+k) for k in ('brand','title','sync','all','unanswered','refresh','reply','send','next','previous','owner','others','pending','complete','running','queued','failed','interrupted','never','changed','sync_failed')}}


@router.get('/client.js')
def client_script():
    from fastapi.responses import FileResponse
    from .config import ROOT
    return FileResponse(ROOT/'ember_video/comment_inbox.js',media_type='text/javascript')


@router.get('/style.css')
def client_style():
    from fastapi.responses import FileResponse
    from .config import ROOT
    return FileResponse(ROOT/'ember_video/comment_inbox.css',media_type='text/css')
