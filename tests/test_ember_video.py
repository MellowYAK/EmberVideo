import asyncio,time
import pytest
from fastapi.testclient import TestClient
from ember_video import auth,gateway,panel

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(auth,'HOME',tmp_path)
    monkeypatch.setattr(gateway,'HOME',tmp_path)
    return tmp_path

def test_media_panel_never_controls_game(isolated):
    c=TestClient(panel.app)
    assert c.get('/',headers={'host':'evil.example'}).status_code==400
    assert c.post('/service/voice_service/start',json={}).status_code==403
    assert c.post('/service/game/start',json={},headers={'x-ember-request':'1'}).status_code==400
    assert c.post('/approve/test',json={'allow':True},headers={'x-ember-request':'1','origin':'https://evil.example'}).status_code==403

def test_jobs_deduplicate_and_download_expiry(isolated,monkeypatch):
    calls=[];jid='a'*24
    def request(path,data=None,**kw):
        if path=='/voices':return [dict(id='fixture',language='he')]
        if path=='/jobs':calls.append(data);return {'id':jid}
        if path.endswith('/audio'):return b'RIFFfixture'
        return {'status':'ready'}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    assert gateway.create_audio('fixture01','fixture','fixture','he')['job_id']==jid
    assert gateway.create_audio('fixture01','fixture','fixture','he')['reused']
    with pytest.raises(ValueError):gateway.create_audio('fixture01','changed','fixture','he')
    assert len(calls)==1
    assert 'audio_url' in gateway.get_audio_job(jid)
    c=TestClient(gateway.app);expires=int(time.time())+60
    assert c.get(f'/audio/{jid}?expires={expires}&signature=invalid').status_code==403
    assert c.get(f'/audio/{jid}?expires={expires}&signature={gateway.signature(jid,expires)}').content==b'RIFFfixture'

def test_unknown_voice_not_submitted(isolated,monkeypatch):
    monkeypatch.setattr(gateway.audio_client,'request',lambda *a,**k:[])
    with pytest.raises(ValueError):gateway.create_audio('fixture01','fixture','missing','ru')

def test_render_retry_preserves_project_identity(isolated,monkeypatch):
    calls=[]
    receipt=dict(id='a'*32,video_job_id='a'*32,project_id='b'*32,project_revision=2,status='queued')
    monkeypatch.setattr(gateway.audio_client,'request',lambda *args: calls.append(args) or receipt)
    first=gateway.media_request('render-fixture','/media/render',{'alignment_id':'c'*32})
    again=gateway.media_request('render-fixture','/media/render',{'alignment_id':'c'*32})
    assert again==dict(first,reused=True) and len(calls)==1

def test_ready_video_delivers_server_identity(isolated,monkeypatch):
    monkeypatch.setattr(gateway.audio_client,'request',lambda *args:dict(status='ready',kind='render',project_id='b'*32))
    result=gateway.get_video_job('a'*32)
    assert result['storage']=='ember' and result['video_job_id']=='a'*32
    assert result['project_id']=='b'*32 and 'is not a video_job_id' in result['workflow']
    assert 'approve_project_video' in result['workflow']

def test_oauth_approval_single_use_and_revocation(isolated):
    from types import SimpleNamespace
    from mcp.server.auth.provider import TokenError
    params=dict(redirect_uri='https://chatgpt.com/connector_platform_oauth_redirect',state='fixture',code_challenge='fixture',redirect_uri_provided_explicitly=True)
    with auth.db() as c:auth.put(c,'request','fixture',dict(client_id='client',params=params),time.time()+60)
    auth.approve('fixture',True)
    with pytest.raises(TokenError):auth.approve('fixture',True)
    with auth.db() as c:
        import urllib.parse
        url=auth.get(c,'approved','fixture')['url'];code=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)['code'][0]
    provider=auth.Provider();client=SimpleNamespace(client_id='client')
    authorization=asyncio.run(provider.load_authorization_code(client,code))
    tokens=asyncio.run(provider.exchange_authorization_code(client,authorization))
    access=asyncio.run(provider.load_access_token(tokens.access_token));assert access.resource==gateway.PUBLIC+'/mcp'
    with pytest.raises(TokenError):asyncio.run(provider.exchange_authorization_code(client,authorization))
    asyncio.run(provider.revoke_token(access))
    assert asyncio.run(provider.load_access_token(tokens.access_token)) is None

def test_mcp_rejects_unauthenticated(isolated):
    with TestClient(gateway.app) as c:
        assert c.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':'tools/list'}).status_code==401



def test_speech_guide_matches_parser_and_examples(monkeypatch):
    import json
    from pathlib import Path
    from scripts.speech_director import STYLES,parse
    monkeypatch.setattr(gateway.audio_client,'request',lambda *a,**k:{})
    guide=gateway.get_media_capabilities()['speech_guide']
    assert set(guide['supported_tags'])==set(STYLES)
    assert guide['pause_seconds']=={'min':0,'max':2}
    assert set(guide['examples'])=={'he','ru','en'}
    for language in ('he','ru'):
        catalog=json.loads((Path('app/locales')/(language+'.json')).read_text(encoding='utf-8'))
        for example in ('he','ru','en'):
            parsed=parse(catalog['server.video.example_'+example])
            assert parsed['marked'] and parsed['spans']
        for key in ('writing','pronunciation','acting_limits'):
            assert catalog['server.video.'+key]
    assert '[fearful]' in guide['limitations']
    assert 'speech_guide' in gateway.t('instructions')
    assert 'speech_guide' in gateway.t('create')


def test_delivery_override_preserves_saved_voice(isolated,monkeypatch):
    calls=[]
    def request(path,data=None,**kw):
        if path=='/voices':return [{'id':'fixture'}]
        if path=='/processing':return {'global':{},'voices':{'fixture':{'speed':1.05,'quality':'quality','hebrew_frontend':'phonikud'}}}
        calls.append(data);return {'id':'b'*24}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    gateway.create_audio('delivery01','fixture','fixture','he',delivery_settings={'auto_pause_scale':0,'expression':.2})
    assert calls[0]['speed']==1.05 and calls[0]['hebrew_frontend']=='phonikud'
    assert calls[0]['auto_pause_scale']==0 and calls[0]['expression']==.2
    assert calls[0]['use_saved'] is False
