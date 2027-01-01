import json,re
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from ember_video import text_image as ti,text_image_service as worker,media,activity,project_tracking

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    monkeypatch.setattr(ti,'RUNTIME',tmp_path/'runtime')
    ti.RUNTIME.mkdir()
    monkeypatch.setattr(worker.pool,'submit',lambda *args:None)
    monkeypatch.setattr(ti,'installed',lambda:True)
    monkeypatch.setattr(worker.engines,'resolve',lambda kind,model='':'z-image-turbo-q5')
    return tmp_path

def spec(**kw):return ti.Generate(**dict(dict(request_id='fixture',name='fixture',prompt='synthetic prompt'),**kw))

def test_idempotent_bounded_queue(local):
    a=worker.submit(spec());assert worker.submit(spec())['id']==a['id']
    with pytest.raises(HTTPException) as e:worker.submit(spec(prompt='changed prompt'))
    assert e.value.status_code==409
    worker.submit(spec(request_id='two'));worker.submit(spec(request_id='three'))
    with pytest.raises(HTTPException) as e:worker.submit(spec(request_id='four'))
    assert e.value.status_code==429
    ti.cancel(a['id']);worker.run(a['id'])
    assert ti.status(a['id'])['status']=='cancelled'
    worker.recover()
    assert all(r['status'] in ('cancelled','failed') for r in ti.listing())

def test_contract_and_install(local,monkeypatch):
    for kw in [dict(quality='ultra'),dict(seed=-1),dict(request_id='../bad'),dict(project_id='../bad'),dict(arbitrary=True)]:
        with pytest.raises(ValidationError):spec(**kw)
    with pytest.raises(HTTPException):ti.status('../escape')
    def absent(kind,model=''):raise worker.engines.EngineError('t2i_not_installed')
    monkeypatch.setattr(worker.engines,'resolve',absent)
    with pytest.raises(HTTPException) as e:worker.submit(spec())
    assert e.value.status_code==409

def test_command_and_result_contract(local):
    ti.write_json(ti.RUNTIME/'installed.json',dict(executable='sd-cli.exe'))
    command=worker.commands(spec().model_dump(),local/'out.png')
    assert command[command.index('--seed')+1]=='42'
    assert command[command.index('-p')+1]=='synthetic prompt'
    assert '--offload-to-cpu' in command and '--clip-on-cpu' in command
    row=worker.submit(spec());p=ti.folder(row['id'])
    ti.write_json(p/'status.json',{**row,'status':'ready','image_id':'a'*32})
    observed=activity.inspect('text_image',p/'status.json')
    assert observed['result']['type']=='image' and observed['progress']==1
    task=project_tracking.Task(id='image',name='fixture',kind='image',source='text_image',ref_id=row['id'])
    assert project_tracking.task_state(task.model_dump(),{observed['key']:observed},{})['status']=='ready'

def test_bilingual_interface():
    from ember_video.i18n import catalog
    for lang in ('ru','he'):
        labels=catalog(lang)
        for file in ('text-image.html','image-video.html'):
            for key in re.findall('data-t="([^"]+)"',(ti.ROOT/'ember_video'/file).read_text(encoding='utf-8')):
                assert 'ui.local_voice.'+key in labels or 'server.video.'+key in labels
        for key in ('t2i_guide','t2i_cancelled','t2i_interrupted','text_image_service'):
            assert labels['server.video.'+key]

def test_signed_image_delivery(monkeypatch,tmp_path):
    from ember_video import gateway
    import time
    monkeypatch.setattr(gateway,'HOME',tmp_path)
    monkeypatch.setattr(gateway.audio_client,'request',lambda path,**kw:b'png-fixture')
    expires=int(time.time())+60;signature=gateway.signature('activity',expires)
    response=gateway.activity_file('text_image','a'*32,expires,signature)
    assert response.body==b'png-fixture' and response.media_type=='image/png'
    with pytest.raises(HTTPException):gateway.activity_file('text_image','../escape',expires,signature)
    with pytest.raises(HTTPException):gateway.activity_file('text_image','a'*32,expires,'bad')
