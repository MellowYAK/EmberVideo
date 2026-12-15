import hashlib
import time
from urllib.parse import urlparse, parse_qs
import pytest
from fastapi import HTTPException
from ember_video import tiktok as t


def test_pkce_and_replay(monkeypatch):
    monkeypatch.setattr(t,'status',lambda:dict(configured=True))
    monkeypatch.setattr(t,'read_secret',lambda n:dict(client_key='test'))
    p=parse_qs(urlparse(t.connect()['url']).query);state=p['state'][0]
    assert p['code_challenge'][0]==hashlib.sha256(t.pending[state][0].encode()).hexdigest()
    assert p['redirect_uri']==[t.REDIRECT]
    monkeypatch.setattr(t,'token_request',lambda data:dict(scope='user.info.basic'))
    with pytest.raises(HTTPException):t.callback(state,'code')
    assert state not in t.pending
    with pytest.raises(HTTPException):t.callback(state,'code')


def test_expired_state_no_network(monkeypatch):
    t.pending['expired']=('verifier',time.time()-1)
    monkeypatch.setattr(t,'token_request',lambda d:pytest.fail('network'))
    with pytest.raises(HTTPException):t.callback('expired','code')


def test_chunk_boundaries():
    assert t.chunk_plan(12454921) == (12454921, 1)
    for size in [1,1024,5*1024**2,64*1024**2+1,4*1024**3]:
        chunk,count=t.chunk_plan(size)
        final=size-chunk*(count-1)
        assert count>=1 and 0<final<=128*1024**2
        assert chunk*(count-1)+final==size
    with pytest.raises(HTTPException):t.chunk_plan(0)


def test_refresh_rotates_and_validates_identity(monkeypatch):
    ident='tt_'+'a'*32;saved=[]
    monkeypatch.setattr(t,'read_secret',lambda name: {'client_key':'k','client_secret':'s'} if name=='client' else {'open_id':'u','refresh_token':'old','expires_at':0})
    monkeypatch.setattr(t,'write_secret',lambda *a:saved.append(a))
    monkeypatch.setattr(t,'token_request',lambda d:dict(open_id='u',scope=','.join(t.SCOPES),access_token='access',refresh_token='new',expires_in=3600))
    assert t.token(ident)=='access'
    assert saved[-1][1]['refresh_token']=='new'
    monkeypatch.setattr(t,'token_request',lambda d:dict(open_id='other'))
    with pytest.raises(HTTPException):t.token(ident)
    assert len(saved)==1


def test_upload_status_not_published(monkeypatch):
    from ember_video import social
    row=dict(id='test-tiktok',platform='tiktok',channel_id='tt_'+'b'*32,upload_id='receipt',status='uploaded')
    with social.database() as db:social.save(db,row)
    monkeypatch.setattr(t,'api',lambda *a:dict(status='SEND_TO_USER_INBOX'))
    assert t.upload_status(row['id'])['status']=='awaiting_creator'
    monkeypatch.setattr(t,'api',lambda *a:dict(status='PUBLISH_COMPLETE',publicaly_available_post_id=['123']))
    assert t.upload_status(row['id'])['status']=='published'


def test_upload_receipt_chunks_and_untrusted_target(monkeypatch,tmp_path):
    from ember_video import social
    monkeypatch.setattr(t,'select_channel',lambda ident:dict(id=ident))
    row=dict(id='upload-fixture',platform='tiktok',channel_id='tt_'+'c'*32,status='publishing')
    with social.database() as db:social.save(db,row)
    video=tmp_path/'video.mp4';video.write_bytes(b'x'*(21*1024**2))
    calls=[]
    def put(url,**kwargs):
        with social.database() as db:assert social.load(db,row['id'])['upload_id']=='receipt'
        calls.append(kwargs)
        return type('Response',(),{'status_code':201})()
    monkeypatch.setattr(t.httpx,'put',put)
    monkeypatch.setattr(t,'api',lambda *a:dict(upload_url='https://upload.us.tiktokapis.com/video/',publish_id='receipt'))
    result=t.TikTokAdapter(row['channel_id']).publish(row,video,None)
    assert result['status']=='uploaded' and len(calls)==2
    assert calls[0]['headers']['Content-Range']==f'bytes 0-{10*1024**2-1}/{21*1024**2}'
    assert len(calls[1]['content'])==11*1024**2
    monkeypatch.setattr(t,'api',lambda *a:dict(upload_url='https://tiktokapis.com.attacker.test/video/',publish_id='bad'))
    with pytest.raises(HTTPException):t.TikTokAdapter(row['channel_id']).publish(row,video,None)
    assert len(calls)==2


def test_callback_identity_and_encrypted_storage(monkeypatch,tmp_path):
    monkeypatch.setattr(t,'HOME',tmp_path)
    monkeypatch.setattr(t,'channels',lambda:[])
    monkeypatch.setattr(t,'read_secret',lambda n:dict(client_key='test',client_secret='secret'))
    monkeypatch.setattr(t,'token_request',lambda data:dict(open_id='user',scope=','.join(t.SCOPES),access_token='a',refresh_token='r',expires_in=60))
    class R:
        is_success=True
        def json(self):return dict(error={'code':'ok'},data={'user':{'open_id':'user','display_name':'Example'}})
    monkeypatch.setattr(t.httpx,'get',lambda *a,**k:R())
    saved=[];monkeypatch.setattr(t,'write_secret',lambda *args:saved.append(args))
    t.pending['valid']=('verifier',time.time()+60)
    t.callback('valid','code')
    assert saved[0][0].startswith('token-tt_')
    assert 'access_token' not in (tmp_path/'tiktok-channels.json').read_text()
