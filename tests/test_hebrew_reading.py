"""Hebrew voices without their own settings read connected sentences."""
import json
import pytest
from ember_video import voice_hebrew
from ember_video import voice_processing as vp

MINE='voice_'+'a'*24
RUSSIAN='voice_'+'b'*24

@pytest.fixture
def home(tmp_path,monkeypatch):
    (tmp_path/'voices').mkdir()
    for ident,language in ((MINE,'he'),(RUSSIAN,'ru')):
        (tmp_path/'voices'/(ident+'.json')).write_text(json.dumps(dict(id=ident,language=language)),encoding='utf-8')
    monkeypatch.setattr(voice_hebrew,'available',lambda name,home:True)
    return tmp_path

def picked(home,voice):
    value=vp.effective(home,voice)
    return {k:value[k] for k in vp.HEBREW_READING}

@pytest.mark.parametrize('voice',['general','library_fleurs_he_il_male',MINE])
def test_hebrew_voice_without_settings_reads_connected(home,voice):
    assert picked(home,voice)==vp.HEBREW_READING

def test_other_languages_keep_general_settings(home):
    assert picked(home,RUSSIAN)==dict(hebrew_frontend='dicta',phrasing='legacy',quality='fast')

def test_saved_voice_settings_win(home):
    own={**vp.Processing().model_dump(),'speed':1.2}
    vp.save(home,MINE,own)
    assert vp.effective(home,MINE)==own

def test_changed_general_setting_wins(home):
    vp.save(home,'global',{**vp.Processing().model_dump(),'quality':'super_fast','speed':1.1})
    value=vp.effective(home,'general')
    assert (value['quality'],value['phrasing'],value['speed'])==('super_fast','narrative',1.1)

def test_missing_phonikud_keeps_dicta(home,monkeypatch):
    monkeypatch.setattr(voice_hebrew,'available',lambda name,home:False)
    assert picked(home,'general')==dict(hebrew_frontend='dicta',phrasing='narrative',quality='quality')

def test_defaults_are_not_written_as_saved_settings(home):
    vp.effective(home,'general')
    assert vp.read(home)=={'global':{},'voices':{}}

# Profiles chosen for one recording

@pytest.fixture
def server(home,monkeypatch):
    from ember_video import voice_server,voice_models,voice_engine
    rows=[dict(id='general',language='he'),dict(id=MINE,language='he',name='Mine'),dict(id=RUSSIAN,language='ru',name='Russian')]
    monkeypatch.setattr(voice_server,'HOME',home);monkeypatch.setattr(voice_server,'profiles',lambda:rows)
    monkeypatch.setattr(voice_models,'validate',lambda *a,**k:None)
    monkeypatch.setattr(voice_engine,'reference',lambda *a:'fixture.wav')
    return voice_server

def prepared(server,**spec):
    body,turns=server.prepare_job(json.dumps({'mode':'tts','language':'he','voice':MINE,'text':'שלום',**spec}))
    return {k:getattr(body,k) for k in vp.HEBREW_READING},turns

def test_recording_uses_b_unless_a_is_requested(server):
    assert prepared(server)[0]==vp.HEBREW_PROFILES['B']
    assert prepared(server,hebrew_profile='A')[0]==vp.HEBREW_PROFILES['A']

def test_requested_profile_wins_over_saved_settings_without_changing_them(server,home):
    vp.save(home,MINE,{**vp.Processing().model_dump(),'speed':1.2})
    before=vp.read(home)
    assert prepared(server)[0]==vp.HEBREW_PROFILES['A']
    body,_=server.prepare_job(json.dumps(dict(language='he',voice=MINE,text='שלום',hebrew_profile='B')))
    assert body.phrasing=='narrative' and body.speed==1.2
    assert vp.read(home)==before

def test_explicit_settings_are_kept_and_the_rest_is_natural(server):
    assert prepared(server,use_saved=False,quality='super_fast')[0]=={**vp.HEBREW_READING,'quality':'super_fast'}
    assert prepared(server,use_saved=False,phrasing='legacy')[0]['phrasing']=='legacy'

def test_russian_voice_speaking_hebrew_is_natural_but_russian_is_unchanged(server):
    assert vp.effective(server.HOME,RUSSIAN,'he')['phrasing']=='narrative'
    assert prepared(server,voice=RUSSIAN,language='ru',hebrew_profile='B')[0]==vp.HEBREW_PROFILES['A']

def test_profile_applies_to_every_speaker(server):
    _,turns=prepared(server,text='[voice=Mine]שלום[voice=Mine]להתראות',hebrew_profile='A')
    assert len(turns)==2 and all(t['phrasing']=='legacy' for t in turns)

def test_mcp_passes_profile_and_leaves_default_to_the_studio(tmp_path,monkeypatch):
    from ember_video import auth,gateway
    monkeypatch.setattr(auth,'HOME',tmp_path);monkeypatch.setattr(gateway,'HOME',tmp_path);calls=[]
    def request(path,data=None,**kw):
        if path=='/voices':return [{'id':'fixture'}]
        if path=='/processing':return {'global':{},'voices':{}}
        calls.append(data);return {'id':'b'*24}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    gateway.create_audio('hebrew-profile-1','שלום','fixture','he')
    assert 'hebrew_profile' not in calls[-1] and calls[-1]['use_saved']
    gateway.create_audio('hebrew-profile-2','שלום','fixture','he',hebrew_profile='A')
    assert calls[-1]['hebrew_profile']=='A'
    gateway.create_audio('hebrew-profile-3','שלום','fixture','he',hebrew_profile='A',delivery_settings={'expression':.3})
    assert calls[-1]['hebrew_profile']=='A' and not set(vp.HEBREW_READING)&set(calls[-1])
    gateway.create_audio('hebrew-profile-4','Hello','fixture','en',hebrew_profile='A')
    assert 'hebrew_profile' not in calls[-1]
    assert 'hebrew_profile' in gateway.t('hebrew_profile_tool')
