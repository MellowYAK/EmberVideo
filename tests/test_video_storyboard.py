import io
import json
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from ember_video import media, projects
from ember_video.voice_server import app

@pytest.fixture
def studio(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(media.pool,'submit',lambda *args:None)
    return TestClient(app),{'x-ember-request':'1'}

def fixture_project(client,headers):
    image=io.BytesIO();Image.new('RGB',(32,24),'red').save(image,format='PNG')
    response=client.post('/media/assets',headers=headers,files={'file':('fixture.png',image.getvalue(),'image/png')})
    assert response.status_code==200
    ident=response.json()['id']
    body=dict(title='fixture',scenes=[dict(id='a'*32,title='fixture',image_id=ident,duration=1)])
    return client.post('/projects',headers=headers,json=body).json()

def test_image_project_snapshot_and_conflict(studio):
    client,headers=studio
    project=fixture_project(client,headers)
    assert client.get('/media/assets').json()[0]['width']==32
    assert client.post('/media/align',headers=headers,json=dict(project_id=project['id'],revision=0)).status_code==409
    response=client.post('/media/align',headers=headers,json=dict(project_id=project['id'],revision=1))
    assert response.status_code==200
    folder=media.item('jobs',response.json()['id'])
    assert json.loads((folder/'spec.json').read_text())['project']==project
    assert client.post('/media/assets',files={'file':('x.png',b'bad')}).status_code==403
    assert client.post('/media/assets',headers=headers,files={'file':('x.svg',b'<svg/>')}).status_code==400

def test_word_edit_rejects_overlaps_and_render_snapshot(studio):
    client,headers=studio
    ident='b'*32;folder=media.item('jobs',ident)
    media.write(folder/'status.json',dict(id=ident,status='ready',kind='align'))
    media.write(folder/'alignment.json',dict(revision=1,words=[],duration=2))
    media.write(folder/'spec.json',dict(project=fixture_project(client,headers)))
    words=[dict(text='fixture',start=.2,end=.7)]
    endpoint='/media/jobs/'+ident+'/words'
    assert client.post(endpoint,headers=headers,json=dict(revision=0,words=words)).status_code==409
    assert client.post(endpoint,headers=headers,json=dict(revision=1,words=words*2)).status_code==400
    assert client.post(endpoint,headers=headers,json=dict(revision=1,words=words)).json()['revision']==2
    rendered=client.post('/media/render',headers=headers,json=dict(alignment_id=ident,words_revision=2)).json()
    assert json.loads((media.item('jobs',rendered['id'])/'spec.json').read_text())['alignment']['words'][0]['start']==.2


def test_render_applies_scene_style_but_rejects_changed_timing(studio):
    client,headers=studio
    project=fixture_project(client,headers)
    ident='e'*32;folder=media.item('jobs',ident)
    media.write(folder/'status.json',dict(id=ident,status='ready',kind='align'))
    media.write(folder/'alignment.json',dict(revision=1,words=[],duration=1))
    media.write(folder/'spec.json',dict(project=project))
    project['scenes'][0]['caption']={'style':'pop','color':'#FF0000'}
    body={k:v for k,v in project.items() if k not in ('id','updated_at','created_at')}
    updated=client.post('/projects/'+project['id'],headers=headers,json=body)
    assert updated.status_code==200,updated.text
    recipe=dict(alignment_id=ident,words_revision=1,project_id=project['id'])
    rendered=client.post('/media/render',headers=headers,json=recipe)
    assert rendered.status_code==200,rendered.text
    spec=json.loads((media.item('jobs',rendered.json()['id'])/'spec.json').read_text())
    assert spec['project']['scenes'][0]['caption']['style']=='pop'
    current=updated.json();current['scenes'][0]['duration']=2
    body={k:v for k,v in current.items() if k not in ('id','updated_at','created_at')}
    assert client.post('/projects/'+project['id'],headers=headers,json=body).status_code==200
    assert client.post('/media/render',headers=headers,json=recipe).status_code==409

def test_download_rejects_private_redirect(monkeypatch):
    from ember_video import media_download as d
    monkeypatch.setattr(d.socket,'getaddrinfo',lambda *a,**k:[(None,None,None,None,('127.0.0.1',443))])
    for url in ['http://example.com/x','https://example.com/x','file:///C:/secret','https://user:pass@example.com/x']:
        with pytest.raises(ValueError):d.download(url)

def test_cues_preserve_measured_boundaries():
    from ember_video.media_worker import cues
    words=[dict(text='a',start=.23,end=.51),dict(text='b.',start=.7,end=.91),dict(text='c',start=1.7,end=1.9)]
    assert cues(words,'word')==words
    assert cues(words,'phrase')==[dict(text='a b.',start=.23,end=.91),dict(text='c',start=1.7,end=1.9)]

def test_audio_is_not_silently_cut(tmp_path,monkeypatch):
    import numpy as np
    import soundfile as sf
    from ember_video import media_worker as worker
    audio=tmp_path/'audio.wav';sf.write(audio,np.zeros(48000),24000)
    monkeypatch.setattr(worker,'audio_path',lambda jid:audio)
    project=dict(scenes=[dict(duration=1,audio_job_id='a'*24,duration_mode='fixed')])
    with pytest.raises(ValueError,match='audio_truncated'):worker.timeline(project)
    project['scenes'][0]['duration_mode']='audio'
    scenes,samples=worker.timeline(project)
    assert len(samples)==48000 and scenes[0]['duration']==2

def test_connector_media_deduplication_and_signature(tmp_path,monkeypatch):
    from ember_video import gateway,auth
    monkeypatch.setattr(auth,'HOME',tmp_path)
    monkeypatch.setattr(gateway,'HOME',tmp_path)
    calls=[]
    def request(path,body=None,**kwargs):
        calls.append((path,body))
        if path=='/social/connections':return []
        return dict(id='a'*32,status='queued')
    monkeypatch.setattr(gateway.audio_client,'request',request)
    capabilities=gateway.get_media_capabilities()
    assert capabilities['video'] and 'align_storyboard_audio' in capabilities['media_guide']
    calls.clear()
    first=gateway.align_storyboard_audio('video-fixture-1','b'*32,1)
    assert gateway.align_storyboard_audio('video-fixture-1','b'*32,1)['reused']
    assert len(calls)==1
    with pytest.raises(ValueError):gateway.align_storyboard_audio('video-fixture-1','b'*32,2)
    assert gateway.media_signature(first['id'],'video',100)!=gateway.media_signature(first['id'],'srt',100)

def test_queued_cancellation_does_not_start_worker(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path)
    folder=tmp_path/'jobs'/('a'*32);folder.mkdir(parents=True)
    (folder/'cancel').touch()
    monkeypatch.setattr(media.subprocess,'Popen',lambda *a,**kw:pytest.fail('cancelled work must not start'))
    media.run_job(folder)
    assert json.loads((folder/'status.json').read_text())['status']=='cancelled'

def test_ready_video_has_explicit_delivery_links(tmp_path,monkeypatch):
    from ember_video import gateway
    monkeypatch.setattr(gateway,'HOME',tmp_path)
    monkeypatch.setattr(gateway.audio_client,'request',lambda *a,**k:dict(status='ready',kind='render'))
    result=gateway.get_video_job('a'*32)
    assert result['download_url']==result['files']['video']
    assert result['preview_url']==result['download_url']+'&download=false'
    assert result['expires_at']>0 and result['delivery_instruction']

def test_review_approval_reuses_assets_and_invalidates_on_edit(studio):
    client,headers=studio
    project=fixture_project(client,headers)
    pid=project.pop('id');project['workflow']='review'
    project=client.post('/projects/'+pid,headers=headers,json=project).json()
    request=dict(project_id=pid,revision=project['revision'])
    assert client.post('/media/review',headers=headers,json=request).json()['approved'] is False
    ident='f'*32;folder=media.item('jobs',ident)
    media.write(folder/'status.json',dict(id=ident,status='ready',kind='align'))
    media.write(folder/'alignment.json',dict(revision=1,words=[],duration=1))
    media.write(folder/'spec.json',dict(project=project))
    recipe=dict(alignment_id=ident,words_revision=1,project_id=pid)
    assert client.post('/media/render',headers=headers,json=recipe).status_code==409
    assert client.post('/media/approve',headers=headers,json=request).json()['approved']
    rendered=client.post('/media/render',headers=headers,json=recipe)
    assert rendered.status_code==200
    spec=json.loads((media.item('jobs',rendered.json()['id'])/'spec.json').read_text())
    assert spec['project']['scenes'][0]['image_id']==project['scenes'][0]['image_id']
    assert len(client.get('/media/assets').json())==1
    body={k:v for k,v in project.items() if k!='id'};body['title']='edited'
    updated=client.post('/projects/'+pid,headers=headers,json=body).json()
    assert client.post('/media/render',headers=headers,json=recipe).status_code==409
    # Omitting project_id cannot bypass a current review requirement.
    assert client.post('/media/render',headers=headers,json=dict(alignment_id=ident,words_revision=1)).status_code==409
    assert client.post('/media/approve',headers=headers,json=request).status_code==409
    assert client.post('/media/review',headers=headers,json=dict(project_id=pid,revision=updated['revision'])).json()['approved'] is False
