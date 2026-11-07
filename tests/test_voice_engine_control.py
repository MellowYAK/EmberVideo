import asyncio
import json
from types import SimpleNamespace
import pytest
from ember_video import voice_server as s
from ember_video.voice_engine import Engine


def test_batch_validates_all_and_deduplicates(tmp_path,monkeypatch):
    monkeypatch.setattr(s,'HOME',tmp_path)
    calls=[]
    monkeypatch.setattr(s.pool,'submit',lambda *args:calls.append(args))
    def prepare(raw):
        row=json.loads(raw)
        if row['text']=='invalid':raise ValueError('invalid')
        return s.Job(**row),[]
    monkeypatch.setattr(s,'prepare_job',prepare)
    body=s.AudioBatch(request_id='fixture-batch',items=[{'text':'one'},{'text':'invalid'}])
    with pytest.raises(ValueError):asyncio.run(s.submit_batch(body))
    assert not calls and not (tmp_path/'jobs').exists()
    body.items[1]['text']='two'
    result=asyncio.run(s.submit_batch(body))
    assert len(calls)==2 and len(result['items'])==2
    assert asyncio.run(s.submit_batch(body))==result and len(calls)==2
    body.items[1]['text']='three'
    with pytest.raises(s.HTTPException) as error:asyncio.run(s.submit_batch(body))
    assert error.value.status_code==409


def test_release_waits_and_next_job_gets_new_process(tmp_path,monkeypatch):
    monkeypatch.setattr(s,'HOME',tmp_path)
    monkeypatch.setattr(s,'models',lambda:[])
    calls=[]
    future=SimpleNamespace(done=lambda:False,result=lambda:'audio')
    pool=SimpleNamespace(submit=lambda *a:(calls.append(a) or future),shutdown=lambda **kw:calls.append(kw))
    monkeypatch.setattr(s,'inference',pool)
    monkeypatch.setattr(s,'inference_active',1)
    monkeypatch.setattr(s,'release_requested',False)
    monkeypatch.setattr(s,'engine_control_future',None)
    state=s.set_engine_control(s.EngineControl(action='release'))
    assert state['pending'] and not calls and s.inference is pool
    # Active inference completion uses the same retirement path.
    s.inference_active=0
    assert s.run_inference({},tmp_path)=='audio'
    assert s.inference is None and s.release_requested is False
    assert calls[-1]=={'wait':False,'cancel_futures':False}


def test_selecting_same_engine_keeps_cache_switch_closes_worker(monkeypatch):
    engine=Engine();closed=[]
    engine.active_model='cosyvoice3'
    engine.cosy_worker=SimpleNamespace(close=lambda:closed.append(True))
    engine.select_model('cosyvoice3')
    assert not closed
    engine.select_model('espeech_ru')
    assert closed==[True] and engine.cosy_worker is None
    assert engine.active_model=='espeech_ru'


def test_dubbing_cancel_propagates_to_submitted_audio(tmp_path,monkeypatch):
    from ember_video import dubbing_worker as worker
    folder=tmp_path/'audio-cache'/'sample';folder.mkdir(parents=True)
    (folder/'job.json').write_text(json.dumps({'id':'a'*24}))
    (tmp_path/'cancel').touch()
    calls=[]
    class Client:
        def __init__(self,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,**kw):calls.append(url)
    def interrupted(*args):raise InterruptedError()
    monkeypatch.setattr(worker,'synthesize_batch',interrupted)
    monkeypatch.setattr(worker.httpx,'Client',Client)
    with pytest.raises(InterruptedError):worker.synthesize({},tmp_path)
    assert calls==['http://127.0.0.1:8890/jobs/'+'a'*24+'/cancel']


def test_load_is_asynchronous_and_reports_failure(tmp_path,monkeypatch):
    from concurrent.futures import Future
    future=Future();calls=[]
    monkeypatch.setattr(s,'HOME',tmp_path)
    monkeypatch.setattr(s,'models',lambda:[{'id':'chatterbox','available':True}])
    monkeypatch.setattr(s,'profiles',lambda:[{'id':'fixture'}])
    monkeypatch.setattr(s,'inference',SimpleNamespace(submit=lambda *a:(calls.append(a) or future)))
    monkeypatch.setattr(s,'release_requested',False)
    monkeypatch.setattr(s,'engine_control_future',None)
    monkeypatch.setattr(s,'engine_control_action',None)
    state=s.set_engine_control(s.EngineControl(action='load',model='chatterbox',voice_id='fixture'))
    assert state['state']=='loading' and state['cached_models']==[]
    assert calls[0][1:]==('chatterbox',True,'fixture','he')
    future.set_exception(RuntimeError('fixture'))
    assert s.get_engine_control()['state']=='failed'


def test_preload_uses_worker_control_without_audio(tmp_path,monkeypatch):
    from ember_video import voice_warm_worker
    import local_gpu_slot
    calls=[]
    class Worker:
        def __init__(self,*a,**kw):pass
        def run(self,folder,progress):calls.append(json.loads((folder/'spec.json').read_text()))
        def close(self):pass
    monkeypatch.setattr(voice_warm_worker,'WarmWorker',Worker)
    monkeypatch.setattr(local_gpu_slot,'acquire',lambda **kw:'lock')
    monkeypatch.setattr(local_gpu_slot,'release',lambda lock:calls.append(lock))
    engine=Engine()
    engine.preload('cosyvoice3',tmp_path,'fixture','ru')
    assert calls==[{'preload_only':True,'voice':'fixture','language':'ru'},'lock']
    assert not (tmp_path/'output.wav').exists()

def test_multiple_models_and_return_to_exclusive(tmp_path,monkeypatch):
    from ember_video import voice_engine
    monkeypatch.setattr(voice_engine,'HOME',tmp_path)
    settings=tmp_path/'engine-control.json'
    settings.write_text('{"allow_multiple":true}')
    engine=Engine()
    closed=[]
    engine.qwen_worker=SimpleNamespace(close=lambda:closed.append('qwen'))
    engine.select_model('cosyvoice3')
    assert not closed
    settings.write_text('{"allow_multiple":false}')
    engine.select_model('cosyvoice3')
    assert closed==['qwen'] and engine.qwen_worker is None
