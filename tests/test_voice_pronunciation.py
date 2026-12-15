import pytest
from scripts.voice_pronunciation import apply,validate

def test_aliases_are_literal_whole_words_and_do_not_cascade():
    text="ג׳ובס ופייג׳ Jobs Jobsworth"
    assert apply(text,{'ג׳ובס':'Jobs','Jobs':'Steve'})=="Jobs ופייג׳ Steve Jobsworth"
    assert text=="ג׳ובס ופייג׳ Jobs Jobsworth"

@pytest.mark.parametrize('rules',[{'':'Jobs'},{'Jobs':''},{'Jobs':'[sad]'},{'x':'a'*101},{str(i):'a' for i in range(33)}])
def test_reject_invalid_aliases(rules):
    with pytest.raises(ValueError):validate(rules)

def test_job_stores_original_text_and_pronunciations(tmp_path,monkeypatch):
    import sys,json
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    import voice_server as panel
    from fastapi.testclient import TestClient
    monkeypatch.setattr(panel,'HOME',tmp_path)
    submitted=[]
    monkeypatch.setattr(panel.pool,'submit',lambda *args:submitted.append(args))
    result=TestClient(panel.app).post('/jobs',headers={'x-ember-request':'1'},data={'spec':json.dumps({'text':'ג׳ובס','pronunciations':{'ג׳ובס':'Jobs'}})})
    assert result.status_code==200
    assert submitted[0][2]['text']=='ג׳ובס'
    assert submitted[0][2]['pronunciations']=={'ג׳ובס':'Jobs'}
