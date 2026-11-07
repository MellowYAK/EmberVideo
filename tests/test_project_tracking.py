import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from ember_video import projects,project_tracking as tracking,activity,gateway

@pytest.fixture
def project(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    return projects.create(projects.Project(title='Fixture',scenes=[projects.Scene(id='f'*32,title='Opening',script='Fixture')]))

def plan(pid):
    return tracking.update(pid,tracking.Update(revision=0,tasks=[
        tracking.Task(id='audio',name='Narration',kind='audio',source='audio',ref_id='a'*24),
        tracking.Task(id='render',name='Export',kind='render')]))

def row(project,source='audio',ident='a'*24,**kw):
    return dict(key=source+':'+ident,id=ident,source=source,project_id=project['id'],project_revision=project['revision'],kind='render' if source=='video' else 'audio',status='ready',progress=1,updated_at=1,result={'url':'local','type':source},**kw)

def test_optional_labels_independent_revision_and_history(project):
    pid=project['id'];first=tracking.update(pid,tracking.Update(revision=0,labels=[tracking.Label(name='Comics',platform='youtube'),tracking.Label(name='Brand')]))
    assert projects.read(pid)==project and first['tasks']==[]
    assert tracking.summaries([])[0]['progress'] is None
    assert (projects.folder(pid)/'tracking-versions/1.json').is_file()
    with pytest.raises(HTTPException) as e:tracking.update(pid,tracking.Update(revision=0,labels=[]))
    assert e.value.status_code==409
    tracking.update(pid,tracking.Update(revision=1,labels=[]))
    assert tracking.read(pid)['labels']==[] and projects.read(pid)==project

def test_audio_finished_does_not_finish_project_and_render_must_match(project):
    pid=project['id'];saved=plan(pid);audio=row(project)
    summary=tracking.summaries([audio])[0]
    assert summary['progress']==.5 and summary['completed']==1 and summary['status']=='pending'
    tasks=saved['tasks'];tasks[1].update(source='video',ref_id='b'*32)
    tracking.update(pid,tracking.Update(revision=1,tasks=tasks))
    render=row(project,'video','b'*32)
    assert tracking.summaries([audio,render])[0]['status']=='ready'
    render['project_revision']=0
    assert tracking.summaries([audio,render])[0]['progress']==.5
    render['project_revision']=project['revision'];render['result']=None
    assert tracking.summaries([audio,render])[0]['status']=='failed'

def test_invalid_refs_duplicate_tasks_and_missing_export(project):
    with pytest.raises(ValidationError):tracking.Task(id='x',name='x',kind='audio',source='video',ref_id='b'*32)
    with pytest.raises(HTTPException):tracking.update(project['id'],tracking.Update(revision=0,tasks=[tracking.Task(id='x',name='x',kind='audio')]))
    saved=plan(project['id']);tasks=saved['tasks']+[dict(saved['tasks'][0],id='duplicate')]
    with pytest.raises(HTTPException):tracking.update(project['id'],tracking.Update(revision=1,tasks=tasks))

def test_project_filter_uses_attached_audio_before_pagination(project,tmp_path,monkeypatch):
    pid=project['id'];plan(pid);audio=row(project);audio['project_id']=''
    projects.write_json(projects.folder(pid)/'assets.json',[dict(kind='audio',asset_id=audio['id'])])
    monkeypatch.setattr(activity,'HOME',tmp_path)
    other=dict(audio,key='audio:'+'c'*24,id='c'*24)
    monkeypatch.setattr(activity,'collect',lambda:dict(jobs=[other,audio],active_count=0,unreadable=0))
    result=activity.snapshot(0,1,pid)
    assert result['total']==1 and result['jobs'][0]['id']==audio['id']
    assert result['projects'][0]['groups'][0]==dict(kind='audio',done=1,total=1)

def test_public_nested_results_signed_and_project_link(project):
    result={'projects':[{'videos':[row(project,'video','b'*32)],'active':[]}]}
    gateway.sign_project_results(result,123,'sig')
    assert '/activity-file/video/' in result['projects'][0]['videos'][0]['result']['url']
    assert 'view=projects&project_id='+project['id'] in gateway.activity_link(project['id'])

