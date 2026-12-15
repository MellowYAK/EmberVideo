import pytest
from fastapi import HTTPException
from ember_video import youtube as y, social


def test_israel_schedule_conversion_and_invalid_times():
    assert y.normalize_schedule('2030-07-01T15:00:00') == '2030-07-01T12:00:00Z'
    assert y.normalize_schedule('2030-01-01T15:00:00') == '2030-01-01T13:00:00Z'
    for value in ('2020-01-01T15:00','bad','2026-10-25T01:30:00','2030-03-29T02:30:00'):
        with pytest.raises(HTTPException): y.normalize_schedule(value)


def setup_remote(monkeypatch,tmp_path,channel='ours'):
    monkeypatch.setattr(social,'HOME',tmp_path)
    monkeypatch.setattr(y,'status',lambda:{'channel':{'id':'ours'}})
    remote={'id':'abcdefghijk','snippet':{'channelId':channel,'title':'old','description':'keep','categoryId':'22','tags':['keep'],'defaultLanguage':'ru'},'status':{'privacyStatus':'private','license':'youtube','embeddable':False,'publishAt':'2030-01-01T13:00:00Z'}}
    calls=[]
    def api(method,resource,**kw):
        calls.append((method,kw))
        if method=='PUT':
            for key,value in kw['data'].items():
                if key=='snippet':remote[key].update(value)
                else:remote[key]=value
        return {'items':[remote]}
    monkeypatch.setattr(y,'api',api)
    return remote,calls


def test_edit_preserves_fields_and_cancel(monkeypatch,tmp_path):
    remote,calls=setup_remote(monkeypatch,tmp_path)
    y.edit_channel_video('abcdefghijk',y.VideoEdit(title='new'))
    sent=[c[1]['data'] for c in calls if c[0]=='PUT'][0]
    assert sent['snippet']['description']=='keep' and 'status' not in sent
    y.edit_channel_video('abcdefghijk',y.VideoEdit(cancel_schedule=True))
    assert 'publishAt' not in remote['status']
    assert remote['status']['privacyStatus']=='private' and remote['status']['embeddable'] is False


def test_schedule_future_and_block_public(monkeypatch,tmp_path):
    remote,calls=setup_remote(monkeypatch,tmp_path)
    result=y.edit_channel_video('abcdefghijk',y.VideoEdit(publish_at='2030-07-01T15:00'))
    assert result['status']['publishAt']=='2030-07-01T12:00:00Z'
    remote['status']['privacyStatus']='public'
    with pytest.raises(HTTPException):y.edit_channel_video('abcdefghijk',y.VideoEdit(publish_at='2030-07-01T15:00'))


def test_delete_ownership_and_confirmation(monkeypatch,tmp_path):
    remote,calls=setup_remote(monkeypatch,tmp_path,channel='other')
    with pytest.raises(HTTPException):y.delete_channel_video('abcdefghijk',y.DeleteVideo(confirm_video_id='abcdefghijk'))
    remote['snippet']['channelId']='ours'
    with pytest.raises(HTTPException):y.delete_channel_video('abcdefghijk',y.DeleteVideo(confirm_video_id='wrong'))
    assert not any(c[0]=='DELETE' for c in calls)
    assert y.delete_channel_video('abcdefghijk',y.DeleteVideo(confirm_video_id='abcdefghijk'))['status']=='deleted'


def test_missing_source_is_explicit(monkeypatch,tmp_path):
    setup_remote(monkeypatch,tmp_path)
    with pytest.raises(HTTPException) as ex:y.video_source('abcdefghijk')
    assert ex.value.status_code==404


def test_api_delete_204(monkeypatch):
    class Response:
        is_success=True
        status_code=204
        def json(self):pytest.fail('empty body')
    monkeypatch.setattr(y,'token',lambda:'fake')
    monkeypatch.setattr(y.requests,'request',lambda *a,**k:Response())
    assert y.api('DELETE','videos')=={}


def test_scheduled_publish_is_idempotent(monkeypatch,tmp_path):
    monkeypatch.setattr(social,'HOME',tmp_path)
    class Fake:
        calls=0
        def publish(self,draft,*args):
            self.calls+=1
            assert draft['publish_at']=='2030-07-01T12:00:00Z'
            return {'remote_id':'abcdefghijk'}
    fake=Fake()
    monkeypatch.setattr(social,'ADAPTERS',{'youtube':fake})
    data=dict(id='a'*32,platform='youtube',status='draft',video_job_id='b'*32,include_captions=False,publish_at='2030-07-01T12:00:00Z')
    with social.database() as db:social.save(db,data)
    assert social.publish(data['id'])['status']=='scheduled'
    assert social.publish(data['id'])['status']=='scheduled'
    assert fake.calls==1


@pytest.mark.parametrize('disclosure',[None,True,False])
def test_new_upload_sends_native_schedule(monkeypatch,tmp_path,disclosure):
    path=tmp_path/'video.mp4';path.write_bytes(b'synthetic')
    sent=[]
    class Response:
        is_success=True
        status_code=200
        headers={'Location':'https://www.googleapis.com/upload/example'}
        def raise_for_status(self):pass
        def json(self):return {'id':'abcdefghijk'}
    monkeypatch.setattr(y,'token',lambda:'fake')
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:(sent.append(k['json']) or Response()))
    monkeypatch.setattr(y.requests,'put',lambda *a,**k:Response())
    y.YouTubeAdapter().publish(dict(title='test',description='',tags=[],language='ru',privacy='public',publish_at='2030-07-01T15:00',timezone='Asia/Jerusalem',contains_synthetic_media=disclosure),path,None)
    expected={'privacyStatus':'private','publishAt':'2030-07-01T12:00:00Z'}
    if disclosure is not None:expected['containsSyntheticMedia']=disclosure
    assert sent[0]['status']==expected


def test_disclosure_preserves_schedule_and_reschedule_preserves_disclosure(monkeypatch,tmp_path):
    remote,calls=setup_remote(monkeypatch,tmp_path)
    y.edit_channel_video('abcdefghijk',y.VideoEdit(contains_synthetic_media=True))
    assert remote['status']['containsSyntheticMedia'] is True
    assert remote['status']['publishAt']=='2030-01-01T13:00:00Z'
    assert remote['status']['embeddable'] is False
    y.edit_channel_video('abcdefghijk',y.VideoEdit(publish_at='2030-01-02T16:00'))
    assert remote['status']['publishAt']=='2030-01-02T14:00:00Z'
    assert remote['status']['containsSyntheticMedia'] is True
    y.edit_channel_video('abcdefghijk',y.VideoEdit(contains_synthetic_media=False,cancel_schedule=True))
    assert remote['status']['containsSyntheticMedia'] is False
    assert 'publishAt' not in remote['status']


def test_gateway_starts_after_registering_management_tools():
    import ast
    from pathlib import Path
    source=Path('ember_video/gateway.py').read_text()
    tree=ast.parse(source)
    main=next(n for n in tree.body if isinstance(n,ast.If) and '__name__' in ast.unparse(n.test))
    functions=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    assert main.lineno>max(n.lineno for n in functions)
