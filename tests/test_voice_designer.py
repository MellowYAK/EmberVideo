import json
import numpy as np
import pytest
from test_voice_enrollment import client, wave
import voice_engine
from ember_video import voice_designer as d
from ember_video.voice_design_worker import equalize, normalized_weights

HEAD={'x-ember-request':'1'}

def make(client):
    return client.post('/voices',headers=HEAD,data={'name':'Synthetic','language':'ru','mode':'extended'},files={'file':('input.wav',wave(4))}).json()['id']

def test_favorite_roundtrip_and_order(client):
    vid=make(client)
    assert client.post('/voice-designer/favorites/'+vid,json={'favorite':True}).status_code==403
    assert client.post('/voice-designer/favorites/'+vid,headers=HEAD,json={'favorite':True}).status_code==200
    assert client.get('/voices').json()[0]['id']==vid
    assert client.get('/voices').json()[0]['favorite'] is True
    client.post('/voice-designer/favorites/'+vid,headers=HEAD,json={'favorite':False})
    assert not next(v for v in client.get('/voices').json() if v['id']==vid)['favorite']
    assert client.post('/voice-designer/favorites/missing',headers=HEAD,json={'favorite':True}).status_code==404

def test_snapshot_recipe_and_bounds(client,monkeypatch):
    vid=make(client);calls=[]
    monkeypatch.setattr(d.pool,'submit',lambda *args:calls.append(args))
    spec=dict(name='Blend',sources=[dict(voice_id=vid,weight=80)],bass=3)
    r=client.post('/voice-designer/jobs',headers=HEAD,json=spec);assert r.status_code==200
    jid=r.json()['id'];p=d.folder(jid)
    original=__import__('pathlib').Path(voice_engine.reference(vid)).read_bytes()
    assert (p/'source-0.wav').read_bytes()==original
    assert json.loads((p/'recipe.json').read_text())['bass']==3
    assert client.get('/voice-designer/jobs/'+jid+'/audio').status_code==409
    assert len(calls)==1
    for changes in [dict(sources=[]),dict(sources=spec['sources']*2),dict(bass=13),dict(language='he'),dict(name=' '),dict(sources=[dict(voice_id='../escape',weight=1)])]:
        assert client.post('/voice-designer/jobs',headers=HEAD,json={**spec,**changes}).status_code==400

def test_failure_and_recovery(client,monkeypatch):
    vid=make(client);monkeypatch.setattr(d.pool,'submit',lambda *args:None)
    jid=client.post('/voice-designer/jobs',headers=HEAD,json=dict(name='X',sources=[dict(voice_id=vid,weight=1)])).json()['id']
    d.recover();assert client.get('/voice-designer/jobs/'+jid).json()['status']=='failed'
    assert __import__('pathlib').Path(voice_engine.reference(vid)).exists()

def eq_checks():
    assert normalized_weights([80,20])==[.8,.2]
    assert normalized_weights([8,2])==[.8,.2]
    sr=24000;t=np.arange(sr)/sr
    low=(.05*np.sin(2*np.pi*120*t)).astype(np.float32)
    high=(.05*np.sin(2*np.pi*6000*t)).astype(np.float32)
    np.testing.assert_array_equal(equalize(low,sr,[0,0,0]),low)
    boosted=equalize(low,sr,[6,0,0]);cut=equalize(low,sr,[-6,0,0])
    assert np.std(boosted)>1.8*np.std(low)
    assert np.std(cut)<.6*np.std(low)
    assert np.std(equalize(high,sr,[6,0,0]))<1.1*np.std(high)
    assert np.max(np.abs(equalize(low*20,sr,[12,12,12])))<=.951

def test_finished_audio_and_source_download(client,monkeypatch):
    vid=make(client);monkeypatch.setattr(d.pool,'submit',lambda *args:None)
    jid=client.post('/voice-designer/jobs',headers=HEAD,json=dict(name='X',sources=[dict(voice_id=vid,weight=1)])).json()['id'];p=d.folder(jid)
    (p/'mixed.wav').write_bytes(wave(4))
    d.write_json(p/'result.json',dict(voice_id=vid,duration=4,weights=[1]))
    d.recover();assert client.get('/voice-designer/jobs/'+jid).json()['voice_id']==vid
    assert client.get('/voice-designer/jobs/'+jid+'/audio').content==wave(4)


def test_equalizer_in_media_runtime():
    import inspect,subprocess
    from pathlib import Path
    code="import numpy as np\nfrom ember_video.voice_design_worker import equalize, normalized_weights\n"+inspect.getsource(eq_checks)+"\neq_checks()\n"
    subprocess.run([str(Path(".tools/voice/venv/Scripts/python.exe")),"-c",code],check=True,timeout=30)

def test_worker_single_source_end_to_end(tmp_path):
    import subprocess,os
    from pathlib import Path
    p=tmp_path/'design';p.mkdir();(p/'source-0.wav').write_bytes(wave(4))
    (p/'recipe.json').write_text(json.dumps(dict(name='Synthetic EQ',sources=[dict(voice_id='voice_'+'a'*24,weight=100)],bass=4,mid=-2)))
    subprocess.run([str(Path('.tools/voice/venv/Scripts/python.exe')),'-m','ember_video.voice_design_worker',str(p)],env={**os.environ,'EMBER_VOICE_HOME':str(tmp_path)},check=True,timeout=60,capture_output=True)
    r=json.loads((p/'result.json').read_text());v=json.loads((tmp_path/'voices'/(r['voice_id']+'.json')).read_text())
    assert v['language']=='ru' and v['design_recipe']['bass']==4 and not v.get('hidden')
    assert r['weights']==[1] and r['duration']==4
    assert (p/'mixed.wav').read_bytes()!=wave(4)

def test_chat_source_and_ready_download(client,monkeypatch,tmp_path):
    from ember_video import media_download,download_tools
    monkeypatch.setattr(media_download,'download',lambda url,**kw:kw['destination'].write_bytes(wave(4)))
    r=client.post('/voice-designer/chat-file',headers=HEAD,json=dict(name='Source',download_url='https://example.org/audio',language='en'))
    assert r.status_code==200 and r.json()['language']=='en'
    assert 'download_url' not in r.json()
    (tmp_path/'audio.mp3').write_bytes(wave(4))
    monkeypatch.setattr(download_tools,'read',lambda ident:dict(status='queued',mode='audio'))
    assert client.post('/voice-designer/downloads/'+'a'*32,headers=HEAD,json=dict(name='Source')).status_code==409
    monkeypatch.setattr(download_tools,'read',lambda ident:dict(status='ready',mode='audio',source_url='https://youtube.com/watch?v=12345678901'))
    monkeypatch.setattr(download_tools,'folder',lambda ident:tmp_path)
    r=client.post('/voice-designer/downloads/'+'a'*32,headers=HEAD,json=dict(name='Source'))
    assert r.status_code==200 and r.json()['download_id']=='a'*32
