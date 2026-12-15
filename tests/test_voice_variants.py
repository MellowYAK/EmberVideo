import json
from ember_video.voice_pronunciation import apply
from ember_video.voice_processing import effective,save

def test_word_priority_and_non_recursive_letters():
    assert apply('Галина Город',{'Галина':'Алина'},{'Г':'א','א':'x'})=='Алина אород'
    assert apply('Галина галина',{'Галина':'Алина'})=='Алина галина'

def test_variant_preserves_source_and_settings(tmp_path,monkeypatch):
    from ember_video import voice_engine as engine,voice_server as server
    monkeypatch.setattr(engine,'HOME',tmp_path);monkeypatch.setattr(server,'HOME',tmp_path)
    source='voice_'+'a'*24;folder=tmp_path/'voices';folder.mkdir()
    (folder/(source+'.json')).write_text(json.dumps({'id':source,'name':'Original','language':'ru'}))
    (folder/(source+'.wav')).write_bytes(b'fixture')
    save(tmp_path,source,{'speed':1.1,'instructions':'user notes','pronunciations':{'Галина':'Алина'}})
    result=server.create_variant(source,server.VoiceVariant(name='Variation'))
    assert result['source_name']=='Original' and result['source_voice_id']==source
    assert engine.reference(result['id'])==str(folder/(source+'.wav'))
    assert not (folder/(result['id']+'.wav')).exists()
    assert effective(tmp_path,result['id'])['instructions']=='user notes'
    save(tmp_path,result['id'],{'speed':.9})
    assert effective(tmp_path,source)['speed']==1.1

def test_request_rules_override_saved_without_changing_original(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from ember_video import voice_server as server
    monkeypatch.setattr(server,'HOME',tmp_path)
    monkeypatch.setattr(server.pool,'submit',lambda *args:None)
    save(tmp_path,'general',{'pronunciations':{'A':'B','C':'D'},'letter_rules':{'x':'y'}})
    c=TestClient(server.app)
    r=c.post('/jobs',headers={'x-ember-request':'1'},data={'spec':json.dumps({'text':'A C x','voice':'general','pronunciations':{'A':'E'}})})
    assert r.status_code==200
    spec=json.loads((tmp_path/'jobs'/r.json()['id']/'spec.json').read_text())
    assert spec['text']=='A C x' and spec['pronunciations']=={'A':'E','C':'D'}
    assert spec['letter_rules']=={'x':'y'}
