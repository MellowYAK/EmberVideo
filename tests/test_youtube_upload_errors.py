import httpx
import pytest
from ember_video import youtube as y
from ember_video.social import NotSubmitted


@pytest.mark.parametrize('reason,key', [
    ('uploadLimitExceeded','youtube_upload_limit'),
    ('quotaExceeded','youtube_quota'),
    ('invalidTags','youtube_upload_metadata'),
    ('forbidden','youtube_upload_rejected'),
])
def test_init_rejection_is_not_an_unknown_upload(monkeypatch,tmp_path,reason,key):
    video=tmp_path/'output.mp4'; video.write_bytes(b'fixture')
    monkeypatch.setattr(y.YouTubeAdapter,'token',lambda self:'fixture')
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:httpx.Response(400,
        json={'error':{'errors':[{'reason':reason}]}}, request=httpx.Request('POST','https://example.test')))
    monkeypatch.setattr(y.requests,'put',lambda *a,**k:pytest.fail('must not upload'))
    with pytest.raises(NotSubmitted) as exc:
        y.YouTubeAdapter().publish(dict(title='test',description='',tags=[],language='ru',privacy='private'),video,None)
    assert exc.value.detail==y.t(key)


def test_transfer_failure_remains_ambiguous(monkeypatch,tmp_path):
    video=tmp_path/'output.mp4'; video.write_bytes(b'fixture')
    monkeypatch.setattr(y.YouTubeAdapter,'token',lambda self:'fixture')
    monkeypatch.setattr(y.requests,'post',lambda *a,**k:httpx.Response(200,
        headers={'Location':'https://www.googleapis.com/upload/session'}, request=httpx.Request('POST','https://example.test')))
    def fail(*a,**k):raise httpx.ReadTimeout('fixture')
    monkeypatch.setattr(y.requests,'put',fail)
    with pytest.raises(httpx.ReadTimeout):
        y.YouTubeAdapter().publish(dict(title='test',description='',tags=[],language='ru',privacy='private'),video,None)
