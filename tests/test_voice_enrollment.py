import io
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import voice_engine as engine
import voice_server as server


def wave(seconds, amplitude=.1):
    audio=amplitude*np.sin(np.arange(int(seconds*24000))*2*np.pi*220/24000)
    stream=io.BytesIO();sf.write(stream,audio,24000,format='WAV')
    return stream.getvalue()


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,'HOME',tmp_path)
    monkeypatch.setattr(server,'HOME',tmp_path)
    monkeypatch.setattr(engine,'load_audio',lambda path:sf.read(path,dtype='float32'))
    return TestClient(server.app)


def test_multiple_sources_preserve_boundaries_and_originals(client,tmp_path):
    originals=[wave(4),wave(6,.2)]
    response=client.post('/voices',headers={'x-ember-request':'1'},data={'name':'Synthetic','mode':'extended','language':'ru','gender':'male'},files=[('file',(str(i)+'.wav',raw,'audio/wav')) for i,raw in enumerate(originals)])
    assert response.status_code==200
    profile=response.json();vid=profile['id']
    assert profile['source_count']==2 and profile['source_seconds']==10
    assert profile['segment_seconds']==[4,6]
    assert profile['gender']=='male' and profile['language']=='ru'
    assert sf.info(tmp_path/'voices'/(vid+'-extended.wav')).duration==10
    assert sf.info(tmp_path/'voices'/(vid+'.wav')).duration==6
    for i,raw in enumerate(originals):
        assert (tmp_path/'voices'/'sources'/vid/str(i)).read_bytes()==raw
    assert not list((tmp_path/'uploads').iterdir())
    assert sum(p['id']==vid for p in engine.profiles())==1


def test_reject_bad_second_recording_without_partial_voice(client,tmp_path):
    response=client.post('/voices',headers={'x-ember-request':'1'},data={'name':'Synthetic','mode':'extended'},files=[('file',('a.wav',wave(4))),('file',('b.wav',wave(4,0)))])
    assert response.status_code==400
    assert not list((tmp_path/'voices').glob('*'))
    assert not list((tmp_path/'uploads').iterdir())


def test_single_file_compatibility_and_count_limit(client):
    assert client.post('/voices',headers={'x-ember-request':'1'},data={'name':'Synthetic'},files={'file':('a.wav',wave(4))}).status_code==200
    assert client.post('/voices',headers={'x-ember-request':'1'},data={'name':'Synthetic'},files=[('file',('a.wav',b'x'))]*21).status_code==400


def test_total_duration_limit(tmp_path,monkeypatch):
    # Small synthetic sample rate keeps this boundary check memory bounded.
    monkeypatch.setattr(engine,'HOME',tmp_path)
    monkeypatch.setattr(engine,'load_audio',lambda _: (np.full(2000,.1),1))
    with pytest.raises(ValueError,match='reference_duration'):
        engine.enroll(['a','b'],'Synthetic','general','extended')
    assert not (tmp_path/'voices').exists()


def test_short_supporting_sources_retained(client,tmp_path):
    originals=[wave(4),wave(1.4),wave(2.8)]
    response=client.post('/voices',headers={'x-ember-request':'1'},data={'name':'Synthetic','mode':'extended'},files=[('file',(str(i)+'.wav',raw)) for i,raw in enumerate(originals)])
    assert response.status_code==200
    profile=response.json()
    assert profile['segment_sources']==[0,1,2]
    assert profile['reference_source_index']==0
    assert profile['source_names']==['0.wav','1.wav','2.wav']
    for i,raw in enumerate(originals):
        assert (tmp_path/'voices'/'sources'/profile['id']/str(i)).read_bytes()==raw


def test_all_short_sources_need_continuous_anchor(client,tmp_path):
    response=client.post('/voices',headers={'x-ember-request':'1'},data={'name':'Synthetic','mode':'extended'},files=[('file',('a.wav',wave(1.4))),('file',('b.wav',wave(2.8)))])
    assert response.status_code==400
    assert not list((tmp_path/'voices').glob('*'))


def test_reference_is_not_selected_by_volume(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,'HOME',tmp_path)
    quiet=np.sin(np.arange(96000)*.1).astype('float32')*.1
    loud=quiet*7;loud[:48000]=0
    sources=[tmp_path/'a',tmp_path/'b']
    for p in sources:p.write_bytes(b'original')
    monkeypatch.setattr(engine,'load_audio',lambda p:(quiet if p==sources[0] else loud,24000))
    profile=engine.enroll(sources,'Synthetic','general','extended')
    assert profile['reference_source_index']==0
