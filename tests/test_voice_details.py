"""Editing one library voice changes only the fields that were sent."""
import json
import pytest
from fastapi.testclient import TestClient

MINE='voice_'+'a'*24

@pytest.fixture
def client(tmp_path,monkeypatch):
    from ember_video import voice_server as server,voice_engine as engine
    import sys
    (tmp_path/'voices').mkdir()
    (tmp_path/'voices'/(MINE+'.json')).write_text(json.dumps(dict(id=MINE,name='Mine',language='he',category='general',training_id='x')),encoding='utf-8')
    library=tmp_path/'library';library.mkdir();(library/'joe.mp3').write_bytes(b'x')
    (library/'manifest.json').write_text(json.dumps([dict(id='library_joe',label_key='ui.local_voice.speaker_joe',language='en',category='adult_male',file='joe.mp3')]),encoding='utf-8')
    for module in {engine,sys.modules.get('voice_engine',engine)}:
        monkeypatch.setattr(module,'HOME',tmp_path);monkeypatch.setattr(module,'LIBRARY',library)
    monkeypatch.setattr(server,'HOME',tmp_path)
    test=TestClient(server.app);test.home=tmp_path;return test

def edit(client,vid,**body):return client.post('/voices/'+vid+'/details',json=body,headers={'x-ember-request':'1'})
def voice(client,vid,language='en'):return next(v for v in client.get('/voices',headers={'x-ember-language':language}).json() if v['id']==vid)

def test_move_keeps_every_other_field(client):
    assert edit(client,MINE,category='narrator').status_code==200
    saved=json.loads((client.home/'voices'/(MINE+'.json')).read_text(encoding='utf-8'))
    assert saved==dict(id=MINE,name='Mine',language='he',category='narrator',training_id='x')

def test_tags_are_cleaned_and_replaced(client):
    assert edit(client,MINE,tags=[' calm ','Calm','story  time','']).json()['tags']==['calm','story time']
    assert edit(client,MINE,tags=[]).json()['tags']==[]

@pytest.mark.parametrize('body',[dict(category='unknown'),dict(tags=['x'*31]),dict(tags=[str(i) for i in range(13)]),dict(name='  ')])
def test_wrong_values_are_refused(client,body):
    assert edit(client,MINE,**body).status_code in (400,422)

def test_basic_voice_can_be_tagged_but_stays_hebrew(client):
    assert edit(client,'general',tags=['main']).json()['tags']==['main']
    assert edit(client,'general',language='ru').status_code==400
    assert voice(client,'general')['language']=='he'
    assert client.get('/voices/general/reference').headers['content-type']=='audio/ogg'

def test_supplied_voice_moves_without_freezing_its_name(client):
    edit(client,'library_joe',category='narrator')
    assert 'name' not in voice(client,'library_joe')

def test_stored_russian_default_name_follows_the_language(client):
    from ember_video.i18n import CATALOGS
    default=CATALOGS['ru']['ui.local_voice.speaker_joe']
    (client.home/'library-overrides.json').write_text(json.dumps({'library_joe':{'name':default.lower()+'en'}}),encoding='utf-8')
    assert 'name' not in voice(client,'library_joe')
    edit(client,'library_joe',name='My Joe')
    assert voice(client,'library_joe')['name']=='My Joe'

def test_mcp_edits_tags_and_category(monkeypatch):
    from ember_video import gateway
    calls=[]
    def request(path,data=None,**kw):
        if path=='/voices':return [dict(id=MINE,tags=['story','calm'])]
        calls.append((path,data));return {}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    gateway.edit_voice_details(MINE,category='narrator',add_tags=['new'],remove_tags=['Story'])
    assert calls==[('/voices/'+MINE+'/details',dict(category='narrator',tags=['calm','new']))]
    with pytest.raises(ValueError):gateway.edit_voice_details(MINE)
    with pytest.raises(ValueError):gateway.edit_voice_details('missing',name='x')

def test_text_in_one_language_keeps_the_others(client):
    edit(client,MINE,tagline={'en':'Calm','he':'רגוע'})
    assert edit(client,MINE,tagline={'en':'Warm'}).json()['tagline']=={'en':'Warm','he':'רגוע'}
    assert edit(client,MINE,tagline={'he':''}).json()['tagline']=={'en':'Warm'}
    assert edit(client,MINE,uses=['wrong']).status_code in (400,422)

def test_catalog_says_what_is_missing(client):
    row=next(v for v in client.get('/voice-catalog').json()['voices'] if v['id']==MINE)
    assert row['missing']==['tagline','description','uses','tags','gender']

def test_folder_is_kept_outside_the_voice_file(client):
    from ember_video import voice_server as s
    before=(s.voices_dir(s.HOME)/(MINE+'.json')).read_text(encoding='utf-8')
    row=edit(client,MINE,group='Mike',variation='angry').json()
    assert (row['group'],row['variation'])==('Mike','angry')
    made=client.post('/voice-folders',headers={'x-ember-request':'1'},json=dict(name='Mike B',previous='Mike',voices=[dict(id=MINE)]))
    assert made.status_code==200 and made.json()['voices'][0]['group']=='Mike B'
    data=json.loads((s.voices_dir(s.HOME)/(MINE+'.json')).read_text(encoding='utf-8'))
    assert 'group' not in data and data==json.loads(before)

def test_deleted_voice_can_come_back(client):
    head={'x-ember-request':'1'}
    for vid in (MINE,'library_joe'):
        assert client.post(f'/voices/{vid}/archive',headers=head).status_code==200
        assert vid not in [v['id'] for v in client.get('/voices').json()]
        assert vid in [v['id'] for v in client.get('/deleted-voices').json()]
        assert client.post(f'/voices/{vid}/restore',headers=head).json()['id']==vid
        assert vid in [v['id'] for v in client.get('/voices').json()] and client.post(f'/voices/{vid}/restore',headers=head).status_code==404
