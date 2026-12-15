import json
from fastapi.testclient import TestClient
from ember_video import voice_server as server

def test_cancel_requires_boundary_and_is_idempotent(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'HOME',tmp_path)
    folder=tmp_path/'jobs'/('a'*24);folder.mkdir(parents=True)
    (folder/'status.json').write_text(json.dumps({'id':folder.name,'status':'running'}))
    client=TestClient(server.app);url='/jobs/'+folder.name+'/cancel'
    assert client.post(url).status_code==403
    for _ in range(2):assert client.post(url,headers={'x-ember-request':'1'}).json()['status']=='cancelling'
    assert client.get('/jobs/'+folder.name).json()['status']=='cancelling'
    (folder/'status.json').write_text(json.dumps({'id':folder.name,'status':'ready'}))
    assert client.post(url,headers={'x-ember-request':'1'}).json()['status']=='ready'

def test_cancelled_queued_job_never_enters_inference(tmp_path,monkeypatch):
    (tmp_path/'cancel.request').touch()
    (tmp_path/'output.wav').write_bytes(b'partial')
    def unexpected(*args):raise AssertionError('inference must not run')
    monkeypatch.setattr(server,'run_inference',unexpected)
    server.execute(tmp_path,{})
    assert json.loads((tmp_path/'status.json').read_text(encoding='utf-8'))['status']=='cancelled'
    assert not (tmp_path/'output.wav').exists()

def test_progress_cancellation_propagates(tmp_path,monkeypatch):
    def run(spec,folder,progress):
        (folder/'cancel.request').touch()
        progress(stage='synthesizing')
    monkeypatch.setattr(server.engine,'run',run)
    import pytest
    with pytest.raises(RuntimeError,match='job_cancelled'):server.infer({},tmp_path)


def test_completion_preserves_worker_progress(tmp_path,monkeypatch):
    def run(spec,folder):
        server.write_status(folder,{'status':'running','stage':'synthesizing','completed':2,'total':3})
        return {'audio':'output.wav','duration':5}
    monkeypatch.setattr(server,'run_inference',run)
    server.execute(tmp_path,{})
    result=server.job.__globals__['read_json'](tmp_path/'status.json')
    assert result['status']=='ready' and result['stage']=='finishing'
    assert result['completed']==3 and result['fraction']==1
