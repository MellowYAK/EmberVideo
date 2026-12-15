import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from fastapi.testclient import TestClient
import voice_server as panel

def test_loopback_host_and_cross_origin_mutations():
    client=TestClient(panel.app)
    assert client.get('/catalog').status_code==200
    assert client.get('/catalog',headers={'Host':'attacker.example'}).status_code==400
    assert client.post('/services/game/start',json={}).status_code==403
    assert client.post('/services/game/start',json={},headers={'x-ember-request':'1','Origin':'https://attacker.example'}).status_code==403

def test_submit_synthetic_job_and_reject_missing_input(tmp_path,monkeypatch):
    monkeypatch.setattr(panel,'HOME',tmp_path)
    submitted=[]
    monkeypatch.setattr(panel.pool,'submit',lambda *args:submitted.append(args))
    client=TestClient(panel.app);headers={'x-ember-request':'1'}
    assert client.post('/jobs',headers=headers,data={'spec':'{"mode":"transcribe"}'}).status_code==400
    result=client.post('/jobs',headers=headers,data={'spec':'{"text":"QA","language":"he"}'})
    assert result.status_code==200 and len(submitted)==1
    assert client.get('/jobs/'+result.json()['id']).json()['status']=='queued'

def test_campaign_names_resolve_catalog_tokens(monkeypatch):
    monkeypatch.setattr(panel,'remote_request',lambda *a,**kw:[dict(id='qa',name='⟦i18n:ui.local_voice.title⟧')])
    assert TestClient(panel.app).get('/campaigns').json()[0]['name']==panel.CATALOG['ui.local_voice.title']


def test_saved_processing_and_non_destructive_edit(tmp_path,monkeypatch):
    import json
    monkeypatch.setattr(panel,'HOME',tmp_path)
    submitted=[]
    monkeypatch.setattr(panel.pool,'submit',lambda *args:submitted.append(args))
    client=TestClient(panel.app);headers={'x-ember-request':'1'}
    assert client.post('/processing',headers=headers,json={'scope':'global','settings':{'speed':1.2,'echo':0}}).status_code==200
    result=client.post('/jobs',headers=headers,data={'spec':'{"text":"QA","language":"he"}'})
    assert result.status_code==200
    assert submitted[-1][2]['speed']==1.2
    source=tmp_path/'jobs'/result.json()['id']
    (source/'output.wav').write_bytes(b'synthetic-audio')
    (source/'status.json').write_text(json.dumps({'status':'ready'}))
    edited=client.post('/jobs/'+source.name+'/edit',headers=headers,json={'speed':.9,'gain':.5})
    assert edited.status_code==200 and edited.json()['id']!=source.name
    assert (source/'output.wav').read_bytes()==b'synthetic-audio'
    assert (tmp_path/'jobs'/edited.json()['id']/'input').read_bytes()==b'synthetic-audio'
    assert submitted[-1][2]['mode']=='edit' and submitted[-1][2]['speed']==.9


def test_child_persists_live_progress(tmp_path,monkeypatch):
    import json
    def run(spec,folder,progress):
        progress(stage='synthesizing',fraction=.4,tokens=25,eta_seconds=3)
        state=json.loads((folder/'status.json').read_text())
        assert state['status']=='running' and state['tokens']==25
        assert state['fraction']==.4 and state['eta_seconds']==3
        assert state['updated_at']>=state['started_at']
        return {'audio':'output.wav'}
    monkeypatch.setattr(panel.engine,'run',run)
    assert panel.infer({},tmp_path)=={'audio':'output.wav'}


def test_status_write_retries_windows_reader_contention(tmp_path,monkeypatch):
    import json
    original=Path.replace
    attempts=[]
    def replace(self,target):
        attempts.append(1)
        if len(attempts)<3:raise PermissionError('synthetic reader')
        return original(self,target)
    monkeypatch.setattr(Path,'replace',replace)
    monkeypatch.setattr(panel.time,'sleep',lambda _:None)
    panel.write_status(tmp_path,{'status':'ready'})
    assert len(attempts)==3
    assert json.loads((tmp_path/'status.json').read_text())=={'status':'ready'}


def test_invalid_delivery_rejected_before_queue_and_legacy_failure_explained(tmp_path,monkeypatch):
    import json
    monkeypatch.setattr(panel,'HOME',tmp_path)
    calls=[]
    monkeypatch.setattr(panel.pool,'submit',lambda *args:calls.append(args))
    client=TestClient(panel.app)
    headers={'x-ember-request':'1','x-ember-language':'he'}
    response=client.post('/jobs',headers=headers,data={'spec':json.dumps({'text':'[whispering] hello','use_saved':False})})
    assert response.status_code==400 and not calls
    assert not (tmp_path/'jobs').exists()
    assert 'whispering' in response.json()['detail']
    folder=tmp_path/'jobs'/('a'*24);folder.mkdir(parents=True)
    state={'status':'failed','error_type':'ValueError'}
    (folder/'status.json').write_text(json.dumps(state),encoding='utf-8')
    (folder/'spec.json').write_text(json.dumps({'mode':'tts','text':'[fearful] hello'}),encoding='utf-8')
    result=client.get('/jobs/'+folder.name,headers=headers).json()
    assert result['error_key']=='ui.local_voice.markup_error'
    assert json.loads((folder/'status.json').read_text())==state
    response=client.post('/jobs',headers=headers,data={'spec':json.dumps({'text':'[neutral] שָׁלוֹם','use_saved':False})})
    assert response.status_code==200 and len(calls)==1
    assert calls[0][2]['text']=='[neutral] שָׁלוֹם'
