from ember_video.dubbing_asr import bounded_regions

def test_regions_are_bounded_without_gaps():
    assert list(bounded_regions([[2,49],[60,62]]))==[(2,22),(22,42),(42,49),(60,62)]

def test_gpu_lease_and_model_are_released_on_failure(tmp_path,monkeypatch):
    import sys
    from types import SimpleNamespace
    from ember_video import dubbing_asr as a
    from scripts import local_gpu_slot as slot
    import pytest
    calls=[]
    monkeypatch.setattr(a,'prepare_cuda_libraries',lambda home:None)
    monkeypatch.setitem(sys.modules,'ctranslate2',SimpleNamespace(get_cuda_device_count=lambda:1))
    def load(*args,**kw):
        assert kw['device']=='cuda' and kw['compute_type']=='int8_float16'
        return SimpleNamespace(model=SimpleNamespace(unload_model=lambda:calls.append('unload')))
    monkeypatch.setitem(sys.modules,'faster_whisper',SimpleNamespace(WhisperModel=load))
    monkeypatch.setattr(slot,'acquire',lambda **kw:'fixture')
    monkeypatch.setattr(slot,'release',lambda lease:calls.append(lease))
    with pytest.raises(ValueError):
        with a.model('fixture',tmp_path,lambda:None,lambda device:None):raise ValueError()
    assert calls==['unload','fixture']

def test_explicit_language_does_not_run_detection():
    import numpy as np
    from types import SimpleNamespace
    from ember_video.dubbing_languages import transcribe_windows
    calls=[]
    class Model:
        def detect_language(self,**kw):raise AssertionError('must not detect')
        def transcribe(self,wave,**kw):
            calls.append(kw['language'])
            word=SimpleNamespace(start=0,end=1,word='fixture',probability=.9)
            return [SimpleNamespace(no_speech_prob=0,words=[word])],None
    words,detections=transcribe_windows(Model(),np.zeros(32000),[],[],lambda:None,lambda x:None,language='he')
    assert calls==['he'] and words[0]['language']=='he'
    assert detections[0]['language_source']=='user' and detections[0]['confidence'] is None
