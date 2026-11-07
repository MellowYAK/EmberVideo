import json,sys,types
import pytest
from ember_video import transcription as tr,media,media_worker as worker,download_tools as downloads

def test_hebrew_specialist_and_general_other_languages(monkeypatch,tmp_path):
    monkeypatch.setattr(tr,'AUDIO_HOME',tmp_path)
    calls=[]
    class Model:
        def __init__(self,*args,**kwargs):calls.append((args,kwargs))
        def transcribe(self,*args,**kwargs):
            calls.append((args,kwargs))
            word=types.SimpleNamespace(start=.2,end=.8,word=' שלום ',probability=.92)
            return [types.SimpleNamespace(words=[word],end=.8)],None
    monkeypatch.setitem(sys.modules,'faster_whisper',types.SimpleNamespace(WhisperModel=Model))
    words=tr.recognize('sample.wav','he',lambda **kw:None)
    assert calls[0][0][0]==str(tmp_path/'models/ivrit-large-v3-turbo')
    assert calls[0][1]['local_files_only'] is True
    assert calls[1][1]['language']=='he' and calls[1][1]['task']=='transcribe'
    assert calls[1][1]['word_timestamps'] is True
    assert words==[dict(text='שלום',start=.2,end=.8,probability=.92)]
    assert tr.model_settings('ru')[0]=='small'
    assert tr.model_settings('en')[0]=='small'
    (tmp_path/'hebrew-asr.json').write_text(json.dumps(dict(repository=tr.FULL_REPO,path='installed-full-model')),encoding='utf-8')
    assert tr.model_settings('he')==('installed-full-model',tr.FULL_REPO)

def test_source_job_exports_and_edits_subtitles(monkeypatch,tmp_path):
    import numpy as np,soundfile as sf
    monkeypatch.setattr(media,'STORE',tmp_path)
    monkeypatch.setattr(worker,'STORE',tmp_path)
    ident='a'*32;job='b'*32
    source=downloads.folder(ident);source.mkdir(parents=True)
    sf.write(source/'audio.mp3',np.zeros(24000),24000,format='WAV')
    media.write(source/'meta.json',dict(id=ident,status='ready',mode='audio'))
    folder=media.item('jobs',job)
    media.write(folder/'spec.json',dict(kind='transcribe',source_kind='download',asset_id=ident,language='he'))
    media.write(folder/'status.json',dict(id=job,status='queued'))
    monkeypatch.setattr(worker,'recognize',lambda *a:[dict(text='שלום',start=.1,end=.7,probability=.9)])
    worker.run(folder)
    assert media.state(job)['status']=='ready'
    assert media.words(job)['engine']==tr.HEBREW_REPO
    assert 'שלום' in (folder/'subtitles.srt').read_text(encoding='utf-8')
    media.edit_words(job,media.WordEdit(revision=1,words=[dict(text='עולם',start=.1,end=.7,probability=.9)]))
    assert 'עולם' in (folder/'subtitles.srt').read_text(encoding='utf-8')
    assert media.output(job,'vtt').path.exists()

def test_transcribe_rejects_unready_source(monkeypatch,tmp_path):
    from fastapi import HTTPException
    monkeypatch.setattr(media,'STORE',tmp_path)
    ident='c'*32
    media.write(downloads.folder(ident)/'meta.json',dict(id=ident,status='running',mode='audio'))
    with pytest.raises(HTTPException):media.transcribe(media.TranscribeRequest(asset_id=ident))

def test_video_audio_decode(tmp_path):
    import subprocess,imageio_ffmpeg,soundfile as sf
    source=tmp_path/'source.mp4';target=tmp_path/'audio.wav'
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-f','lavfi','-i','color=c=blue:s=64x96:d=1','-f','lavfi','-i','sine=frequency=440:duration=1','-c:v','libx264','-c:a','aac','-shortest',str(source)],check=True)
    duration=tr.decode(source,target)
    data,sr=sf.read(target)
    assert sr==24000 and data.ndim==1 and .95<duration<1.1
