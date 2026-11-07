import json
from pathlib import Path
from types import SimpleNamespace


def test_grouped_voice_generation_keeps_original_timeline_and_reuses_jobs(tmp_path, monkeypatch):
    from ember_video import dubbing_worker as w, voice_engine, voice_processing
    segments = [dict(id=str(i), speaker=voice, translation='fixture '+str(i), start=i*2, end=i*2+1)
                for i, voice in enumerate(['b', 'a', 'b', 'a'])]
    row = dict(segments=segments, speakers=[dict(id=v, voice_id=v) for v in ['a','b']], target_language='ru')
    monkeypatch.setattr(voice_engine, 'profiles', lambda: [dict(id=v, language='ru') for v in ['a','b']])
    monkeypatch.setattr(voice_processing, 'effective', lambda *a: dict(model='cosyvoice3'))
    monkeypatch.setattr(w.media, 'AUDIO_HOME', tmp_path)
    monkeypatch.setattr(w, 'progress', lambda *a, **kw: None)
    submitted = []

    class Client:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def post(self, url, **kwargs):
            jobs=[]
            for spec in kwargs['json']['items']:
                submitted.append(spec)
                ident=str(len(submitted)); folder=tmp_path/'jobs'/ident; folder.mkdir(parents=True)
                (folder/'status.json').write_text(json.dumps(dict(status='ready')))
                jobs.append(dict(id=ident))
            return SimpleNamespace(status_code=200, raise_for_status=lambda:None, json=lambda:dict(items=jobs))

    monkeypatch.setattr(w.httpx, 'Client', Client)
    result=w.synthesize_batch(row, tmp_path)
    assert [s['voice'] for s in submitted] == ['a','a','b','b']
    assert [s for s,_ in result] == segments
    assert [s['start'] for s,_ in result] == [0,2,4,6]
    assert w.synthesize_batch(row, tmp_path) == result
    assert len(submitted) == 4  # Retrying never regenerates completed segments.
