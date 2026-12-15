"""Optional source sound, trimmed and retimed with the scene's video."""
import numpy as np
from .media import item

def mix_clip_audio(audio,scenes):
    import av
    from .voice_processing import change_tempo
    result=audio.copy();rate=24000
    for scene in scenes:
        gain=scene.get('clip_volume',0)
        if not scene.get('clip_id') or gain<=0:continue
        from .stock_video import clip_info
        source_length=round(clip_info(scene["clip_id"])["duration"]*rate)
        track=np.zeros(source_length,dtype=np.float32)
        cursor=0
        def place(frames):
            nonlocal cursor
            for f in frames:
                samples=f.to_ndarray().reshape(-1)
                offset=round(float(f.time)*rate) if f.time is not None else cursor
                stop=min(len(track),offset+len(samples));begin=max(0,offset)
                if stop>begin:track[begin:stop]=samples[begin-offset:stop-offset]
                cursor=offset+len(samples)
        with av.open(str(item('clips',scene['clip_id'])/'video.mp4')) as source:
            if not source.streams.audio:continue
            resampler=av.AudioResampler(format='fltp',layout='mono',rate=rate)
            for frame in source.decode(audio=0):
                place(resampler.resample(frame))
            place(resampler.resample(None))
        start=round(scene.get('clip_start',0)*rate)
        end=round(scene['clip_end']*rate) if scene.get('clip_end') else len(track)
        track=change_tempo(track[start:end],rate,scene.get('clip_speed',1))
        if not len(track):continue
        offset=round(scene['start']*rate)
        count=min(round(scene['duration']*rate),len(result)-offset)
        skip=round(scene.get('playback_offset',0)*rate)
        if scene.get('clip_loop'):track=np.tile(track,int(np.ceil((count+skip)/len(track))))
        track=track[skip:skip+count]
        result[offset:offset+len(track)]+=track[:,None]*gain
    peak=float(np.max(np.abs(result))) if len(result) else 0
    if peak>.98:result*=.98/peak
    return result
