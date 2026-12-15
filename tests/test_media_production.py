import json
import numpy as np
import pytest
import soundfile as sf
from fastapi import HTTPException
from ember_video import media, music, social
from ember_video.media_options import OutputSettings, dimensions
from ember_video.media_mix import mix


@pytest.mark.parametrize('preset,size', [('youtube',(1920,1080)),('tiktok',(1080,1920)),('instagram_feed',(1080,1350)),('instagram_square',(1080,1080))])
def test_dimensions(preset,size):
    assert dimensions(OutputSettings(preset=preset,resolution=1080).model_dump())==size


def test_music_filters_archive_and_revision(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path)
    monkeypatch.setattr(music,'STORE',tmp_path)
    ident='a'*32
    data=dict(music.Track(name='fixture',culture='Caucasus',occasion='wedding',tags=['fast']).model_dump(),id=ident,duration=5,revision=1,archived=False)
    media.write(media.item('music',ident)/'meta.json',data)
    assert music.search(culture='Caucasus',occasion='wedding')
    assert not music.search(culture='Caucasus',occasion='funeral')
    assert not music.search(tags=['missing'])
    music.archive(ident,music.Archive(revision=1))
    assert not music.search() and len(music.search(archived=True))==1
    with pytest.raises(HTTPException):music.archive(ident,music.Archive(revision=1))
    music.archive(ident,music.Archive(revision=2,archived=False))
    assert music.read_track(ident)['revision']==3


def test_music_favorites_category_and_legacy_update_preserve_audio(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path)
    monkeypatch.setattr(music,'STORE',tmp_path)
    ident='c'*32;folder=media.item('music',ident)
    metadata=dict(music.Track(name='Original',category='Cinematic').model_dump(),id=ident,duration=5,revision=1,archived=False)
    media.write(folder/'meta.json',metadata);(folder/'audio.wav').write_bytes(b'preserved audio')
    music.favorite(ident,music.Favorite(revision=1,favorite=True))
    with pytest.raises(HTTPException):music.favorite(ident,music.Favorite(revision=1,favorite=False))
    # Older callers omit the new fields; do not silently clear them.
    music.update(ident,music.Track(name='Renamed',tags=['OLDWEB'],genre='Jazz',revision=2))
    row=music.search(favorites_only=True,category='cinematic')[0]
    assert row['name']=='Renamed' and row['favorite'] and row['tags']==['OLDWEB']
    assert music.facets()['category']==['Cinematic']
    music.archive(ident,music.Archive(revision=3))
    assert not music.search(favorites_only=True)
    assert music.search(archived=True,favorites_only=True)[0]['id']==ident
    music.archive(ident,music.Archive(revision=4,archived=False))
    assert (folder/'audio.wav').read_bytes()==b'preserved audio'


def test_music_timeline_switches_tracks_gain_and_preserves_narration(tmp_path,monkeypatch):
    from ember_video.media_options import MusicSegment
    from pydantic import ValidationError
    monkeypatch.setattr(media,'STORE',tmp_path)
    ids=['d'*32,'e'*32]
    for ident,level in zip(ids,[.2,.4]):
        folder=media.item('music',ident);folder.mkdir(parents=True)
        sf.write(folder/'audio.wav',np.full((48000,2),level),24000,subtype='FLOAT')
        media.write(folder/'meta.json',dict(id=ident,duration=2))
    narration=np.full(96000,.1,dtype=np.float32);copy=narration.copy()
    segments=[dict(music_id=ids[0],start=0,end=2,gain=.5,fade=0),dict(music_id=ids[1],start=2,end=4,gain=.25,fade=0)]
    result=mix(narration,dict(music_segments=segments,ducking=0),dict(id=ids[1],duration=2))
    assert result.shape==(96000,2) and np.array_equal(narration,copy)
    assert np.allclose(result,.2) # Legacy global track must not also play.
    segments[1]['start']=3
    result=mix(narration,dict(music_segments=segments,ducking=0))
    assert np.allclose(result[48000:72000],.1) # Explicit gap keeps voice only.
    with pytest.raises(ValidationError):MusicSegment(music_id=ids[0],start=3,end=2)


def test_mix_preserves_timing_ducks_and_does_not_mutate_source(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path)
    ident='a'*32;folder=media.item('music',ident);folder.mkdir(parents=True)
    sf.write(folder/'audio.wav',np.ones((24000,2))*.1,24000)
    voice=np.zeros(48000,dtype=np.float32);voice[12000:24000]=.1
    original=voice.copy()
    options=dict(music_gain=1,narration_gain=1,music_fade=0,ducking=.8,music_loop=True)
    result=mix(voice,options,dict(id=ident,duration=1))
    assert result.shape==(48000,2) and np.array_equal(original,voice)
    assert result[13000,0]-.1<result[5000,0]/2
    assert np.max(np.abs(mix(voice*20,options)))<=.981


def test_social_stays_disconnected_and_tracks_idempotent_reply(tmp_path,monkeypatch):
    from ember_video import youtube
    monkeypatch.setattr(youtube,'HOME',tmp_path)
    monkeypatch.setattr(social,'HOME',tmp_path)
    monkeypatch.setattr(social,'ADAPTERS',{})
    assert all(not row['connected'] for row in social.connections())
    data=dict(id='b'*32,platform='youtube',status='draft',video_job_id='c'*32,include_captions=True)
    with social.database() as db:social.save(db,data)
    with pytest.raises(HTTPException) as caught:social.publish(data['id'])
    assert caught.value.status_code==409
    class Fake:
        calls=0
        def publish(self,*args):return dict(remote_id='remote',url='https://example.invalid')
        def comments(self,*args):return dict(comments=[dict(id='comment',text='fixture')])
        def reply(self,*args):self.calls+=1;return dict(id='reply')
    adapter=Fake();social.ADAPTERS['youtube']=adapter
    assert social.publish(data['id'])['status']=='published'
    social.sync_comments(data['id'])
    body=social.Reply(request_id='test-reply',comment_id='comment',text='fixture')
    assert social.reply(data['id'],body)==social.reply(data['id'],body)
    assert adapter.calls==1 and len(social.comments(data['id'])['replies'])==1


def test_unknown_publication_never_retries(tmp_path,monkeypatch):
    monkeypatch.setattr(social,'HOME',tmp_path)
    class Failing:
        calls=0
        def publish(self,*args):self.calls+=1;raise TimeoutError()
    adapter=Failing();monkeypatch.setattr(social,'ADAPTERS',{'youtube':adapter})
    data=dict(id='d'*32,platform='youtube',status='draft',video_job_id='c'*32,include_captions=False)
    with social.database() as db:social.save(db,data)
    for _ in range(2):
        with pytest.raises(HTTPException):social.publish(data['id'])
    assert adapter.calls==1
