import pytest
from fastapi import HTTPException
from ember_video import buffer_social as b, social

CHANNEL = 'bf_'+'a'*24

@pytest.fixture(autouse=True)
def isolated_ledger(monkeypatch,tmp_path):
    monkeypatch.setattr(social,'HOME',tmp_path/'ledger')

def post(**kw):
    return dict(id='receipt',channelId=CHANNEL[3:],status='sending',schedulingType='automatic',externalLink='',**kw)

def test_confirmation_requires_public_link():
    p=post()
    assert b.normalized(p,CHANNEL)['status']=='uploaded'
    p['status']='sent'
    assert b.normalized(p,CHANNEL)['status']=='uploaded'
    p['externalLink']='https://www.tiktok.com/@example/video/1'
    assert b.normalized(p,CHANNEL)['status']=='published'
    p['schedulingType']='notification'
    assert b.normalized(p,CHANNEL)['status']=='awaiting_creator'
    with pytest.raises(HTTPException): b.normalized(p,'bf_'+'b'*24)

def test_schedule_and_immediate_are_distinct(monkeypatch):
    monkeypatch.setattr(b,'preflight',lambda *a:None)
    monkeypatch.setattr(b,'select_channel',lambda ident:dict(id=ident))
    monkeypatch.setattr(b,'channels',lambda **kw:[dict(id=CHANNEL)])
    monkeypatch.setattr(b,'video_url',lambda ident:'https://example.test/video.mp4')
    draft=dict(id='scheduled-fixture',channel_id=CHANNEL,title='Test',privacy='public',
               publish_at='2030-07-01T15:00:00',timezone='Asia/Jerusalem')
    with social.database() as db:social.save(db,draft)
    adapter=b.BufferAdapter(CHANNEL)
    body=adapter.prepare(draft,None)
    assert body['mode']=='customScheduled' and body['dueAt']=='2030-07-01T12:00:00Z'
    receipt=dict(post(),status='scheduled',dueAt=body['dueAt'])
    monkeypatch.setattr(b,'request',lambda *args:dict(createPost=dict(post=receipt)))
    assert adapter.publish(draft,None,None)['status']=='scheduled'
    body=adapter.prepare(dict(draft,publish_at=None),None)
    assert body['mode']=='shareNow' and 'dueAt' not in body
    receipt['status']='error'
    assert b.normalized(receipt,CHANNEL)['status']=='failed'

def test_buffer_schedule_draft_validation(monkeypatch,tmp_path):
    from ember_video import projects
    pid='a'*32;jid='b'*32
    monkeypatch.setattr(projects,'approved_video',lambda _:dict(video_job_id=jid))
    monkeypatch.setattr(social,'project_path',lambda _:tmp_path/'spec.json')
    monkeypatch.setattr(social,'item',lambda *args:tmp_path)
    monkeypatch.setattr(social,'state',lambda _:dict(status='ready',kind='render'))
    (tmp_path/'spec.json').write_text('{"project":{"id":"'+pid+'"}}')
    body=social.Draft(project_id=pid,video_job_id=jid,platform='tiktok',channel_id=CHANNEL,
                     title='Test',privacy='public',publish_at='2030-01-01T15:00:00')
    social.validate_draft(body)
    assert body.publish_at=='2030-01-01T13:00:00Z' and body.privacy=='public'
    body.channel_id='tt_'+'c'*32
    with pytest.raises(HTTPException):social.validate_draft(body)
    body.platform='youtube';body.channel_id=''
    social.validate_draft(body)
    assert body.privacy=='private'

def test_schedule_discovery_per_channel(monkeypatch):
    from ember_video import youtube,tiktok
    monkeypatch.setattr(youtube,'status',lambda:dict(connected=False,channels=[]))
    monkeypatch.setattr(tiktok,'status',lambda:dict(connected=True,channels=[dict(id='tt_'+'c'*32)]))
    monkeypatch.setattr(b,'channels',lambda:[dict(id=CHANNEL,provider='buffer')])
    row=next(r for r in social.connections() if r['platform']=='tiktok')
    assert row['can_schedule'] and row['can_publish']
    assert [c['can_schedule'] for c in row['channels']]==[False,True]

