import pytest
from fastapi import HTTPException
from ember_video import projects,media,clip_review as r

@pytest.fixture
def setup(monkeypatch,tmp_path):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    ident='a'*32;folder=media.item('clips',ident);folder.mkdir(parents=True)
    media.write(folder/'meta.json',dict(id=ident,duration=1000,source_url='https://www.youtube.com/watch?v=abcdefghijk'))
    monkeypatch.setattr(r,'sheet',lambda ident,start,end:(None,dict(review_key='fixture')))
    project=projects.create(projects.Project(title='fixture',scenes=[projects.Scene(id='b'*32,title='scene',duration=5)],output={'preset':'youtube'}))
    return ident,project

def args(project,**kw):
    return r.Placement(project_id=project['id'],revision=project['revision'],scene_id='b'*32,start=650,end=660,**kw)

def review(ident,decision='accepted',**kw):
    return r.feedback(ident,r.Feedback(expected='event',observed='visible action',decision=decision,start=650,end=660,**kw))

def test_range_review_and_project_snapshot(setup):
    ident,p=setup
    with pytest.raises(HTTPException):r.place(ident,args(p))
    review(ident,context_status='corroborated',context_note='source comparison',evidence_urls=['https://example.org/report'])
    result=r.place(ident,args(p,preset='youtube_shorts',speed=2,volume=.3))
    scene=result['project']['scenes'][0]
    assert scene['clip_start']==650 and scene['clip_end']==660
    assert scene['clip_volume']==.3 and scene['clip_speed']==2 and not scene['clip_loop']
    assert scene['clip_review']['evidence_urls']==['https://example.org/report']
    assert result['project']['output']['preset']=='youtube_shorts'
    assert projects.workspace(p['id'])['assets'][0]['kind']=='clip'
    with pytest.raises(HTTPException) as error:r.place(ident,args(p))
    assert error.value.status_code==409

@pytest.mark.parametrize('decision,context',[('rejected','unverified'),('uncertain','unverified'),('accepted','contradicted')])
def test_negative_latest_review_prevents_placement(setup,decision,context):
    ident,p=setup;review(ident)
    review(ident,decision,context_status=context)
    with pytest.raises(HTTPException):r.place(ident,args(p))
    assert not projects.read(p['id'])['scenes'][0]['clip_id']

def test_changed_range_and_short_clip_rejected(setup):
    ident,p=setup;review(ident)
    body=args(p);body.end=659
    with pytest.raises(HTTPException):r.place(ident,body)
    review_short=r.Feedback(expected='event',observed='action',decision='accepted',start=650,end=652)
    r.feedback(ident,review_short);body.end=652
    with pytest.raises(HTTPException):r.place(ident,body)

def test_invalid_evidence_url_rejected(setup):
    ident,_=setup
    with pytest.raises(HTTPException):review(ident,evidence_urls=['javascript:alert(1)'])
    with pytest.raises(HTTPException):review(ident,context_status='corroborated')
