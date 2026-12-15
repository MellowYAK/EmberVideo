import json
import pytest
from fastapi import HTTPException
from ember_video import comment_inbox as inbox, social


@pytest.fixture
def setup(monkeypatch,tmp_path):
    monkeypatch.setattr(social,'HOME',tmp_path)
    monkeypatch.setattr(inbox.youtube,'channels',lambda:[{'id':'owner'}])
    inbox.sync_again.clear()
    inbox.init()


def msg(ident,author,at):
    return dict(id=ident,snippet=dict(textOriginal=ident,authorDisplayName=author,authorChannelId={'value':author},publishedAt=at))


def thread(replies=0):
    return dict(id='thread',snippet=dict(videoId='video',canReply=True,totalReplyCount=replies,topLevelComment=msg('top','viewer','2026-01-01')))


def test_all_pages_and_external_reply_does_not_mark_owner_answered(setup,monkeypatch):
    def api(method,resource,**kw):
        if not kw['params'].get('pageToken'):return dict(items=[msg('a','someone','2026-01-02')],nextPageToken='next')
        return dict(items=[msg('b','someone2','2026-01-03')])
    monkeypatch.setattr(inbox.youtube,'api',api)
    row=inbox.conversation('owner',thread(2));row['video']={'title':'fixture'};inbox.save_thread(row)
    result=inbox.get_thread('owner','thread')
    assert len(result['replies'])==2 and result['needs_reply'] and not result['owner_replied']


def test_owner_then_followup_needs_reply(setup,monkeypatch):
    monkeypatch.setattr(inbox.youtube,'api',lambda *a,**k:dict(items=[msg('own','owner','2026-01-02')]))
    row=inbox.conversation('owner',thread(1));row['video']={};inbox.save_thread(row)
    assert not inbox.get_thread('owner','thread')['needs_reply']
    row['replies'].append(inbox.normalize(msg('follow','viewer','2026-01-03')));inbox.save_thread(row)
    assert inbox.get_thread('owner','thread')['needs_reply']


def test_failed_channel_does_not_skip_next(setup,monkeypatch):
    monkeypatch.setattr(inbox.youtube,'channels',lambda:[{'id':'bad'},{'id':'good'}])
    def api(*a,**k):
        if k['channel_id']=='bad':raise HTTPException(409,'fixture')
        return {'items':[]}
    monkeypatch.setattr(inbox.youtube,'api',api)
    inbox.sync_lock.acquire();inbox.run_sync()
    states={r['channel_id']:r['status'] for r in inbox.sync_status()['channels']}
    assert states=={'bad':'failed','good':'complete'}


def test_cache_read_never_calls_network(setup,monkeypatch):
    monkeypatch.setattr(inbox.youtube,'api',lambda *a,**k:pytest.fail('network'))
    assert inbox.list_threads(offset=0,limit=20)['total']==0


def test_send_idempotent_and_unknown_blocks_another_chat(setup,monkeypatch):
    monkeypatch.setattr(inbox.youtube,'api',lambda *a,**k:dict(items=[thread()]))
    row=inbox.conversation('owner',thread());row['video']={};inbox.save_thread(row)
    calls=[]
    def fail(self,*a):calls.append(a);raise TimeoutError()
    monkeypatch.setattr(inbox.youtube.YouTubeAdapter,'reply',fail)
    body=inbox.InboxReply(channel_id='owner',thread_id='thread',revision=row['revision'],request_id='request-1',text='fixture')
    assert inbox.reply(body)['status']=='unknown'
    assert inbox.reply(body)['status']=='unknown'
    with pytest.raises(HTTPException):inbox.reply(body.model_copy(update={'request_id':'request-2'}))
    assert len(calls)==1


def test_changed_thread_requires_review(setup,monkeypatch):
    row=inbox.conversation('owner',thread());row['video']={};inbox.save_thread(row)
    changed=thread();changed['snippet']['topLevelComment']['snippet']['textOriginal']='edited'
    monkeypatch.setattr(inbox.youtube,'api',lambda *a,**k:dict(items=[changed]))
    monkeypatch.setattr(inbox.youtube.YouTubeAdapter,'reply',lambda *a:pytest.fail('must not send'))
    with pytest.raises(HTTPException) as exc:
        inbox.reply(inbox.InboxReply(channel_id='owner',thread_id='thread',revision=row['revision'],request_id='request-1',text='fixture'))
    assert exc.value.status_code==409


