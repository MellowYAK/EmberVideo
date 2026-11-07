import numpy as np
import pytest
from fastapi import HTTPException
from ember_video import sounds
from ember_video.media_options import OutputSettings


def test_library_keeps_licenses_and_local_sources():
    rows=sounds.search(folder='fire')
    assert rows and all(r['license'] and r['source_url'] for r in rows)
    assert sounds.search(query='אש') and sounds.search(query='огонь')
    assert all(sounds.source(r['id']).is_file() for r in rows)
    with pytest.raises(HTTPException):sounds.source('../../secret')


def test_word_anchor_occurrence_and_offset(monkeypatch):
    monkeypatch.setattr(sounds,'source',lambda x:None)
    alignment=dict(duration=5,words=[dict(text='Удар!',start=.5,end=1),dict(text='Потом',start=2,end=2.5),dict(text='удар.',start=3,end=4)])
    cue=OutputSettings(sound_effects=[dict(sound_id='fixture',phrase='удар',occurrence=2,offset=.1)]).model_dump()['sound_effects']
    assert sounds.resolve(cue,alignment)[0]['start']==3.1
    cue[0]['phrase']='нет'
    with pytest.raises(HTTPException):sounds.resolve(cue,alignment)
    cue[0].update(word_index=0)
    assert sounds.resolve(cue,alignment)[0]['start']==.6


def test_metadata_roundtrip_does_not_edit_asset(tmp_path,monkeypatch):
    monkeypatch.setattr(sounds,'OVERRIDES',tmp_path/'overrides.json')
    row=sounds.rows()[0];path=sounds.source(row['id']);original=path.read_bytes()
    body=sounds.Metadata(name='Fixture',folder='Custom/Subfolder',tags=['test'],revision=0)
    saved=sounds.update(row['id'],body)
    assert saved['folder']=='Custom/Subfolder' and saved['revision']==1
    assert path.read_bytes()==original
    with pytest.raises(HTTPException):sounds.update(row['id'],body)


def test_mix_offsets_and_gain_preserve_narration_timing(tmp_path,monkeypatch):
    pytest.importorskip('av')
    import soundfile as sf
    path=tmp_path/'effect.wav';sf.write(path,np.ones(2400,dtype='float32')*.2,24000)
    monkeypatch.setattr(sounds,'source',lambda x:path)
    voice=np.zeros((24000,2),dtype='float32')
    cue=dict(sound_id='fixture',start=.5,duration=.1,gain=.5,loop=False)
    mixed=sounds.overlay(voice,[cue]);assert mixed.shape==voice.shape
    assert not mixed[:12000].any() and np.max(mixed[12000:14400])==pytest.approx(.1,abs=.001)
    assert not mixed[14400:].any()
