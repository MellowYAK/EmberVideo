import asyncio,json
from types import SimpleNamespace
import pytest
from ember_video import voice_server as s


def test_cosy_batch_submits_one_worker_but_keeps_individual_jobs(tmp_path,monkeypatch):
    monkeypatch.setattr(s,'HOME',tmp_path)
    monkeypatch.setattr(s,'prepare_job',lambda raw:(s.Job(**json.loads(raw)),None))
    calls=[];monkeypatch.setattr(s.pool,'submit',lambda *args:calls.append(args))
    body=s.AudioBatch(request_id='resident-fixture',items=[dict(text='fixture',model='cosyvoice3',cleanup='off')]*3)
    result=asyncio.run(s.submit_batch(body))
    assert len(result['items'])==3 and len(calls)==1 and calls[0][0] is s.execute_cosy_batch
    assert len(calls[0][1])==3
    assert asyncio.run(s.submit_batch(body))==result and len(calls)==1


@pytest.mark.parametrize('failure',[False,True])
def test_batch_parks_before_releasing_gpu_even_on_failure(tmp_path,monkeypatch,failure):
    import local_gpu_slot
    events=[];lease=object()
    worker=SimpleNamespace(process=SimpleNamespace(poll=lambda:None),run=lambda *a,**kw:events.append(('park',kw['park_only'])))
    engine=SimpleNamespace(batch_gpu=None,cosy_worker=worker)
    monkeypatch.setattr(s,'engine',engine);monkeypatch.setattr(s,'HOME',tmp_path)
    monkeypatch.setattr(s,'runtime_snapshot',lambda:{})
    monkeypatch.setattr(local_gpu_slot,'acquire',lambda **kw:events.append('acquire') or lease)
    monkeypatch.setattr(local_gpu_slot,'release',lambda value:events.append(('release',value)))
    def execute(*args,**kwargs):
        assert engine.batch_gpu is lease
        events.append('execute')
        if failure:raise RuntimeError('fixture')
    monkeypatch.setattr(s,'execute',execute)
    items=[(tmp_path/'a',{}),(tmp_path/'b',{})]
    if failure:
        with pytest.raises(RuntimeError):s.infer_cosy_batch(items)
    else:s.infer_cosy_batch(items)
    assert events.count('acquire')==1
    assert events[-2:]==[('park',True),('release',lease)]
    assert engine.batch_gpu is None