def test_requested_publish_and_durable_receipt(monkeypatch):
    monkeypatch.setattr(b,'preflight',lambda *a:None)
    monkeypatch.setattr(b,'select_channel',lambda ident:dict(id=ident))
    monkeypatch.setattr(b,'channels',lambda **kw:[dict(id=CHANNEL)])
    monkeypatch.setattr(b,'video_url',lambda ident:'https://example.test/video.mp4')
    draft=dict(id='buffer-fixture',channel_id=CHANNEL,title='Example',description='',privacy='public',video_job_id='video',contains_synthetic_media=True)
    with social.database() as db: social.save(db,draft)
    def request(query,variables):
        body=variables['input']
        assert body['channelId']==CHANNEL[3:]
        assert body['mode']=='shareNow' and body['schedulingType']=='automatic'
        assert body['metadata']['tiktok']['isAiGenerated'] is True
        assert body['needsApproval'] is False
        return dict(createPost=dict(post=post()))
    monkeypatch.setattr(b,'request',request)
    assert b.BufferAdapter(CHANNEL).publish(draft,None,None)['status']=='uploaded'
    with social.database() as db: assert social.load(db,draft['id'])['buffer_post_id']=='receipt'
    for change in ({'privacy':'private'},{'publish_at':'tomorrow'},{'description':'a'*2201}):
        with pytest.raises(HTTPException): b.BufferAdapter(CHANNEL).publish(dict(draft,**change),None,None)

def test_status_dispatch_and_no_resubmission(monkeypatch):
    row=dict(id='buffer-status',platform='tiktok',channel_id=CHANNEL,provider='buffer',buffer_post_id='receipt',status='uploaded')
    with social.database() as db: social.save(db,row)
    monkeypatch.setattr(b,'request',lambda *a:dict(post=dict(post(),status='sent',externalLink='https://www.tiktok.com/@example/video/1')))
    from ember_video import tiktok
    assert tiktok.upload_status(row['id'])['status']=='published'
    assert social.publish(row['id'])['status']=='published'

def test_public_media_range_head_and_scope(tmp_path,monkeypatch):
    from ember_video import gateway,media
    from fastapi.testclient import TestClient
    ident='d'*32
    row=dict(id=ident,provider='buffer',status='scheduled',video_job_id='e'*32)
    with social.database() as db: social.save(db,row)
    (tmp_path/'output.mp4').write_bytes(b'0123456789')
    monkeypatch.setattr(media,'item',lambda *a:tmp_path)
    signature=gateway.media_signature(ident,'buffer',0)
    url=f'/buffer-media/{ident}/video.mp4?signature={signature}'
    client=TestClient(gateway.app)
    assert client.head(url).headers['content-length']=='10'
    response=client.get(url,headers={'Range':'bytes=2-5'})
    assert response.status_code==206 and response.content==b'2345'
    assert client.get(url+'bad').status_code==403
    row['provider']='other'
    with social.database() as db: social.save(db,row)
    assert client.get(url).status_code==404

def test_preflight_checks_actual_bytes(monkeypatch,tmp_path):
    import httpx
    path=tmp_path/'video.mp4';path.write_bytes(b'video')
    class Stream:
        def __enter__(self):return self.response
        def __exit__(self,*a):pass
    stream=Stream()
    monkeypatch.setattr(b.httpx,'stream',lambda *a,**kw:stream)
    for code,content,headers,valid in [
        (206,b'video',{'content-range':'bytes 0-4/5','content-type':'video/mp4'},True),
        (502,b'bad',{},False),
        (206,b'other',{'content-range':'bytes 0-4/5','content-type':'video/mp4'},False)]:
        stream.response=httpx.Response(code,content=content,headers=headers)
        if valid:b.preflight('https://example.test/video',path)
        else:
            with pytest.raises(HTTPException):b.preflight('https://example.test/video',path)

