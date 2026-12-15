import json
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from fastapi import FastAPI
from ember_video import chat_recovery as recovery, projects, activity, channel_history


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(recovery,'STORE',tmp_path/'recovery')
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(channel_history,'index',lambda:{})
    monkeypatch.setattr(activity,'collect',lambda:dict(jobs=[],server_time=123,unreadable=0))
    app=FastAPI();app.include_router(recovery.router)
    return TestClient(app)


def make_project():
    return projects.create(projects.Project(title='Synthetic story',scenes=[projects.Scene(id='a'*32,title='One',image_id='b'*32)]))


def save(channel='Comics',series='',**kw):
    return recovery.save(recovery.Save(channel=channel,series=series,revision=0,**kw))['profile']


def test_profile_survives_new_reader_and_does_not_change_project(setup):
    p=make_project();before=projects.read(p['id'])
    stored=save(project_id=p['id'],recipe='3 pages; 118 percent',pending_request='Revise narration',aliases=['קומיקס'])
    result=setup.get('/recovery/context',params={'channel':'קומיקס'}).json()
    assert result['profile']==stored and result['current']['project_id']==p['id']
    assert result['transcript_available'] is False and projects.read(p['id'])==before
    assert result['current']['current_ready_video_ids']==[]
    assert result['current']['resume_state']=='inspect_pending_work'


def test_optimistic_lock_and_version_archive(setup):
    first=save(recipe='old')
    with pytest.raises(HTTPException) as exc:save(recipe='overwrite')
    assert exc.value.status_code==409
    second=recovery.save(recovery.Save(channel='Comics',revision=1,recipe='new'))['profile']
    assert second['revision']==2
    assert json.loads((recovery.STORE/first['id']/'versions/1.json').read_text())['recipe']=='old'


def test_multiple_series_never_chooses_latest(setup):
    save(series='pages',project_id=make_project()['id'])
    save(series='facts',recipe='5 images')
    r=setup.get('/recovery/context?channel=Comics').json()
    assert r['requires_selection'] and 'profile' not in r and 'current' not in r
    assert setup.get('/recovery/context?channel=comics&series=pages').json()['profile']['series']=='pages'


def test_stale_checkpoint_reads_new_project_revision(setup):
    p=make_project();save(project_id=p['id'])
    p['title']='Updated';projects.save(p['id'],projects.Project(**{k:v for k,v in p.items() if k!='id'}))
    r=setup.get('/recovery/context?channel=Comics').json()
    assert r['checkpoint_stale'] and r['current']['title']=='Updated'


def test_old_render_and_align_do_not_imply_current_export(setup,monkeypatch):
    p=make_project();save(project_id=p['id'])
    def row(jid,kind,rev,status='ready'):
        return dict(id=jid,key='video:'+jid,source='video',kind=kind,project_id=p['id'],project_revision=rev,status=status,result={'url':'test'},updated_at=1)
    rows=[row('c'*32,'render',0),row('d'*32,'align',p['revision'])]
    monkeypatch.setattr(activity,'collect',lambda:dict(jobs=rows,server_time=123))
    r=setup.get('/recovery/context?channel=Comics').json()['current']
    assert not r['current_ready_video_ids']
    rows.append(row('e'*32,'render',p['revision'],'running'))
    assert setup.get('/recovery/context?channel=Comics').json()['current']['resume_state']=='wait_for_active_jobs'
    rows[-1]['status']='ready'
    assert setup.get('/recovery/context?channel=Comics').json()['current']['current_ready_video_ids']==['e'*32]


def test_unavailable_project_preserves_recipe(setup):
    p=make_project();save(project_id=p['id'],recipe='Keep me')
    projects.path(p['id']).unlink()  # disposable synthetic fixture only
    r=setup.get('/recovery/context?channel=Comics').json()
    assert r['project_unavailable'] and r['profile']['recipe']=='Keep me'


def test_no_profile_uses_channel_labels_without_selecting_project(setup,monkeypatch):
    def history(**kw):
        return dict(channels=[dict(name='TeleRus',channel_id='UCfixture',platform='youtube')],items=[dict(project_id='f'*32,title='Fixture',language='ru',created_or_updated=1)],next_offset=None)
    monkeypatch.setattr(channel_history,'listing',history)
    r=setup.get('/recovery/context?channel=telerus').json()
    assert r['requires_selection'] and len(r['project_candidates'])==1 and 'current' not in r


def test_input_bounds_and_traversal(setup):
    assert setup.get('/recovery/context?project_id=../../env').status_code==422
    assert setup.post('/recovery/profile',json=dict(channel='A',revision=0,recipe='x'*12001)).status_code==422
    assert setup.post('/recovery/profile',json=dict(channel=' ',revision=0)).status_code==400
    assert setup.get('/recovery/context?limit=500').status_code==422


def test_pagination_and_small_packet(setup):
    for i in range(3):save(channel='C'+str(i))
    r=setup.get('/recovery/context?limit=2').json()
    assert r['next_offset']==2 and len(r['profiles'])==2 and 'profile' not in r
    assert len(setup.get('/recovery/context?offset=2&limit=2').json()['profiles'])==1


def test_ui_catalogs_and_no_unsafe_interpolation(setup):
    for lang in ('ru','he'):
        r=setup.get('/recovery?lang='+lang)
        assert r.status_code==200 and 'id="recovery-form"' in r.text
        assert 'ui.local_voice.' not in r.text
    source=setup.get('/recovery/app.js').text
    assert 'innerHTML' not in source


def test_gateway_contract_registered_and_read_only(setup):
    from ember_video.gateway import mcp
    read=mcp._tool_manager.get_tool('get_chat_recovery')
    write=mcp._tool_manager.get_tool('save_chat_recovery')
    assert read and read.annotations.readOnlyHint
    assert write and not write.annotations.readOnlyHint
