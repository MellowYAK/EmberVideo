import json
import pytest
from ember_video.voice_processing import Processing,save,effective
from ember_video.voice_models import inventory,validate,QWEN_FOLDER

def test_saved_model_and_legacy_default(tmp_path):
    assert effective(tmp_path,'v')['model']=='chatterbox'
    save(tmp_path,'v',{'model':'qwen3_1_7b','speed':1.05})
    assert effective(tmp_path,'v')['model']=='qwen3_1_7b'
    with pytest.raises(ValueError):Processing(model='arbitrary/path')

def test_qwen_preflight(tmp_path):
    spec={'mode':'tts','model':'qwen3_1_7b','language':'ru'}
    with pytest.raises(ValueError,match='model_unavailable'):validate(spec,tmp_path,'ref')
    for name in ['qwen-venv/Scripts/python.exe',*[f'models/{QWEN_FOLDER}/{f}' for f in ['model.safetensors','config.json','speech_tokenizer/model.safetensors']]]:
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.touch()
    validate(spec,tmp_path,'ref')
    with pytest.raises(ValueError,match='model_language'):validate({**spec,'language':'he'},tmp_path,'ref')
    with pytest.raises(ValueError,match='model_reference'):validate(spec,tmp_path,None)

def test_chat_model_override_keeps_saved_settings(tmp_path,monkeypatch):
    from ember_video import gateway,auth
    monkeypatch.setattr(auth,'HOME',tmp_path);monkeypatch.setattr(gateway,'HOME',tmp_path)
    calls=[]
    def request(path,data=None,**kwargs):
        if path=='/voices':return [{'id':'fixture'}]
        if path=='/processing':return {'global':{'speed':1.05},'voices':{'fixture':{'quality':'quality','echo':0}}}
        calls.append(data);return {'id':'c'*24}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    gateway.create_audio('model-test-001','fixture','fixture','ru',model='qwen3_1_7b')
    assert calls[0]['model']=='qwen3_1_7b'
    assert calls[0]['speed']==1.05 and calls[0]['quality']=='quality' and not calls[0]['use_saved']

def test_hebrew_qwen_rejected_before_queue(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from ember_video import voice_server,voice_models
    monkeypatch.setattr(voice_server,'HOME',tmp_path)
    monkeypatch.setattr(voice_models,'inventory',lambda home:[{'id':'qwen3_1_7b','available':True,'languages':['ru','en']}])
    client=TestClient(voice_server.app)
    response=client.post('/jobs',headers={'x-ember-request':'1'},data={'spec':json.dumps({'model':'qwen3_1_7b','text':'fixture','language':'he','use_saved':False})})
    assert response.status_code==400
    assert not list(tmp_path.glob('jobs/*'))
