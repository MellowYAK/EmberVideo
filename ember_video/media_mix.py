"""Mix music after subtitle alignment; never change narration timing."""
import numpy as np
import soundfile as sf
from .media import item

def mix(narration,options,music=None):
    rate=24000
    voice=np.repeat(narration[:,None],2,axis=1)*options.get('narration_gain',1)
    segments=options.get('music_segments',[])
    if segments:
        from .music import read_track
        for segment in segments:
            start=round(segment['start']*rate);stop=min(len(voice),round(segment['end']*rate))
            if stop<=start:continue
            track=dict(read_track(segment['music_id']))
            track['trim_start']=track.get('trim_start',0)+segment.get('source_start',0)
            if track['trim_start']>=(track.get('trim_end') or track['duration']):raise ValueError('music_invalid')
            bed=mix(narration[start:stop],dict(narration_gain=0,music_gain=segment.get('gain',.2),music_fade=segment.get('fade',.3),music_loop=segment.get('loop',True),ducking=options.get('ducking',.65)),track)
            voice[start:stop]+=bed
    elif music and options.get('music_gain',.2)>0:
        start=round(music.get('trim_start',0)*rate)
        stop=round((music.get('trim_end') or music['duration'])*rate)
        track,sr=sf.read(item('music',music['id'])/'audio.wav',start=start,stop=stop,dtype='float32',always_2d=True)
        if sr!=rate or not len(track):raise ValueError('music_invalid')
        offset=round(options.get('music_offset',0)*rate)
        count=max(0,len(voice)-offset)
        if count:
            if options.get('music_loop',True):track=np.tile(track,(int(np.ceil(count/len(track))),1))[:count]
            else:track=track[:count]
            envelope=np.ones(len(track),dtype=np.float32)
            fade=min(len(track)//2,round(options.get('music_fade',1.5)*rate))
            if fade:
                envelope[:fade]*=np.linspace(0,1,fade);envelope[-fade:]*=np.linspace(1,0,fade)
            # 50ms activity windows plus slow recovery prevent syllable-rate pumping.
            block=1200;duck=options.get('ducking',.65);activity=[];level=0
            source=narration[offset:offset+len(track)]
            for i in range(0,len(source),block):
                active=float(np.sqrt(np.mean(source[i:i+block]**2))>.015)
                level=max(active,level*.88);activity.append(1-duck*level)
            envelope*=np.repeat(np.asarray(activity,dtype=np.float32),block)[:len(track)]
            voice[offset:offset+len(track)]+=track*envelope[:,None]*options.get('music_gain',.2)
    peak=float(np.max(np.abs(voice))) if len(voice) else 0
    # Constant attenuation prevents clipping while preserving the requested balance.
    if peak>.98:voice*=.98/peak
    return voice.astype(np.float32)