def test_success_blocks_second_request_and_reuses_receipt(setup,monkeypatch):
    monkeypatch.setattr(inbox.youtube,'api',lambda *a,**k:dict(items=[thread()]))
    row=inbox.conversation('owner',thread());row['video']={};inbox.save_thread(row)
    calls=[]
    monkeypatch.setattr(inbox.youtube.YouTubeAdapter,'reply',lambda *a:(calls.append(a) or {'id':'remote'}))
    body=inbox.InboxReply(channel_id='owner',thread_id='thread',revision=row['revision'],request_id='request-1',text='fixture')
    assert inbox.reply(body)['remote_id']=='remote'
    assert inbox.reply(body)['remote_id']=='remote'
    with pytest.raises(HTTPException):inbox.reply(body.model_copy(update={'request_id':'request-2'}))
    assert len(calls)==1


def test_failed_sync_preserves_cached_conversation(setup,monkeypatch):
    row=inbox.conversation('owner',thread());row['video']={};inbox.save_thread(row)
    def fail(*a,**k):raise HTTPException(409,'fixture')
    monkeypatch.setattr(inbox.youtube,'api',fail)
    inbox.sync_channel({'id':'owner'})
    assert inbox.get_thread('owner','thread')['available']
    assert inbox.sync_status()['channels'][0]['status']=='failed'


def test_page_is_utf8_and_localized():
    page=inbox.inbox_page()
    assert page.status_code==200
    assert '__LABELS__' not in page.body.decode('utf-8')


def test_channels_run_concurrently_and_reconnect_gets_new_pass(setup,monkeypatch):
    import threading
    channels=[{'id':'a'},{'id':'b'}];calls=[];barrier=threading.Barrier(2)
    monkeypatch.setattr(inbox.youtube,'channels',lambda:[dict(c) for c in channels])
    def sync(channel):
        calls.append((channel['id'],channel.get('connected_at',0)))
        if len(calls)<=2:
            barrier.wait(timeout=3)
            if channel['id']=='b':channels[1]['connected_at']=1
    monkeypatch.setattr(inbox,'sync_channel',sync)
    inbox.sync_lock.acquire();inbox.run_sync()
    assert calls.count(('a',0))==2 and ('b',1) in calls
    assert not inbox.sync_lock.locked()


def test_disconnected_status_hidden_reconnected_status_invalidated(setup,monkeypatch):
    inbox.save_status('removed',status='complete',threads=9,started_at=1)
    inbox.save_status('owner',status='complete',threads=5,started_at=1)
    monkeypatch.setattr(inbox.youtube,'channels',lambda:[{'id':'owner','connected_at':2},{'id':'new'}])
    rows=inbox.sync_status()['channels']
    assert {r['channel_id'] for r in rows}=={'owner','new'}
    assert all(r['status']=='never' for r in rows)


def test_explicit_sync_during_work_requests_fresh_pass(setup,monkeypatch):
    calls=[]
    def sync(channel):
        calls.append(channel['id'])
        if len(calls)==1:assert inbox.start_sync()['resync_pending']
    monkeypatch.setattr(inbox,'sync_channel',sync)
    inbox.sync_lock.acquire();inbox.run_sync()
    assert calls==['owner','owner']
    assert not inbox.sync_again.is_set()


def test_threads_saved_before_later_reply_failure(setup,monkeypatch):
    second=thread(1);second['id']='second'
    def api(method,resource,**kw):
        if resource=='commentThreads':return {'items':[thread(),second]}
        if resource=='videos':return {'items':[]}
        raise HTTPException(502,'fixture')
    monkeypatch.setattr(inbox.youtube,'api',api)
    inbox.sync_channel({'id':'owner'})
    assert inbox.get_thread('owner','thread')['available']
    assert inbox.sync_status()['channels'][0]['status']=='failed'
