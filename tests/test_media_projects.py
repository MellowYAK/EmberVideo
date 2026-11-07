import uuid
from fastapi.testclient import TestClient
from ember_video import projects
from ember_video.voice_server import app

def test_project_persistence_conflict_and_boundaries(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, 'STORE', tmp_path)
    client = TestClient(app)
    headers = {'x-ember-request':'1'}
    data = {'title':'QA', 'scenes':[{'id':uuid.uuid4().hex,'title':'Opening','script':'Hello'}]}
    assert client.post('/projects',json=data).status_code == 403
    response = client.post('/projects',json=data,headers=headers)
    assert response.status_code == 200
    saved = response.json()
    assert client.get('/projects').json() == [saved]
    pid = saved.pop('id')
    saved['scenes'][0]['image_prompt'] = 'A quiet room'
    assert client.post('/projects/'+pid,json=saved,headers=headers).json()['revision'] == 2
    assert client.post('/projects/'+pid,json=saved,headers=headers).status_code == 409
    saved['revision']=2
    saved['scenes'] *= 2
    assert client.post('/projects/'+pid,json=saved,headers=headers).status_code == 400
    assert len(client.get('/projects').json()[0]['scenes']) == 1
    assert client.post('/projects/invalid',json=data,headers=headers).status_code == 404
    assert client.post('/projects',json=dict(data,scenes=[dict(data['scenes'][0],duration=0)]),headers=headers).status_code == 400
