import io,json,urllib.error
import pytest
from fastapi import HTTPException
from ember_video import youtube as y,audio_client as client

@pytest.mark.parametrize('reason,status,key',[
    ('videoNotFound',404,'youtube_comments_missing'),
    ('commentsDisabled',403,'youtube_comments_disabled'),
    ('quotaExceeded',429,'youtube_quota')])
def test_provider_reasons(monkeypatch,reason,status,key):
    class Response:
        is_success=False
        def json(self):return {'error':{'errors':[{'reason':reason}]}}
    monkeypatch.setattr(y,'token',lambda *a:'test')
    monkeypatch.setattr(y.requests,'request',lambda *a,**k:Response())
    with pytest.raises(HTTPException) as error:y.api('GET','commentThreads')
    assert error.value.status_code==status
    assert error.value.detail==y.t(key)

@pytest.mark.parametrize('payload,expected',[
    ({'detail':'translated local error'},'translated local error'),
    ({'detail':[{'input':'private text'}]},None)])
def test_connector_keeps_safe_error_detail(monkeypatch,payload,expected):
    def fail(*a,**k):raise urllib.error.HTTPError('http://local',409,'Conflict',{},io.BytesIO(json.dumps(payload).encode()))
    monkeypatch.setattr(client.urllib.request,'urlopen',fail)
    with pytest.raises(RuntimeError) as error:client.request('/test')
    assert str(error.value)==(expected or client.t('request_failed'))

def test_sync_unavailable_preserves_cache_and_replies(monkeypatch,tmp_path):
    from ember_video import social as s
    monkeypatch.setattr(s,'HOME',tmp_path)
    class Adapter:
        def comments(self,*args):raise HTTPException(404,s.t('youtube_comments_missing'))
    monkeypatch.setattr(s,'publication_adapter',lambda data:Adapter())
    with s.database() as db:
        s.save(db,dict(id='p',platform='youtube',remote_id='gone'))
        db.execute('INSERT INTO comments VALUES(?,?,?)',('p','c',json.dumps({'id':'c'})))
        db.execute('INSERT INTO replies VALUES(?,?,?,?)',('r','p','c',json.dumps({'status':'sent'})))
    result=s.sync_comments('p')
    assert result['sync']['status']=='unavailable'
    assert not result['sync']['complete']
    assert result['comments']==[{'id':'c'}]
    assert result['replies']==[{'status':'sent'}]
    with s.database() as db:s.save(db,dict(id='draft',platform='youtube'))
    monkeypatch.setattr(s,'publication_adapter',lambda data:pytest.fail('draft must not call provider'))
    assert s.sync_comments('draft')['sync']['status']=='not_published'
