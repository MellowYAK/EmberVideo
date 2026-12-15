import pytest
from fastapi import HTTPException
from ember_video import projects,media


def setup_project(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    return projects.create(projects.Project(title='fixture',scenes=[projects.Scene(id='a'*32,title='scene')],output={'music_gain':.19,'subtitles':'none','preset':'tiktok'}))


def test_workspace_keeps_materials_and_only_own_jobs(tmp_path,monkeypatch):
    project=setup_project(tmp_path,monkeypatch)
    for ident,pid in [('b'*32,project['id']),('c'*32,'d'*32)]:
        media.write(media.item('jobs',ident)/'spec.json',{'project':{**project,'id':pid},'kind':'render'})
        media.write(media.item('jobs',ident)/'status.json',{'status':'ready','kind':'render'})
    data=projects.workspace(project['id'])
    assert data['project']['output']['music_gain']==.19
    assert [row['id'] for row in data['jobs']]==['b'*32]
    assert project['id'] in data['editor_path']
    video=data['video_versions'][0]
    assert video['video_job_id']=='b'*32
    record=projects.folder(project['id'])/'video-versions'/('b'*32+'.json')
    assert record.is_file()
    before=record.read_bytes()
    assert media.state('b'*32)['video_job_id']=='b'*32
    assert record.read_bytes()==before
    assert media.renders()[0]['video_job_id'] in ('b'*32,'c'*32)
    with pytest.raises(HTTPException):projects.read('e'*32)


def test_render_inherits_and_persists_explicit_settings(tmp_path,monkeypatch):
    project=setup_project(tmp_path,monkeypatch);align='f'*32
    media.write(media.item('jobs',align)/'spec.json',{'project':project,'kind':'align'})
    monkeypatch.setattr(media,'words',lambda _:dict(revision=1,duration=5,words=[]))
    monkeypatch.setattr(media,'validate_materials',lambda _:None)
    monkeypatch.setattr(media,'queue',lambda spec:spec)
    request=dict(alignment_id=align,words_revision=1)
    result=media.render(media.RenderRequest(**request))
    assert result['options']['music_gain']==.19
    assert result['options']['preset']=='tiktok' and result['options']['subtitles']=='none'
    assert projects.read(project['id'])['revision']==1
    result=media.render(media.RenderRequest(**request,music_gain=.3))
    assert result['options']['music_gain']==.3
    assert projects.read(project['id'])['output']['music_gain']==.3
    assert result['project']['revision']==2
