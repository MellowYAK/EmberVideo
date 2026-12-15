import json
from ember_video import gateway,auth,voice_server as server
from ember_video.voice_dialogue import plan


def test_explicit_chat_speed_overrides_saved_with_or_without_model(tmp_path,monkeypatch):
    monkeypatch.setattr(auth,'HOME',tmp_path);monkeypatch.setattr(gateway,'HOME',tmp_path)
    calls=[]
    def request(path,data=None,**kw):
        if path=='/voices':return [{'id':'fixture'}]
        if path=='/processing':return {'voices':{'fixture':{'speed':.9}}}
        calls.append(data);return {'id':'b'*24}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    for index,model in enumerate([None,'espeech_ru']):
        gateway.create_audio('speed-fixture-'+str(index),'Test','fixture','ru',speed=1.1,model=model)
        assert calls[-1]['speed_override']==1.1
    gateway.create_audio('speed-inherit-001','Test','fixture','ru')
    assert 'speed_override' not in calls[-1]
    gateway.create_audio('speed-reset-001','Test','fixture','ru',speed=1)
    assert calls[-1]['speed_override']==1


def test_server_queues_effective_speed_after_profile_merge(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from ember_video import voice_models,voice_engine
    (tmp_path/'jobs').mkdir()
    monkeypatch.setattr(server,'HOME',tmp_path)
    monkeypatch.setattr(server,'effective',lambda *a:{'speed':.9,'pronunciations':{},'letter_rules':{}})
    monkeypatch.setattr(server,'resolve_voice',lambda *a:'fixture')
    monkeypatch.setattr(server,'profiles',lambda:[])
    monkeypatch.setattr(voice_models,'validate',lambda *a:None)
    monkeypatch.setattr(voice_engine,'reference',lambda *a:'fixture.wav')
    monkeypatch.setattr(server.pool,'submit',lambda *a:None)
    client=TestClient(server.app)
    for override,expected in [(None,.9),(1.1,1.1),(1,1),(1.5,1.5)]:
        spec=dict(text='Test.',language='ru',voice='fixture',model='espeech_ru',speed_override=override)
        response=client.post('/jobs',headers={'x-ember-request':'1'},data={'spec':json.dumps(spec)})
        assert response.status_code==200,response.text
        queued=json.loads((tmp_path/'jobs'/response.json()['id']/'spec.json').read_text())
        assert queued['speed']==expected


def test_dialogue_explicit_speed_for_all_speakers():
    spec={'text':'[voice=a] One. [voice=b] Two.','voice':'a','speed_override':1.1}
    turns=plan(spec,[{'id':'a'},{'id':'b'}],lambda v:{'speed':.9 if v=='a' else 1.2})
    assert [t['speed'] for t in turns]==[1.1,1.1]


def test_espeech_plan_keeps_requested_speed():
    from ember_video.voice_espeech import speech_plan
    result=speech_plan({'text':'Test sentence.','speed':1.1},lambda text,**kw:[text],'Reference text.',3)
    assert result and all(s['speed']==1.1 for s in result)



def test_150_percent_survives_tagged_plan_and_profile():
    from ember_video.voice_processing import Processing
    from scripts.speech_director import render_plan
    assert Processing(speed=1.5).speed==1.5
    assert all(s['speed']==1.5 for s in render_plan({'text':'[calm] Test.','speed':1.5},lambda text:[text]))
