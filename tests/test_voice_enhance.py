import json
from pathlib import Path
from types import SimpleNamespace
from ember_video import voice_server as server,gateway,auth
from ember_video.voice_processing import Processing


def test_cleanup_is_opt_in_and_runs_once_after_audio(tmp_path,monkeypatch):
    from ember_video import voice_enhance
    calls=[]
    monkeypatch.setattr(server.engine,'run',lambda *a:dict(audio='output.wav',duration=1))
    monkeypatch.setattr(voice_enhance,'finish',lambda folder,result,progress,engine:calls.append(folder) or dict(result,cleanup='resemble'))
    assert Processing().cleanup=='off'
    assert server.infer({'mode':'tts','cleanup':'off'},tmp_path)['duration']==1
    assert calls==[]
    assert server.infer({'mode':'tts','cleanup':'resemble'},tmp_path)['cleanup']=='resemble'
    assert calls==[tmp_path]


def test_chat_override_preserves_saved_mode_and_deduplication(tmp_path,monkeypatch):
    monkeypatch.setattr(auth,'HOME',tmp_path);monkeypatch.setattr(gateway,'HOME',tmp_path)
    calls=[]
    def request(path,data=None,**kw):
        if path=='/voices':return [{'id':'fixture'}]
        if path=='/jobs':calls.append(data);return {'id':'a'*24}
        if path=='/processing':return {'voices':{'fixture':{'cleanup':'resemble'}}}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    gateway.create_audio('cleanup-fixture','Hello','fixture','en',cleanup='off')
    assert calls[0]['cleanup_override']=='off' and calls[0]['use_saved']
    gateway.create_audio('cleanup-fixture','Hello','fixture','en',cleanup='off')
    assert len(calls)==1
