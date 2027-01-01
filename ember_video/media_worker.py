"""CPU-only audio alignment and PyAV/H.264 storyboard rendering."""
import json
import math
import sys
from fractions import Fraction
from pathlib import Path
import numpy as np
import soundfile as sf
from .config import ROOT, t
from .media import STORE, AUDIO_HOME, audio_path, item, write

RATE=24000
FPS=24

def timeline(project):
    scenes=[]
    clips=[]
    clip_ranges=[]
    cursor=0.0
    for original in project['scenes']:
        scene=dict(original)
        clip=None
        if scene.get('audio_job_id'):
            clip,sr=sf.read(audio_path(scene['audio_job_id']),dtype='float32',always_2d=True)
            if sr!=RATE: raise ValueError('sample_rate')
            clip=clip.mean(axis=1)
            begin=round(scene.get('audio_start',0)*RATE);end=round(scene['audio_end']*RATE) if scene.get('audio_end') is not None else len(clip)
            if not 0<=begin<end<=len(clip):raise ValueError('audio_truncated')
            clip=clip[begin:end].copy()
        duration=len(clip)/RATE if scene.get('duration_mode')=='audio' and clip is not None else scene['duration']
        if duration<=0 or (clip is not None and len(clip)>round(duration*RATE)):
            raise ValueError('audio_truncated')
        scene.update(start=cursor,duration=duration)
        scenes.append(scene)
        if clip is not None:
            clips.append((round(cursor*RATE),clip));clip_ranges.append((scene['audio_job_id'],begin,end))
        cursor+=duration
    if not math.isfinite(cursor) or cursor<=0: raise ValueError('duration_limit')
    audio=np.zeros(round(cursor*RATE),dtype=np.float32)
    if project.get('audio_job_id'):
        clip,sr=sf.read(audio_path(project['audio_job_id']),dtype='float32',always_2d=True)
        if sr!=RATE or len(clip)>len(audio): raise ValueError('audio_truncated')
        clips=[(0,clip.mean(axis=1))]
    for number,(start,clip) in enumerate(clips):
        # A 3ms edge ramp suppresses clicks; never overlap spoken syllables.
        ramp=min(72,len(clip)//2)
        if ramp and len(clips)>1:
            def continuous(left,right):
                return clip_ranges[left][0]==clip_ranges[right][0] and clip_ranges[left][2]==clip_ranges[right][1] and clips[left][0]+len(clips[left][1])==clips[right][0]
            clip=clip.copy()
            if number==0 or not continuous(number-1,number):clip[:ramp]*=np.linspace(0,1,ramp)
            if number==len(clips)-1 or not continuous(number,number+1):clip[-ramp:]*=np.linspace(1,0,ramp)
        audio[start:start+len(clip)]=clip
    return scenes,audio

from .transcription import recognize, model_settings


def cues(words,mode,scenes=()):
    """Captions with their display times. A caption waits for its own scene and leaves before the next one."""
    from .media_options import caption_ranges,scene_cuts
    result=[];cuts=scene_cuts(scenes);turns={scene['start'] for scene in scenes or [] if scene.get('transition_in',0)>0}
    for first,last in caption_ranges(words,mode,cuts):
        group=words[first:last+1];start,end=group[0]['start'],group[-1]['end']
        for cut in cuts:
            if start<cut<=(group[0]['start']+group[0]['end'])/2:start=cut
            # A transition blends the last frame of the old scene, so that frame must be free of captions.
            leave=cut-1.5/FPS if cut in turns else cut
            if (group[-1]['start']+group[-1]['end'])/2<cut and leave<end and leave-start>=.1:end=leave
        result.append(dict(start=start,end=end,text=' '.join(w['text'] for w in group)))
    return result

def timed_cues(words,mode,scenes=()):
    """Captions together with their own words, for drawing."""
    from .media_options import caption_ranges,scene_cuts
    return [dict(cue,words=words[a:b+1]) for cue,(a,b) in zip(cues(words,mode,scenes),caption_ranges(words,mode,scene_cuts(scenes)))]

def stamp(seconds,separator):
    n=round(seconds*1000)
    return f'{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d}{separator}{n%1000:03d}'

def export_subtitles(folder,entries):
    srt=[];vtt=['WEBVTT','']
    for i,cue in enumerate(entries,1):
        text=cue['text'].replace('\r',' ').replace('\n',' ').replace('-->','→')
        srt.extend([str(i),stamp(cue['start'],',')+' --> '+stamp(cue['end'],','),text,''])
        vtt.extend([stamp(cue['start'],'.')+' --> '+stamp(cue['end'],'.'),text,''])
    (folder/'subtitles.srt').write_text('\n'.join(srt)+'\n',encoding='utf-8')
    (folder/'subtitles.vtt').write_text('\n'.join(vtt)+'\n',encoding='utf-8')

def picture(image,size,effect,phase,framing=None):
    from PIL import Image,ImageOps,ImageEnhance
    w,h=size
    framing=framing or {}
    phase=max(0,min(1,phase))
    def anchor(axis):
        start=framing.get('frame_'+axis,.5)
        end=framing.get('frame_'+axis+'_end')
        return start if end is None else start+(end-start)*phase
    zoom=framing.get('frame_zoom',1)
    zoom_end=framing.get('frame_zoom_end')
    if zoom!=1 or zoom_end is not None:
        # Inverse mapping samples the original once, avoiding oversized intermediates.
        zoom=zoom if zoom_end is None else zoom+(zoom_end-zoom)*phase
        fit=min if framing.get('frame_fit')=='contain' else max
        ratio=fit(w/image.width,h/image.height)*zoom
        x=(w-image.width*ratio)*anchor('x')
        y=(h-image.height*ratio)*anchor('y')
        frame=image.convert('RGB').transform(size,Image.Transform.EXTENT,
            (-x/ratio,-y/ratio,(w-x)/ratio,(h-y)/ratio),
            resample=Image.Resampling.BICUBIC,fillcolor=(0,0,0))
        if effect=='fade':frame=ImageEnhance.Brightness(frame).enhance(min(1,phase*8,(1-phase)*8))
        return frame
    if framing.get('frame_fit')=='contain':
        contained=ImageOps.contain(image,size,method=Image.Resampling.LANCZOS)
        frame=Image.new('RGB',size,(0,0,0))
        frame.paste(contained,(round((w-contained.width)*anchor('x')),round((h-contained.height)*anchor('y'))))
        if effect=='fade':frame=ImageEnhance.Brightness(frame).enhance(min(1,phase*8,(1-phase)*8))
        return frame
    scale=1.12 if effect.startswith('pan_') else 1+.12*(phase if effect=='zoom_in' else 1-phase) if effect in ('zoom_in','zoom_out') else 1
    full=ImageOps.fit(image,(math.ceil(w*scale),math.ceil(h*scale)),centering=(anchor('x'),anchor('y')))
    x=(full.width-w)/2
    if effect.startswith('pan_'): x=(full.width-w)*(phase if effect=='pan_right' else 1-phase)
    y=(full.height-h)/2
    frame=full.crop((round(x),round(y),round(x)+w,round(y)+h))
    if effect=='fade': frame=ImageEnhance.Brightness(frame).enhance(min(1,phase*8,(1-phase)*8))
    return frame

def encode_full(folder,scenes,audio,alignment,options,progress,music=None):
    import av
    from PIL import Image
    from .media_options import dimensions
    from .media_captions import draw_caption
    from .media_mix import mix
    size=dimensions(options)
    audio=mix(audio,options,music)
    from .clip_audio import mix_clip_audio
    from .scene_visual import source_audio_scenes
    audio=mix_clip_audio(audio,list(source_audio_scenes(scenes)))
    from .scene_audio import mix_scene_music
    audio=mix_scene_music(audio,scenes)
    from .sounds import overlay
    from .animation import layer_sounds
    existing=options.get('resolved_sounds',[])
    audio=overlay(audio,[*existing,*layer_sounds(scenes,existing)])
    sf.write(folder/"timeline.wav",audio,RATE,subtype="PCM_16")
    # A single scene receives captions that were planned for the whole video.
    entries=alignment['cues'] if 'cues' in alignment else timed_cues(alignment['words'],options['subtitles'],scenes)
    export_subtitles(folder,entries)
    duration=len(audio)/RATE
    total=math.ceil(duration*FPS)
    output=av.open(str(folder/'output.mp4'),'w',options={'movflags':'+faststart'})
    visual=None
    layer_cache={}
    from .animation import draw_layers,subtitles_hidden
    try:
        video=output.add_stream('libx264',rate=FPS)
        video.width,video.height=size
        video.pix_fmt='yuv420p';video.options={'crf':'20','preset':'veryfast'}
        video.codec_context.thread_count=4
        sound=output.add_stream('aac',rate=RATE);sound.layout='stereo';sound.bit_rate=192000
        scene_index=0;cue_index=0;audio_index=0;loaded_index=-1
        for n in range(total):
            sec=n/FPS+options.get('_frame_offset',0)
            while scene_index+1<len(scenes) and sec>=scenes[scene_index+1]['start']:scene_index+=1
            scene=scenes[scene_index]
            if loaded_index!=scene_index:
                if visual:visual.close()
                from .scene_visual import SceneVisual
                visual=SceneVisual(scene,size)
                layer_cache.clear()
                loaded_index=scene_index
            frame=visual.frame(sec-scene['start'])
            region_offset=scene.get('region_offset',0)
            frame=draw_layers(frame,scene.get('layers',[]),sec-scene['start']+region_offset,layer_cache,[dict(word,start=word['start']-scene['start']+region_offset,end=word['end']-scene['start']+region_offset) for word in alignment['words']])
            while cue_index<len(entries) and entries[cue_index]['end']<=sec:cue_index+=1
            if cue_index<len(entries) and entries[cue_index]['start']<=sec<entries[cue_index]['end'] and not subtitles_hidden(scene,sec-scene['start']+region_offset):
                current=dict(options)
                aliases={'style':'caption_style','color':'caption_color','font':'caption_font','font_size':'font_size','weight':'caption_weight','stroke_width':'caption_stroke_width','stroke_color':'caption_stroke_color'}
                current.update({aliases[k]:v for k,v in scene.get('caption',{}).items() if v is not None})
                frame=draw_caption(frame,entries[cue_index],current,sec)
            transition=options.get('_transition_image')
            transition_seconds=scene.get('transition_in',0)
            if transition and sec<transition_seconds:
                with Image.open(transition) as previous:
                    from .page_turn import compose
                    frame=compose(previous.convert('RGB').resize(size),frame,sec/min(transition_seconds,scene['duration']),scene.get('transition_kind','dissolve'))
            vf=av.VideoFrame.from_image(frame);vf.pts=n;vf.time_base=Fraction(1,FPS)
            for packet in video.encode(vf):output.mux(packet)
            until=min(len(audio),round((n+1)*RATE/FPS))
            if until>audio_index:
                af=av.AudioFrame.from_ndarray(np.ascontiguousarray(audio[audio_index:until].T),format='fltp',layout='stereo')
                af.sample_rate=RATE;af.pts=audio_index;af.time_base=Fraction(1,RATE)
                for packet in sound.encode(af):output.mux(packet)
                audio_index=until
            if n%24==0:progress(stage='rendering',frames=n,total_frames=total)
        for packet in video.encode():output.mux(packet)
        for packet in sound.encode():output.mux(packet)
    finally:
        if visual:visual.close()
        output.close()

def encode(folder,scenes,audio,alignment,options,progress,music=None):
    from .scene_render_cache import encode as cached_encode
    return cached_encode(folder,scenes,audio,alignment,options,progress,music)

def run(folder):
    import psutil
    spec=json.loads((folder/'spec.json').read_text(encoding='utf-8'))
    state=json.loads((folder/'status.json').read_text(encoding='utf-8')) if (folder/'status.json').exists() else {}
    state.update(id=folder.name,status='running',kind=spec['kind'],worker_pid=psutil.Process().pid,worker_created=psutil.Process().create_time())
    def progress(**values):
        if (folder/'cancel').exists():raise RuntimeError('cancelled')
        state.update(values);write(folder/'status.json',state)
    progress(stage='preparing')
    if spec['kind']=='import_video':
        from .media_download import download
        import av
        temporary=folder/'import.part'
        try:
            download(spec['download_url'],destination=temporary,limit=512*1024*1024)
            with av.open(str(temporary),options={'enable_drefs':'0','protocol_whitelist':'file'}) as container:
                if 'mp4' not in container.format.name or not container.streams.video or not container.duration:
                    raise ValueError('invalid_video')
                duration=container.duration/av.time_base
                if not 0<duration<=7200:raise ValueError('duration_limit')
                next(container.decode(video=0))
            temporary.replace(folder/'output.mp4')
            progress(status='ready',duration=duration,project_id=spec['project']['id'],available_files=['video'])
        finally:
            temporary.unlink(missing_ok=True)
            spec.pop('download_url',None)
            write(folder/'spec.json',spec)
        return
    if spec['kind']=='transcribe':
        from .transcription import source_path,decode
        duration=decode(source_path(spec['source_kind'],spec['asset_id']),folder/'timeline.wav')
        words=recognize(folder/'timeline.wav',spec['language'],progress)
        if spec['source_kind']=='audio':
            from .caption_spelling import for_audio
            words=for_audio(words,spec['asset_id'])
        words=[w for w in words if w['end']<=duration]
        write(folder/'alignment.json',dict(revision=1,words=words,duration=duration,scenes=[],reviewed=False,
              method='faster_whisper_acoustic',engine=model_settings(spec['language'])[1],
              low_confidence=sum(w['probability']<.7 for w in words)))
        export_subtitles(folder,cues(words,'phrase'))
        progress(status='ready',duration=duration,word_count=len(words),available_files=['audio','srt','vtt'])
        return
    if spec['kind'] in ('sound_align','sound_mix'):
        from .sounds import overlay
        if spec['kind']=='sound_align':
            import librosa
            audio,sr=sf.read(audio_path(spec['audio_job_id']),dtype='float32',always_2d=True)
            audio=audio.mean(axis=1)
            if sr!=RATE:audio=librosa.resample(audio,orig_sr=sr,target_sr=RATE)
            sf.write(folder/'timeline.wav',audio,RATE,subtype='PCM_16')
            words=recognize(folder/'timeline.wav',spec['language'],progress)
            from .caption_spelling import for_audio
            words=for_audio(words,spec['audio_job_id'])
            write(folder/'alignment.json',dict(revision=1,words=words,duration=len(audio)/RATE,scenes=[],reviewed=False,method='faster_whisper_acoustic',engine=model_settings(spec['language'])[1]))
        else:
            audio,sr=sf.read(item('jobs',spec['alignment_id'])/'timeline.wav',dtype='float32')
            stereo=np.repeat(audio[:,None],2,axis=1)*spec['narration_gain']
            sf.write(folder/'timeline.wav',overlay(stereo,spec['resolved_sounds']),RATE,subtype='PCM_16')
        progress(status='ready',duration=len(audio)/RATE)
        return
    scenes,audio=timeline(spec['project'])
    if spec['kind']=='align':
        sf.write(folder/'timeline.wav',audio,RATE,subtype='PCM_16')
        words=recognize(folder/'timeline.wav',spec['project']['language'],progress) if np.any(audio) else []
        from .caption_spelling import for_project
        words=for_project(words,spec['project'],scenes)
        duration=len(audio)/RATE
        words=[w for w in words if w['end']<=duration]
        data=dict(revision=1,words=words,duration=duration,scenes=scenes,reviewed=False,method='faster_whisper_acoustic',engine=model_settings(spec['project']['language'])[1],low_confidence=sum(w['probability']<.7 for w in words))
        write(folder/'alignment.json',data)
        progress(status='ready',duration=duration,word_count=len(words),low_confidence=data['low_confidence'])
    else:
        encode(folder,scenes,audio,spec['alignment'],spec['options'],progress,spec.get('music'))
        progress(status='ready',duration=len(audio)/RATE)

if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    if folder.parent!=(STORE/'jobs').resolve():raise ValueError('path')
    try:run(folder)
    except Exception as error:
        import traceback
        traceback.print_exc()
        key='media_audio_long' if str(error)=='audio_truncated' else 'media_duration_limit' if str(error)=='duration_limit' else 'media_failed'
        write(folder/'status.json',dict(id=folder.name,status='failed',error_key='server.video.'+key))
