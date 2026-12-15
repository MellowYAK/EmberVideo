import sys,json
from pathlib import Path
from types import SimpleNamespace
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from voice_profiles import PROFILES,decoder_profile
from voice_processing import Processing

def test_numbered_profiles_restore_decoder_after_failure():
 calls=[]
 def original(**kwargs):calls.append(kwargs);return 1
 model=SimpleNamespace(s3gen=SimpleNamespace(inference=original))
 for quality,p in PROFILES.items():
  assert Processing(quality=quality).quality==quality
  with pytest.raises(RuntimeError):
   with decoder_profile(model,quality):
    assert model.s3gen.inference()==1
    assert calls[-1].get('n_cfm_timesteps')==p['steps']
    raise RuntimeError('synthetic')
  assert model.s3gen.inference is original

def test_restore_saved_baseline(tmp_path,monkeypatch):
 from fastapi.testclient import TestClient
 import voice_server as server
 monkeypatch.setattr(server,'HOME',tmp_path)
 source=tmp_path/'presets'/'baseline-01-20261019';source.mkdir(parents=True)
 saved={'global':{'speed':1.05},'voices':{'qa':{'pitch':1}}}
 (source/'processing.json').write_text(json.dumps(saved))
 c=TestClient(server.app)
 assert c.post('/processing/restore-baseline',json={},headers={'x-ember-request':'1'}).json()==saved
 assert json.loads((tmp_path/'processing.json').read_text())==saved
 assert json.loads((source/'processing.json').read_text())==saved
