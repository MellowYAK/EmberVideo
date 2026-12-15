import json,time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from ember_video import activity,gateway

@pytest.fixture
def monitored(tmp_path,monkeypatch):
    monkeypatch.setattr(activity,'HOME',tmp_path)
    monkeypatch.setattr(activity,'sources',lambda:[('video',tmp_path/'jobs','status.json')])
    monkeypatch.setattr(activity,'cache',{})
    monkeypatch.setattr(activity,'last_snapshot',None)
    monkeypatch.setattr(activity,'last_scan',0)
    return tmp_path

def job(root,status='running',**fields):
    p=root/'jobs'/('a'*32);p.mkdir(parents=True,exist_ok=True)
    (p/'spec.json').write_text(json.dumps(dict(kind='render',project=dict(id='b'*32,title='Fixture'))))
    (p/'status.json').write_text(json.dumps(dict(status=status,kind='render',frames=99,total_frames=100,**fields)))
    return p

def test_progress_ready_file_and_persistent_deduplicated_events(monitored):
    p=job(monitored);activity.collect(True)
    first=activity.snapshot(0,50)
    assert first['active_count']==1 and first['jobs'][0]['progress']==.99
    assert len(first['events'])==1 and first['events'][0]['initial_observation']
    activity.collect(True);assert len(activity.snapshot(0,50)['events'])==1
    (p/'output.mp4').write_bytes(b'synthetic')
    job(monitored,'ready');activity.collect(True)
    data=activity.snapshot(0,50)
    assert data['active_count']==0 and data['jobs'][0]['progress']==1
    assert data['jobs'][0]['result']['type']=='video'
    assert len(data['events'])==2 and not data['events'][0]['initial_observation']
    activity.cache.clear();activity.collect(True)
    assert len(activity.snapshot(0,50)['events'])==2

def test_quiet_is_warning_not_failure_and_bad_records_reported(monitored):
    import os
    p=job(monitored);os.utime(p/'status.json',(time.time()-400,time.time()-400))
    other=monitored/'jobs'/('c'*32);other.mkdir();(other/'status.json').write_text('{')
    activity.collect(True);data=activity.snapshot(0,50)
    assert data['jobs'][0]['quiet'] and data['jobs'][0]['status']=='running'
    assert data['unreadable']==1
    assert json.loads((p/'status.json').read_text())['status']=='running'

def test_signed_monitor_and_result_scope(monkeypatch,tmp_path):
    monkeypatch.setattr(gateway,'HOME',tmp_path)
    calls=[]
    def request(path,**kw):
        calls.append(path)
        if kw.get('binary'):return b'fixture'
        return dict(jobs=[dict(source='video',id='a'*32,result=dict(type='video',url='local'))],events=[])
    monkeypatch.setattr(gateway.audio_client,'request',request)
    client=TestClient(gateway.app);expires=int(time.time())+3600
    sig=gateway.signature('activity',expires);query=f'?expires={expires}&signature={sig}'
    assert client.get('/activity/data'+query).status_code==200
    assert client.get('/activity/data?expires=1&signature=bad').status_code==403
    assert client.get('/activity-file/video/'+'a'*32+query).content==b'fixture'
    assert client.get('/activity-file/audio/'+'a'*32+query).status_code==404
    assert client.get('/activity/data'+query+'&limit=10000').status_code==400
    result=gateway.get_activity_monitor()
    assert '/activity?' in result['monitor_url'] and result['jobs'][0]['result']['url'].startswith('https://')
