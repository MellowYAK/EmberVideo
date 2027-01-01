"""Cache independently encoded visuals; mux one continuous audio stream at export."""
import copy,hashlib,json,math,uuid
from fractions import Fraction
import numpy as np
from .media import STORE,item,write


def encode(folder,scenes,audio,alignment,options,progress,music=None):
    import av,soundfile as sf
    from .media_worker import encode_full,RATE,FPS,timed_cues,export_subtitles
    from .media_mix import mix
    from .clip_audio import mix_clip_audio
    from .scene_visual import source_audio_scenes
    from .scene_audio import mix_scene_music
    from .sounds import overlay
    from .animation import layer_sounds
    mixed=mix(audio,options,music)
    mixed=mix_clip_audio(mixed,list(source_audio_scenes(scenes)))
    mixed=mix_scene_music(mixed,scenes)
    existing=options.get('resolved_sounds',[])
    mixed=overlay(mixed,[*existing,*layer_sounds(scenes,existing)])
    sf.write(folder/'timeline.wav',mixed,RATE,subtype='PCM_16')
    captions=timed_cues(alignment['words'],options['subtitles'],scenes);export_subtitles(folder,captions)
    cache=STORE/'scene-cache';cache.mkdir(parents=True,exist_ok=True)
    receipts=[];fingerprints={};files=[];previous_frame=None
    renderer_hash=hashlib.sha256(b''.join((__import__('pathlib').Path(__file__).parent/name).read_bytes() for name in ('media_worker.py','page_turn.py','scene_visual.py','animation.py','media_captions.py','scene_render_cache.py'))).hexdigest()
    for number,original in enumerate(scenes):
        scene=copy.deepcopy(original);start=scene['start']
        first=math.ceil(start*FPS);last=math.ceil((start+scene['duration'])*FPS)
        frames=last-first
        if frames<=0:continue
        scene.update(start=0,duration=frames/FPS,region_duration=scene.get('region_duration') or original['duration'],audio_job_id='',audio_start=0,audio_end=None,music_id='',clip_volume=0)
        for shot in scene.get('shots',[]):shot['clip_volume']=0
        for layer in scene.get('layers',[]):layer['sound_mode']='none'
        # Keep words from the entire source region for word-stack phase continuity.
        offset=scene.get('region_offset',0)
        local_words=[dict(w,start=w['start']-start,end=w['end']-start) for w in alignment['words'] if w['end']>start-offset and w['start']<start-offset+scene['region_duration']]
        local_cues=[dict(c,start=c['start']-start,end=c['end']-start,words=[dict(w,start=w['start']-start,end=w['end']-start) for w in c['words']]) for c in captions if c['end']>start and c['start']<start+original['duration']]
        visual_options={k:v for k,v in options.items() if not k.startswith(('music','narration','ducking')) and k not in ('sound_effects','resolved_sounds','alignment_id','words_revision','project_id')}
        visual_options.update(resolved_sounds=[],sound_effects=[],narration_gain=0,_frame_offset=first/FPS-start)
        refs=[]
        for source in [scene,*scene.get('shots',[]),*scene.get('layers',[])]:
            for key,bucket,filename in [('image_id','assets','image.png'),('clip_id','clips','video.mp4')]:
                if not source.get(key):continue
                path=item(bucket,source[key])/filename
                if str(path) not in fingerprints:
                    with path.open('rb') as f:fingerprints[str(path)]=hashlib.file_digest(f,'sha256').hexdigest()
                refs.append((source[key],fingerprints[str(path)]))
        # Text/notes/audio identity do not invalidate visual frames; actual aligned words do.
        visual_scene={k:v for k,v in scene.items() if k not in ('script','editorial_notes','title','audio_job_id','audio_start','audio_end','music_id','music_gain','id')}
        transition_hash=hashlib.sha256(previous_frame.tobytes()).hexdigest() if previous_frame is not None and scene.get('transition_in',0)>0 else None
        key=hashlib.sha256(json.dumps(dict(renderer=renderer_hash,transition=transition_hash,scene=visual_scene,words=local_words,cues=local_cues,options=visual_options,refs=refs),sort_keys=True).encode()).hexdigest()
        target=cache/(key+'.mp4');hit=target.is_file()
        if not hit:
            scratch=cache/('build-'+uuid.uuid4().hex);scratch.mkdir()
            try:
                if transition_hash:
                    previous_frame.save(scratch/'transition.png');visual_options['_transition_image']=str(scratch/'transition.png')
                encode_full(scratch,[scene],np.zeros(round(frames/FPS*RATE),dtype=np.float32),dict(words=local_words,cues=local_cues),visual_options,lambda **v:progress(stage='rendering',scene_index=number+1,scene_count=len(scenes),**{k:x for k,x in v.items() if k!='stage'}))
                (scratch/'output.mp4').replace(target)
            finally:
                # Only files created inside this exact scratch folder are disposable.
                for name in ('output.mp4','timeline.wav','subtitles.srt','subtitles.vtt','transition.png'):(scratch/name).unlink(missing_ok=True)
                scratch.rmdir()
        files.append((target,frames));receipts.append(dict(scene_id=original['id'],cache_key=key,reused=hit,frames=frames))
        if number+1<len(scenes) and scenes[number+1].get('transition_in',0)>0:
            with av.open(str(target)) as source:
                for decoded in source.decode(video=0):previous_frame=decoded.to_image()
        else:previous_frame=None
        progress(stage='rendering',scene_index=number+1,scene_count=len(scenes),cached_scenes=sum(r['reused'] for r in receipts))
    output=av.open(str(folder/'output.mp4'),'w',options={'movflags':'+faststart'})
    try:
        with av.open(str(files[0][0])) as first:video=output.add_stream_from_template(first.streams.video[0])
        sound=output.add_stream('aac',rate=RATE);sound.layout='stereo';sound.bit_rate=192000
        cursor=0
        for path,count in files:
            with av.open(str(path)) as source:
                stream=source.streams.video[0]
                offset=round(Fraction(cursor,FPS)/stream.time_base)
                for packet in source.demux(stream):
                    if packet.dts is None:continue
                    packet.pts+=offset;packet.dts+=offset;packet.stream=video;output.mux(packet)
            cursor+=count
        for offset in range(0,len(mixed),1024):
            frame=av.AudioFrame.from_ndarray(np.ascontiguousarray(mixed[offset:offset+1024].T),format='fltp',layout='stereo')
            frame.sample_rate=RATE;frame.pts=offset;frame.time_base=Fraction(1,RATE)
            for packet in sound.encode(frame):output.mux(packet)
        for packet in sound.encode():output.mux(packet)
    finally:output.close()
    write(folder/'scene-cache.json',dict(scenes=receipts,reused=sum(r['reused'] for r in receipts),rendered=sum(not r['reused'] for r in receipts)))
