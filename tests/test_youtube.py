import time
import pytest
from fastapi import HTTPException
from ember_video import youtube as y


class Response:
    is_success=True
    def __init__(self, data):self.data=data
    def json(self):return self.data


def test_callback_state_rejected_without_network(monkeypatch):
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:pytest.fail('network'))
    y.pending.clear()
    with pytest.raises(HTTPException):y.callback('invalid','code')


def test_callback_rejects_wrong_channel_and_does_not_save(monkeypatch):
    y.pending['test']=('verifier',time.time()+60,'UC'+'a'*22)
    monkeypatch.setattr(y,'read_secret',lambda name:{'installed':{'client_id':'client','client_secret':'secret'}})
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:Response({'scope':y.SCOPE,'refresh_token':'r','access_token':'a'}))
    monkeypatch.setattr(y.requests,'get',lambda *a,**k:Response({'items':[{'id':'wrong' if k['params'].get('mine') else 'correct','snippet':{'title':'test'}}]}))
    monkeypatch.setattr(y,'write_secret',lambda *a:pytest.fail('must not save'))
    with pytest.raises(HTTPException) as error:y.callback('test','code')
    assert error.value.status_code==409
    assert 'test' not in y.pending


def test_callback_verified_channel_saved(monkeypatch,tmp_path):
    monkeypatch.setattr(y,'HOME',tmp_path)
    y.pending['test']=('verifier',time.time()+60,'UC'+'a'*22)
    monkeypatch.setattr(y,'read_secret',lambda name:{'installed':{'client_id':'client','client_secret':'secret'}})
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:Response({'scope':y.SCOPE,'refresh_token':'r','access_token':'a'}))
    monkeypatch.setattr(y.requests,'get',lambda *a,**k:Response({'items':[{'id':'UC'+'a'*22,'snippet':{'title':'TeleRus'}}]}))
    saved=[]
    monkeypatch.setattr(y,'write_secret',lambda *a:saved.append(a))
    y.callback('test','code')
    assert saved[0][0]=='token-UC'+'a'*22
    assert (tmp_path/'youtube-channels.json').exists()


def test_connect_uses_pkce_expiring_state(monkeypatch,tmp_path):
    monkeypatch.setattr(y,'HOME',tmp_path)
    (tmp_path/'youtube-client.dpapi').touch()
    monkeypatch.setattr(y,'read_secret',lambda name:{'installed':{'client_id':'client'}})
    from urllib.parse import urlparse,parse_qs
    params=parse_qs(urlparse(y.connect()['url']).query)
    assert params['code_challenge_method']==['S256']
    assert params['redirect_uri']==[y.REDIRECT]
    assert params['scope']==[y.SCOPE]
    assert params['state'][0] in y.pending


def test_comment_pagination_and_reply(monkeypatch):
    calls=[]
    def request(method,resource,**kwargs):
        calls.append((method,resource,kwargs))
        return {'items':[{'snippet':{'topLevelComment':{'id':'c','snippet':{'textDisplay':'text','authorDisplayName':'name','publishedAt':'date'}}}}], 'nextPageToken':'next'}
    monkeypatch.setattr(y,'api',request)
    result=y.YouTubeAdapter().comments('video','previous')
    assert result['cursor']=='next' and result['comments'][0]['id']=='c'
    assert calls[0][2]['params']['pageToken']=='previous'
    y.YouTubeAdapter().reply('c','reply')
    assert calls[-1][2]['data']['snippet']['parentId']=='c'
