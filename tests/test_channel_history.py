import pytest
from ember_video import channel_history as history,projects,project_tracking,social,youtube,media

@pytest.fixture
def library(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(social,'HOME',tmp_path)
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    monkeypatch.setattr(youtube,'channels',lambda:[dict(id='channel-a',title='Channel A'),dict(id='channel-b',title='Channel B')])
    a=projects.create(projects.Project(title='The missing man',language='he',scenes=[projects.Scene(id='a'*32,title='Opening',script='He joined the search for himself.')]))
    b=projects.create(projects.Project(title='Another version',language='ru',scenes=[projects.Scene(id='b'*32,title='Opening',script='A new narration')]))
    def publish(pid,cid,status='published',rid='remote'):
        with social.database() as db:
            import uuid
            social.save(db,dict(id=uuid.uuid4().hex,project_id=pid,channel_id=cid,platform='youtube',status=status,remote_id=rid,title='Publication title',language='he',video_job_id='c'*32,url='https://www.youtube.com/watch?v=fixture'))
    return a,b,publish

def test_history_is_retroactive_and_multichannel_without_render_changes(library):
    a,b,publish=library
    publish(a['id'],'channel-a');publish(a['id'],'channel-b','scheduled')
    for cid in ('channel-a','channel-b'):
        result=history.listing(channel_id=cid,offset=0,limit=10)
        assert result['total']==1 and result['items'][0]['project_id']==a['id']
        assert len(result['items'][0]['labels'])==2
    assert projects.read(a['id'])==a
    assert project_tracking.read(a['id'])['labels']==[]
    summary=next(p for p in project_tracking.summaries([]) if p['id']==a['id'])
    assert len(summary['labels'])==2 and len(summary['publications'])==2

def test_drafts_unknown_and_missing_remote_id_never_claim_uploaded(library):
    a,b,publish=library
    publish(a['id'],'channel-a','draft','');publish(a['id'],'channel-a','unknown','')
    publish(a['id'],'channel-a','published','')
    result=history.listing(channel_id='channel-a',offset=0,limit=10)['items'][0]
    assert not result['labels'] and not any(x['upload_confirmed'] for x in result['publications'])
    assert result['project_id']==a['id'] # Proposed/uncertain uploads still prevent lost history.

def test_unpublished_labels_search_language_and_pagination(library):
    a,b,publish=library
    project_tracking.update(a['id'],project_tracking.Update(revision=0,labels=[project_tracking.Label(platform='youtube',name='Channel A',channel_id='channel-a')]))
    result=history.listing(channel_id='channel-a',query='SEARCH himself',language='he',offset=0,limit=1)
    assert result['total']==1 and not result['items'][0]['publications']
    assert history.listing(channel_id='channel-a',language='ru',offset=0,limit=10)['total']==0
    assert history.listing(offset=0,limit=1)['next_offset']==1
    assert history.listing(offset=1,limit=1)['next_offset'] is None
    assert history.listing(offset=0,limit=1)['external_uploads_included'] is False
