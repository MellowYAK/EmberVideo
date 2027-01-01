"""A prepared voice carries its description, settings and profiles, and is ready to use elsewhere."""
import json,zipfile
import pytest
from fastapi import HTTPException
from ember_video import voice_packs as packs,voice_processing as vp,voice_settings_profiles as profiles

MINE='voice_'+'a'*24
OTHER='voice_'+'c'*24
REVISION='voice_'+'d'*24
FULL=dict(tagline={'en':'Warm storyteller','he':'מספר סיפורים חם'},description={'en':'Good for long stories.'},uses=['story','calm'],tags=['warm'],gender='male')

def voice(base,ident,**extra):
    folder=base/'voices';folder.mkdir(parents=True,exist_ok=True)
    (folder/(ident+'.json')).write_text(json.dumps(dict(id=ident,name='Voice '+ident[-1],language='he',category='narrator',source_names=['private.wav'],**extra)),encoding='utf-8')
    (folder/(ident+'.wav')).write_bytes(b'old '+ident.encode())

@pytest.fixture
def base(tmp_path,monkeypatch):
    home=tmp_path/'one';monkeypatch.setattr(packs,'home',lambda:home)
    voice(home,MINE,**FULL,share_permission=True);voice(home,OTHER,share_permission=True);return home

def test_voice_is_ready_to_use_on_another_computer(base,tmp_path):
    vp.save(base,MINE,{**vp.Processing().model_dump(),**vp.HEBREW_READING,'speed':1.1,'instructions':'private'})
    settings=vp.effective(base,MINE);profiles.create(base,MINE,'Story',shared=True);profiles.create(base,MINE,'Draft')
    packs.voice_groups.assign(base,MINE,group='Mike',variation='calm')
    made=packs.share_many(packs.ShareMany(permission=True))
    assert [r['id'] for r in made['ready']]==[MINE] and made['uploaded'] is False
    row=json.loads((base/'shared-voices'/'voice-catalog.json').read_text(encoding='utf-8'))['voices'][0]
    assert row['uses']==['story','calm'] and row['hebrew_profile']=='B' and row['best_engine']=='chatterbox' and row['profiles']==['Story']
    target=tmp_path/'two';packs.unpack(base/'shared-voices'/(MINE+'.zip'),row,target)
    got=json.loads((target/'voices'/(MINE+'.json')).read_text(encoding='utf-8'))
    for key in ('tagline','description','uses','tags'):assert got[key]==FULL[key]
    assert row['group']=='Mike' and packs.voice_groups.load(target)[MINE]=={'group':'Mike','variation':'calm'}
    assert 'share_permission' not in got and 'source_names' not in got
    expected={**settings,'instructions':''}
    assert vp.effective(target,MINE)==expected
    assert [p['name'] for p in profiles.load(target)]==['Story']

def test_incomplete_voice_is_skipped_and_explained(base):
    made=packs.share_many(packs.ShareMany(permission=True))
    assert made['skipped']==[dict(id=OTHER,name='Voice c',missing=['tagline','description','uses','tags','gender'],error='')]
    with pytest.raises(HTTPException) as error:packs.share(OTHER,packs.Share(permission=True))
    assert error.value.status_code==400

def test_nothing_is_prepared_without_permission(base):
    with pytest.raises(HTTPException):packs.share_many(packs.ShareMany())
    voice(base,MINE,**FULL)
    assert packs.share_many(packs.ShareMany(permission=True))['ready']==[]

def test_edited_voice_is_sent_with_its_newest_recording(base):
    voice(base,REVISION,hidden=True);voice(base,MINE,**FULL,reference_revision=REVISION)
    packs.share_many(packs.ShareMany(permission=True,voices=[MINE]))
    with zipfile.ZipFile(base/'shared-voices'/(MINE+'.zip')) as z:assert z.read('reference.wav')==b'old '+REVISION.encode()

def test_bad_catalog_details_are_dropped():
    from ember_video.voice_meta import clean
    assert clean(dict(uses=['hack'],tags=['x'*99],tagline={'xx':'a'},description={'en':'ok','ru':''}))=={'description':{'en':'ok'}}
