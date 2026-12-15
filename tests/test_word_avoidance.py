import json
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from ember_video import word_avoidance as w
from ember_video.voice_script import prepare


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(w,'STORE',tmp_path/'policy.json')
    app=FastAPI();app.include_router(w.router)
    return TestClient(app)


def config(*rules,enabled=True):
    return w.Policy(revision=0,enabled=enabled,rules=[w.Rule(**r) for r in rules])


def test_literal_whole_words_stress_and_punctuation():
    p=config({'term':'мои','replacement':'наши','language':'ru'})
    r=w.transform('МОИ, мо́и! Помои и мой.', 'ru', p)
    assert r['text']=='наши, наши! Помои и мой.'
    assert len(r['matches'])==2
    assert w.transform('мои','en',p)['text']=='мои'


def test_phrase_longest_first_and_tags():
    p=config({'term':'очень плохо','replacement':'неудачно'}, {'term':'плохо','replacement':'трудно'}, {'term':'sad','replacement':''})
    r=w.transform('[sad] Очень   плохо, но плохо. [neutral]','ru',p)
    assert r['text']=='[sad] неудачно, но трудно. [neutral]'


def test_hebrew_marks_and_english_case():
    assert w.transform('שָׁלוֹם עולם','he',config({'term':'שלום','replacement':'היי'}))['text']=='היי עולם'
    assert w.transform('Bad badger','en',config({'term':'bad','replacement':''}))['text']=='badger'


def test_language_specific_tie_and_disabled():
    p=config({'term':'hello','replacement':'generic'}, {'term':'hello','replacement':'local','language':'en'})
    assert w.transform('hello','en',p)['text']=='local'
    p.enabled=False
    assert w.transform('hello','en',p)['text']=='hello'


@pytest.mark.parametrize('rules',[
    [{'term':' '}], [{'term':'[sad]'}], [{'term':'hello','replacement':'[angry]'}],
    [{'term':'foo'},{'term':'FOO'}], [{'term':'foo','replacement':'bar'},{'term':'bar'}],
    [{'term':'foo','replacement':'foo'}], [{'term':'.*'}], [{'term':'x'}]*101,
])
def test_invalid_rules_rejected(rules):
    with pytest.raises(ValidationError): w.Policy(revision=0,rules=rules)


def test_save_conflict_history_preview_and_reopen(client):
    assert client.get('/word-avoidance/policy').json()['revision']==0
    body={'revision':0,'rules':[{'term':'bad','replacement':'good','language':'en'}]}
    assert client.post('/word-avoidance/policy',json=body).status_code==200
    assert client.post('/word-avoidance/policy',json=body).status_code==409
    assert w.read().rules[0].term=='bad'
    assert (w.STORE.parent/'word-avoidance-history/0.json').exists()
    r=client.post('/word-avoidance/preview',json={'text':'Bad day','language':'en'}).json()
    assert r['text']=='good day' and r['revision']==1


@pytest.mark.parametrize('model',['cosyvoice3','espeech_ru','chatterbox','qwen3_1_7b'])
def test_shared_preparation_applies_even_without_saved_settings(client,model):
    w.save(config({'term':'bad','replacement':'good'}))
    spec={'text':'bad day','language':'en','use_saved':False,'model':model}
    assert prepare(spec)['text']=='good day'
    assert spec['text']=='bad day'


def test_empty_speech_rejected_conversion_untouched_and_script_cannot_reintroduce(client):
    w.save(config({'term':'bad'}))
    with pytest.raises(ValueError):prepare({'text':'[sad] bad!','language':'en'})
    assert prepare({'mode':'convert','text':'bad','language':'en'})['text']=='bad'
    script=json.dumps({'version':1,'rules':[{'scope':'word','when':'equals','value':'hello','action':'replace','text':'bad'}]})
    assert prepare({'text':'hello day','language':'en','voice_script':script})['text']=='day'


def test_bilingual_ui_tools_and_all_engine_paths(client):
    root=Path(__file__).resolve().parents[1]
    for lang in ('he','ru'):
        page=client.get('/word-avoidance',params={'lang':lang})
        assert page.status_code==200 and 'id="preview"' in page.text
        catalog=json.loads((root/'app/locales'/f'{lang}.json').read_text(encoding='utf-8'))
        assert catalog['server.video.avoid_guide']
    assert 'innerHTML' not in (root/'ember_video/word_avoidance.js').read_text()
    for name in ('voice_engine','voice_cosy','voice_espeech','voice_qwen'):
        assert 'prepare(spec)' in (root/'ember_video'/f'{name}.py').read_text(encoding='utf-8')
    gateway=(root/'ember_video/gateway.py').read_text(encoding='utf-8')
    for name in ('get_word_avoidance','save_word_avoidance','preview_word_avoidance'):
        assert 'def '+name+'(' in gateway
