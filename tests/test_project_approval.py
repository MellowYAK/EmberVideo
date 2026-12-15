import pytest
from fastapi import HTTPException
from ember_video import projects,media,social

def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    monkeypatch.setattr(social,'HOME',tmp_path/'social')
    monkeypatch.setattr(social,'ADAPTERS',{'youtube':object()})
    project=projects.create(projects.Project(title='first'))
    for jid in ('a'*32,'b'*32):
        media.write(media.item('jobs',jid)/'spec.json',dict(project=project))
        media.write(media.item('jobs',jid)/'status.json',dict(kind='render',status='ready'))
        (media.item('jobs',jid)/'output.mp4').write_bytes(jid.encode())
    return project

def test_latest_approved_not_latest_render_and_draft_pinned(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    body=dict(project_id=p['id'],platform='youtube',title='fixture')
    with pytest.raises(HTTPException):social.create(social.Draft(**body))
    projects.approve_video(p['id'],projects.VideoApproval(video_job_id='a'*32))
    draft=social.create(social.Draft(**body))
    assert draft['video_job_id']=='a'*32
    assert projects.workspace(p['id'])['approved_video']['video_job_id']=='a'*32
    with pytest.raises(HTTPException):social.create(social.Draft(**body,video_job_id='b'*32))
    projects.approve_video(p['id'],projects.VideoApproval(video_job_id='b'*32))
    monkeypatch.setattr(social,'ADAPTERS',{'youtube':object()})
    with pytest.raises(HTTPException):social.publish(draft['id'])
    with social.database() as db:assert social.load(db,draft['id'])['status']=='draft'
    assert social.create(social.Draft(**body))['video_job_id']=='b'*32

def test_publish_uses_approved_file_without_download(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    projects.approve_video(p['id'],projects.VideoApproval(video_job_id='a'*32))
    class Fake:
        def publish(self,draft,path,subtitles):
            assert path.read_bytes()==('a'*32).encode()
            return dict(remote_id='fixture')
    monkeypatch.setattr(social,'ADAPTERS',{'youtube':Fake()})
    draft=social.create(social.Draft(project_id=p['id'],platform='youtube',title='fixture'))
    assert social.publish(draft['id'])['status']=='published'

def test_versions_restore_and_hash_validation(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    projects.approve_video(p['id'],projects.VideoApproval(video_job_id='a'*32))
    projects.save(p['id'],projects.Project(title='second',revision=1))
    restored=projects.restore(p['id'],projects.Restore(version=1,revision=2))
    assert restored['title']=='first' and restored['revision']==3
    assert [v['revision'] for v in projects.workspace(p['id'])['versions']]==[3,2,1]
    assert projects.approved_video(p['id'])['video_job_id']=='a'*32
    (media.item('jobs','a'*32)/'output.mp4').write_bytes(b'changed')
    with pytest.raises(HTTPException):projects.approved_video(p['id'])
    with pytest.raises(HTTPException):projects.restore(p['id'],projects.Restore(version=1,revision=2))

def test_cannot_approve_other_project_and_assets_deduplicate(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    other=projects.create(projects.Project(title='other'))
    with pytest.raises(HTTPException):projects.approve_video(other['id'],projects.VideoApproval(video_job_id='a'*32))
    media.write(media.item('assets','c'*32)/'meta.json',{'name':'fixture'})
    ref=projects.AssetReference(kind='image',asset_id='c'*32)
    projects.attach_asset(p['id'],ref);projects.attach_asset(p['id'],ref)
    assert len(projects.workspace(p['id'])['assets'])==1
