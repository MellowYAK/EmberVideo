import json
import subprocess
import numpy as np
import soundfile as sf
import pytest
from fastapi import HTTPException
from ember_video import media,music,sounds,download_tools as d

@pytest.fixture
def asset(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path)
    monkeypatch.setattr(music,'STORE',tmp_path)
    monkeypatch.setattr(sounds,'OVERRIDES',tmp_path/'overrides.json')
    ident='a'*32
    folder=d.folder(ident);folder.mkdir(parents=True)
    import imageio_ffmpeg
    sf.write(folder/'fixture.wav',np.sin(np.arange(24000)*.1)*.1,24000)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-i',str(folder/'fixture.wav'),str(folder/'audio.mp3')],check=True)
    media.write(folder/'meta.json',dict(id=ident,mode='audio',status='ready',source_url='https://www.youtube.com/watch?v=abcdefghijk',license='source license'))
    return ident

def test_library_music_and_sound_render_inputs(asset):
    track=d.save_to_library(asset,d.LibraryAudio(name='Rain music',tags=['rain']))
    assert music.search(query='rain')[0]['id']==asset
    assert track['source_metadata']['license']=='source license'
    from ember_video.media_mix import mix
    from ember_video.media_options import OutputSettings
    options=OutputSettings(music_id=asset).model_dump()
    result=mix(np.zeros(24000,dtype=np.float32),options,track)
    assert np.max(np.abs(result))>0
    effect=d.save_to_library(asset,d.LibraryAudio(kind='sound',name='Rain effect',folder='Weather',tags=['rain']))
    assert sounds.search(query='rain',folder='Weather')[0]['id']==asset
    assert sounds.source(asset).is_file()
    result=sounds.overlay(np.zeros((24000,2),dtype=np.float32),[dict(sound_id=asset,start=0,duration=1,gain=.5)])
    assert np.max(np.abs(result))>0
    updated=sounds.update(asset,sounds.Metadata(name='Heavy rain',folder='Weather',tags=['storm'],revision=1))
    assert updated['revision']==2
    assert sounds.search(query='storm')[0]['name']=='Heavy rain'
    assert d.save_to_library(asset,d.LibraryAudio(kind='sound',name='Other'))['name']=='Heavy rain'
    again=d.save_to_library(asset,d.LibraryAudio(name='Other'))
    assert again['name']=='Rain music'
    assert (d.folder(asset)/'audio.mp3').exists()

@pytest.mark.parametrize('mode,status',[('video','ready'),('audio','running'),('audio','failed')])
def test_invalid_source(asset,mode,status):
    row=d.read(asset);row.update(mode=mode,status=status);media.write(d.folder(asset)/'meta.json',row)
    with pytest.raises(HTTPException):d.save_to_library(asset,d.LibraryAudio(name='test'))
    assert not (media.STORE/'music'/asset/'meta.json').exists()

def test_http_library_and_failed_conversion_preserve_source(asset,monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app=FastAPI();app.include_router(d.router)
    client=TestClient(app)
    response=client.post('/tools/youtube/assets/'+asset+'/library',json=dict(name='Sound',kind='sound'))
    assert response.status_code==200
    assert response.json()['library_kind']=='sound'
    def fail(source,target):
        target.write_bytes(b'partial')
        raise ValueError()
    monkeypatch.setattr(music,'normalize',fail)
    response=client.post('/tools/youtube/assets/'+asset+'/library',json=dict(name='Music'))
    assert response.status_code==400
    assert not (media.STORE/'music'/asset/'audio.wav').exists()
    assert (d.folder(asset)/'audio.mp3').is_file()
    assert sounds.source(asset).is_file()
