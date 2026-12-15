import json
import time
import pytest
from fastapi import HTTPException
from ember_video import youtube as y, social

A = 'UC' + 'a' * 22
B = 'UC' + 'b' * 22


@pytest.fixture
def accounts(monkeypatch, tmp_path):
    monkeypatch.setattr(y, 'HOME', tmp_path)
    monkeypatch.setattr(social, 'HOME', tmp_path)
    monkeypatch.setattr(social, 'ADAPTERS', {})
    (tmp_path/'youtube-channel.json').write_text(json.dumps(dict(id=A,title='Old',handle='@old')))
    (tmp_path/'youtube-token.dpapi').touch()
    secrets = {'token': dict(access_token='old-access',refresh_token='old-refresh',expires_at=time.time()+600),
               'client': {'installed': {'client_id':'client','client_secret':'secret'}}}
    monkeypatch.setattr(y,'read_secret',lambda name:dict(secrets[name]))
    def write(name,value):
        secrets[name]=value
        y.secret_file(name).touch()
    monkeypatch.setattr(y,'write_secret',write)
    return secrets


def authorize(monkeypatch, expected=B, returned=B):
    class Response:
        is_success=True
        def __init__(self,data):self.data=data
        def json(self):return self.data
    y.pending['flow']=('verifier',time.time()+60,expected)
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:Response(dict(scope=y.SCOPE,refresh_token='new-refresh',access_token='new-access')))
    monkeypatch.setattr(y.requests,'get',lambda *a,**k:Response({'items':[dict(id=returned,snippet=dict(title='New',customUrl='@new'))]}))
    return y.callback('flow','code')


def test_add_and_reconnect_preserve_legacy_credentials(monkeypatch,accounts):
    original=dict(accounts['token'])
    authorize(monkeypatch)
    assert accounts['token']==original
    assert y.token(A)=='old-access' and y.token(B)=='new-access'
    assert {row['id'] for row in y.status()['channels']}=={A,B}
    assert y.status()['channel']['id']==A
    authorize(monkeypatch)
    assert len(y.channels())==2
    with pytest.raises(HTTPException):y.select_channel()
    assert y.select_channel(B)['id']==B


def test_wrong_account_never_replaces_existing(monkeypatch,accounts):
    with pytest.raises(HTTPException) as error:authorize(monkeypatch,returned=A)
    assert error.value.status_code==409
    assert 'token-'+B not in accounts
    assert y.token(A)=='old-access'


def test_adapter_binding_and_draft_selection(monkeypatch,accounts):
    authorize(monkeypatch)
    draft=social.Draft(project_id='a'*32,platform='youtube',title='test')
    with pytest.raises(HTTPException):social.pin_channel(draft)
    draft.channel_id=B;social.pin_channel(draft)
    assert draft.channel_id==B
    assert social.publication_adapter(dict(platform='youtube')).channel_id==A
    assert social.publication_adapter(dict(platform='youtube',channel_id=B)).channel_id==B
    calls=[]
    monkeypatch.setattr(y,'api',lambda *a,**k:(calls.append(k) or {'items':[]}))
    old=y.adapter(A);new=y.adapter(B)
    old.comments('one');new.reply('two','text');old.reply('three','text')
    assert [call['channel_id'] for call in calls]==[A,B,A]


def test_management_requires_selection_and_checks_ownership(monkeypatch,accounts):
    authorize(monkeypatch)
    calls=[]
    def api(*a,**k):
        calls.append(k)
        return {'items':[dict(id='abcdefghijk',snippet=dict(channelId=A))]}
    monkeypatch.setattr(y,'api',api)
    with pytest.raises(HTTPException):y.get_channel_video('abcdefghijk')
    assert calls==[]
    with pytest.raises(HTTPException):y.get_channel_video('abcdefghijk',B)
    assert calls[-1]['channel_id']==B
    assert y.get_channel_video('abcdefghijk',A)['id']=='abcdefghijk'


def test_refresh_writes_only_selected_secret(monkeypatch,accounts):
    authorize(monkeypatch)
    accounts['token-'+B]['expires_at']=0
    original=dict(accounts['token'])
    assert y.token(B)=='new-access'
    assert accounts['token']==original
    assert accounts['token-'+B]['expires_at']>time.time()


def test_upload_and_captions_use_pinned_channel(monkeypatch,accounts,tmp_path):
    authorize(monkeypatch)
    path=tmp_path/'synthetic.mp4';path.write_bytes(b'fixture')
    subtitle=tmp_path/'synthetic.srt';subtitle.write_text('fixture')
    headers=[]
    class Response:
        is_success=True
        headers={'Location':'https://www.googleapis.com/upload/fixture'}
        def raise_for_status(self):pass
        def json(self):return {'id':'abcdefghijk'}
    def request(*args,**kwargs):
        headers.append(kwargs['headers']['Authorization'])
        return Response()
    monkeypatch.setattr(y.requests,'post',request)
    monkeypatch.setattr(y.requests,'put',request)
    result=y.adapter(B).publish(dict(title='fixture',description='',tags=[],language='ru',privacy='private'),path,subtitle)
    assert result['caption_status']=='uploaded'
    assert headers==['Bearer new-access']*3


def test_unauthorized_read_refreshes_only_rejected_account(monkeypatch,accounts):
    from types import SimpleNamespace
    authorize(monkeypatch)
    calls=[]
    def request(*a,**kw):
        calls.append(kw['headers']['Authorization'])
        return SimpleNamespace(status_code=401 if len(calls)==1 else 200,is_success=len(calls)>1,json=lambda:{'items':[]})
    monkeypatch.setattr(y.requests,'request',request)
    assert y.api('GET','commentThreads',channel_id=B)=={'items':[]}
    assert len(calls)==2 and accounts['token']['access_token']=='old-access'


def test_unauthorized_write_is_not_replayed(monkeypatch,accounts):
    from types import SimpleNamespace
    calls=[]
    def request(*a,**kw):
        calls.append(kw)
        return SimpleNamespace(status_code=401,is_success=False,json=lambda:{})
    monkeypatch.setattr(y.requests,'request',request)
    with pytest.raises(HTTPException):y.api('POST','comments',channel_id=A,data={})
    assert len(calls)==1
