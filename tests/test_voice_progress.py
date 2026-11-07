import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from voice_progress import observe_generation

def test_progress_observes_tokens_and_restores_on_failure():
    events=[]
    class Head:
        hook=None
        def register_forward_hook(self, callback):
            self.hook=callback
            return SimpleNamespace(remove=lambda:setattr(self,'hook',None))
    head=Head()
    decode=lambda:'audio'
    model=SimpleNamespace(t3=SimpleNamespace(speech_head=head),s3gen=SimpleNamespace(inference=decode))
    with pytest.raises(RuntimeError):
        with observe_generation(model,lambda **v:events.append(v),0,['one two three']):
            head.hook(None,None,None)
            assert model.s3gen.inference()=='audio'
            raise RuntimeError('synthetic')
    assert head.hook is None and model.s3gen.inference is decode
    assert [e['stage'] for e in events]==['synthesizing','synthesizing','decoding']
    assert events[1]['tokens']==1
    assert 0<=events[1]['fraction']<1
    assert events[1]['eta_seconds'] is None
