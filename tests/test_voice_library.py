import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import voice_engine as v

def test_real_library_and_source_integrity():
    entries=[p for p in v.profiles() if p['id'].startswith('library_')]
    assert len(entries)==34
    assert len({p['sha256'] for p in entries})==34
    assert sum(p['language']=='en' and p['gender']=='female' for p in entries)==4
    assert sum(p['language']=='en' and p['gender']=='male' for p in entries)==4
    for p in entries:
        assert hashlib.sha256(Path(v.reference(p['id'])).read_bytes()).hexdigest()==p['sha256']
    assert all(value==(0,1) for value in v.PRESETS.values())

def test_language_and_role_routing(tmp_path,monkeypatch):
    monkeypatch.setattr(v,'HOME',tmp_path)
    assert v.resolve_voice('warrior','en')=='library_joe'
    assert v.resolve_voice('witch','en')=='library_kathleen'
    assert v.resolve_voice('narrator','ru')=='library_dmitri'
    assert v.resolve_voice('warrior','ru')=='library_denis'
    assert v.resolve_voice('witch','he')=='library_fleurs_he_il_female'
    assert v.resolve_voice('warrior','he')=='library_fleurs_he_il_male'
    assert v.resolve_voice('library_golos_ru_06','ru')=='library_golos_ru_06'
    assert v.resolve_voice('general','he')=='general'
    assert v.resolve_voice('library_kathleen','en')=='library_kathleen'

def test_reference_endpoint_and_categories():
    from fastapi.testclient import TestClient
    import voice_server
    c=TestClient(voice_server.app)
    assert c.get('/voices/library_joe/reference').status_code==200
    assert c.get('/voices/library_missing/reference').status_code==404
    assert c.get('/voices/general/reference').status_code==404
    assert len(c.get('/voice-categories').json())==len(v.CATEGORIES)


def test_library_classification_edit_persists(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    import voice_server
    monkeypatch.setattr(v,'HOME',tmp_path)
    monkeypatch.setattr(voice_server,'HOME',tmp_path)
    c=TestClient(voice_server.app)
    r=c.post('/voices/library_joe',json=dict(name='QA',language='en',category='warrior',gender='male'),headers={'x-ember-request':'1'})
    assert r.status_code==200
    assert v.resolve_voice('warrior','en')=='library_joe'
    assert next(p for p in v.profiles() if p['id']=='library_joe')['category']=='warrior'
    assert c.get('/voices/library_joe/reference').status_code==200


def test_ten_russian_male_sources_are_distinct():
    entries=[x for x in json.loads((v.LIBRARY/'manifest.json').read_text(encoding='utf-8')) if x['id'].startswith('library_cv17_ru_male_')]
    assert len(entries)==10
    assert len({x['speaker_id_sha256'] for x in entries})==10
    assert all(x['gender']=='male' and x['language']=='ru' and x['license']=='CC0-1.0' for x in entries)
    assert all(5<=x['reference_seconds']<=12 for x in entries)
