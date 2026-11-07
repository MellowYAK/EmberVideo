from types import SimpleNamespace
from ember_video.voice_cosy_cache import conditioning


class Model:
    def __init__(self):
        self.frontend = SimpleNamespace(spk2info={'builtin': {}})
        self.calls = []

    def add_zero_shot_spk(self, text, path, ident):
        self.calls.append((text, path))
        self.frontend.spk2info[ident] = {'prompt_text': text}


def test_reuse_preserves_emotion_and_invalidates_changed_reference(tmp_path):
    ref = tmp_path / 'voice.wav'; ref.write_bytes(b'fixture')
    model = Model()
    neutral, hit = conditioning(model, ref, 'neutral')
    assert not hit
    assert conditioning(model, ref, 'neutral') == (neutral, True)
    happy, hit = conditioning(model, ref, 'happy')
    assert not hit and happy != neutral
    assert model.frontend.spk2info[happy]['prompt_text'] == 'happy'
    ref.write_bytes(b'changed reference')
    changed, hit = conditioning(model, ref, 'neutral')
    assert not hit and changed != neutral
    assert len(model.calls) == 3


def test_bounded_cache_is_per_model_and_keeps_builtin_speakers(tmp_path):
    ref = tmp_path / 'voice.wav'; ref.write_bytes(b'fixture')
    model = Model()
    first, _ = conditioning(model, ref, 'one', limit=2)
    conditioning(model, ref, 'two', limit=2)
    conditioning(model, ref, 'three', limit=2)
    assert first not in model.frontend.spk2info
    assert len(model._ember_conditioning) == 2
    assert 'builtin' in model.frontend.spk2info
    assert not conditioning(Model(), ref, 'three')[1]
