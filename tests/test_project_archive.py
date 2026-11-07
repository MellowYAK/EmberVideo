import pytest
from fastapi import HTTPException
from ember_video import projects, media

def test_archive_selection(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, 'STORE', tmp_path/'projects')
    monkeypatch.setattr(media, 'STORE', tmp_path/'media')
    rows = [projects.create(projects.Project(title=name)) for name in ('a','b','c')]
    a,b,c = [row['id'] for row in rows]
    batch = projects.ArchiveSelection(revisions={a:1,b:1})
    status = media.STORE/'jobs'/'job'/'status.json'
    projects.write_json(status, {'project_id':b,'status':'running'})
    with pytest.raises(HTTPException) as error:
        projects.archive_selected(batch)
    assert error.value.status_code == 409
    projects.write_json(status, {'project_id':b,'status':'ready'})
    with pytest.raises(HTTPException):
        projects.archive_selected(projects.ArchiveSelection(revisions={a:1,b:2}))
    assert len(projects.listing()) == 3
    assert projects.archive_selected(batch)['archived'] == [a,b]
    assert [row['id'] for row in projects.listing()] == [c]
    archive, = (tmp_path/'removed-projects').iterdir()
    assert (archive/a/'versions/1.json').exists() and (archive/(b+'.json')).exists()


def test_chat_archive_validates_and_uses_existing_endpoint(monkeypatch):
    from ember_video import gateway
    calls=[]
    def request(path,data):
        calls.append((path,data))
        return {'archived':list(data['revisions'])}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    ids={'a'*32:3,'b'*32:1}
    assert gateway.archive_media_projects(ids)=={'archived':list(ids)}
    assert calls==[('/projects/archive/selected',{'revisions':ids})]
    for invalid in ({},{'../bad':1},{'a'*32:0},{'a'*32:True}):
        with pytest.raises(ValueError):gateway.archive_media_projects(invalid)
    assert len(calls)==1
    tool=gateway.mcp._tool_manager.get_tool('archive_media_projects')
    assert tool.annotations.destructiveHint and not tool.annotations.readOnlyHint
