"""Local acoustic ASR selection; Hebrew uses a pinned Hebrew-specialized model."""
import json
from pathlib import Path
from .library_paths import hebrew_asr,whisper
from .media import AUDIO_HOME

HEBREW_REPO='ivrit-ai/whisper-large-v3-turbo-ct2'
HEBREW_REVISION='72ad623a37947395efcc3933132353790e5a12f5'
FULL_REPO='ivrit-ai/whisper-large-v3-ct2'
FULL_REVISION='e9ed4a4a98d761b0f617d668303de2c514236c66'

def model_settings(language):
    if language=='he':
        config=AUDIO_HOME/'hebrew-asr.json'
        if config.exists():
            data=json.loads(config.read_text(encoding='utf-8'))
            if data.get('repository') in (HEBREW_REPO,FULL_REPO) and Path(data['path']).is_dir():return data['path'],data['repository']
        engine,path=hebrew_asr(AUDIO_HOME)
        return str(path),FULL_REPO if engine=='hebrew-full' else HEBREW_REPO
    return whisper(AUDIO_HOME),'Systran/faster-whisper-small'

def recognize(path,language,progress):
    from faster_whisper import WhisperModel
    model_name,engine=model_settings(language)
    progress(stage='aligning',engine=engine)
    model=WhisperModel(model_name,device='cpu',compute_type='int8',cpu_threads=4,
                      download_root=str(AUDIO_HOME/'models/whisper'),local_files_only=True)
    segments,_=model.transcribe(str(path),language=language,task='transcribe',word_timestamps=True,
                                vad_filter=True,beam_size=5,condition_on_previous_text=False)
    words=[];previous=0.0
    for segment in segments:
        for word in segment.words or []:
            start=max(previous,round(float(word.start),3));end=round(float(word.end),3)
            if end<=start or not word.word.strip():continue
            words.append(dict(text=word.word.strip(),start=start,end=end,probability=round(float(word.probability),3)))
            previous=end
        progress(stage='aligning',engine=engine,seconds=float(segment.end),words=len(words))
    return words

def source_path(kind,ident):
    from . import media,download_tools
    from fastapi import HTTPException
    from .config import t
    if kind=='audio':return media.audio_path(ident)
    if kind in ('music','clip'):
        if kind=='music':
            from .music import read_track
            read_track(ident)
            path=media.item('music',ident)/'audio.wav'
        else:
            from .stock_video import clip_info
            if clip_info(ident).get('has_audio') is False:raise HTTPException(400,t('local_no_audio'))
            path=media.item('clips',ident)/'video.mp4'
        if not path.is_file():raise HTTPException(404,t('missing'))
        return path
    row=download_tools.read(ident)
    if row['status']!='ready':raise HTTPException(409,t('download_not_ready'))
    return media.item('clips',ident)/'video.mp4' if row['mode']=='video' else download_tools.folder(ident)/'audio.mp3'

def decode(source,target):
    import av,soundfile as sf
    total=0
    with av.open(str(source)) as container,sf.SoundFile(str(target),'w',samplerate=24000,channels=1,subtype='PCM_16') as output:
        resampler=av.AudioResampler(format='fltp',layout='mono',rate=24000)
        for frame in container.decode(audio=0):
            for chunk in resampler.resample(frame):
                total+=chunk.samples
                if total>1800*24000:raise ValueError('duration_limit')
                output.write(chunk.to_ndarray().T)
        for chunk in resampler.resample(None):
            total+=chunk.samples
            if total>1800*24000:raise ValueError('duration_limit')
            output.write(chunk.to_ndarray().T)
    if not total:raise ValueError('empty_audio')
    return total/24000
