"""Scene music overlays with gentle edges; global music keeps a single clock."""
def mix_scene_music(audio,scenes):
    import numpy as np
    from .media_mix import mix
    from .music import read_track
    result=audio.copy();rate=24000
    for scene in scenes:
        if not scene.get('music_id'):continue
        start=round(scene['start']*rate);end=min(len(result),round((scene['start']+scene['duration'])*rate))
        if end<=start:continue
        music=read_track(scene['music_id'])
        # Local bed is additive, with explicit gain; never restart the global bed.
        offset=round(scene.get('region_offset',0)*rate)
        length=max(offset+end-start,round((scene.get('region_duration') or scene['duration'])*rate))
        bed=mix(np.zeros(length,dtype=np.float32),dict(music_gain=scene.get('music_gain',.15),music_fade=.3,ducking=0),music)
        result[start:end]+=bed[offset:offset+end-start]
    peak=float(np.max(np.abs(result))) if len(result) else 0
    if peak>.98:result*=.98/peak
    return result