def test_preflight_failure_keeps_draft_but_ambiguous_send_blocks_retry(monkeypatch):
    row=dict(id='not-submitted',platform='tiktok',channel_id=CHANNEL,status='draft',video_job_id='e'*32,include_captions=False)
    class Adapter:
        def publish(self,*a):raise social.NotSubmitted(503,'fixture')
    monkeypatch.setattr(social,'publication_adapter',lambda data:Adapter())
    with social.database() as db:social.save(db,row)
    with pytest.raises(HTTPException):social.publish(row['id'])
    with social.database() as db:assert social.load(db,row['id'])['status']=='draft'
    def uncertain(*a):raise TimeoutError()
    monkeypatch.setattr(Adapter,'publish',uncertain)
    with pytest.raises(HTTPException):social.publish(row['id'])
    with social.database() as db:assert social.load(db,row['id'])['status']=='unknown'
    with pytest.raises(HTTPException) as exc:social.publish(row['id'])
    assert exc.value.status_code==409

def test_gateway_recovery_only_for_missing_process(monkeypatch):
    from ember_video import relay
    import local_services
    calls=[]
    monkeypatch.setattr(local_services,'process',lambda name:None)
    monkeypatch.setattr(local_services,'control',lambda *args:calls.append(args))
    assert relay.recover_gateway(False,1)==2 and not calls
    assert relay.recover_gateway(False,2)==0
    assert calls==[('video_gateway','start')]
    monkeypatch.setattr(local_services,'process',lambda name:object())
    relay.recover_gateway(False,2)
    assert len(calls)==1
    assert relay.recover_gateway(True,2)==0

def test_video_url_does_not_import_mcp_gateway(monkeypatch,tmp_path):
    import builtins,hashlib,hmac
    from ember_video import media_signing
    monkeypatch.setattr(media_signing,'HOME',tmp_path)
    key=b'x'*32;(tmp_path/'downloads.key').write_bytes(key)
    original=builtins.__import__
    def guarded(name,*args,**kwargs):
        if 'gateway' in name or name=='mcp' or name.startswith('mcp.'):
            raise ModuleNotFoundError(name)
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    ident='a'*32
    expected=hmac.new(key,f'media:{ident}:buffer:0'.encode(),hashlib.sha256).hexdigest()
    assert b.video_url(ident).endswith('signature='+expected)

def test_mcp_publish_keeps_gateway_event_loop_available(monkeypatch):
    import asyncio,threading
    from ember_video import gateway
    async def scenario():
        loop=asyncio.get_running_loop()
        callback=asyncio.Event()
        def publish_request(*args,**kwargs):
            assert kwargs['timeout']==180
            # Simulate media retrieval requiring the gateway event loop.
            future=asyncio.run_coroutine_threadsafe(callback.wait(),loop)
            future.result(timeout=2)
            return {'status':'uploaded'}
        monkeypatch.setattr(gateway.audio_client,'request',publish_request)
        task=asyncio.create_task(gateway.publish_social_video('a'*32))
        await asyncio.sleep(.02)
        callback.set()
        assert (await task)['status']=='uploaded'
    asyncio.run(scenario())

def test_direct_inbox_requires_opt_in(monkeypatch):
    from fastapi import HTTPException
    import pytest
    from ember_video import social,tiktok
    destination='tt_'+'a'*32
    draft=social.Draft(project_id='a'*32,channel_id=destination,platform='tiktok',title='fixture')
    with pytest.raises(HTTPException):social.pin_channel(draft)
    monkeypatch.setattr(tiktok,'select_channel',lambda ident:{'id':ident})
    draft.tiktok_delivery='inbox'
    social.pin_channel(draft)
    assert draft.channel_id==destination
    draft.publish_at='2027-01-01T12:00:00Z'
    with pytest.raises(HTTPException):social.pin_channel(draft)
