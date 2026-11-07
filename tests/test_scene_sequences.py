import json
import numpy as np
from PIL import Image
import pytest
from ember_video import projects,media,media_worker
from ember_video.media_options import OutputSettings
from ember_video.scene_visual import SceneVisual


def test_shots_preserve_scene_clock_and_cache_only_changed_scene(tmp_path,monkeypatch):
    import io,av
    from ember_video import scene_render_cache
    monkeypatch.setattr(media,'STORE',tmp_path/'media');monkeypatch.setattr(scene_render_cache,'STORE',tmp_path/'media')
    ids=[]
    for color in ['red','blue']:
        b=io.BytesIO();Image.new('RGB',(100,100),color).save(b,'PNG');ids.append(media.asset(b.getvalue(),'fixture')['id'])
    scene=projects.Scene(id='a'*32,title='one',duration=1,shots=[dict(start=0,end=.5,image_id=ids[0]),dict(start=.5,end=1,image_id=ids[1])]).model_dump()
    visual=SceneVisual(scene,(100,100))
    assert np.asarray(visual.frame(.2))[50,50,0]>200
    assert np.asarray(visual.frame(.8))[50,50,2]>200
    visual.close()
    second=projects.Scene(id='b'*32,title='two',duration=1,image_id=ids[0]).model_dump()
    scenes,audio=media_worker.timeline(dict(scenes=[scene,second]))
    options=OutputSettings(subtitles='none',resolution=720).model_dump()
    # Keep synthetic output small without changing encoder logic.
    monkeypatch.setattr('ember_video.media_options.dimensions',lambda _: (160,90))
    first=tmp_path/'first';first.mkdir();media_worker.encode(first,scenes,audio,dict(words=[]),options,lambda **_:None)
    with av.open(str(first/'output.mp4')) as source:
        frames=list(source.decode(video=0));assert len(frames)==48
        assert [f.time for f in frames]==sorted(f.time for f in frames)
    from ember_video.animation import Layer
    scenes[0]['layers']=[Layer(kind='ring',start=0,end=1,x=.5,y=.5,width=.5).model_dump()]
    second_out=tmp_path/'second';second_out.mkdir();media_worker.encode(second_out,scenes,audio,dict(words=[]),options,lambda **_:None)
    report=json.loads((second_out/'scene-cache.json').read_text())
    assert report['reused']==1 and report['rendered']==1
    third=tmp_path/'third';third.mkdir();media_worker.encode(third,scenes,audio,dict(words=[]),dict(options,narration_gain=.5),lambda **_:None)
    assert json.loads((third/'scene-cache.json').read_text())['reused']==2


def test_overlapping_shots_rejected():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):projects.Scene(id='a'*32,title='x',shots=[dict(start=0,end=3,image_id='b'*32),dict(start=2,end=5,image_id='b'*32)])


def test_narration_ranges_keep_sample_count_and_soften_edges(tmp_path,monkeypatch):
    import soundfile as sf
    sample=tmp_path/'voice.wav';sf.write(sample,np.full(48000,.3,dtype=np.float32),24000)
    monkeypatch.setattr(media_worker,'audio_path',lambda _:sample)
    scenes,audio=media_worker.timeline(dict(scenes=[dict(id='a'*32,duration=1,audio_job_id='x',audio_start=.25,audio_end=1.25,duration_mode='audio'),dict(id='b'*32,duration=1,audio_job_id='x',audio_start=1,audio_end=2,duration_mode='audio')]))
    assert len(audio)==48000 and scenes[1]['start']==1
    assert abs(audio[24000])<.001 and abs(audio[23999])<.001
    assert audio[12000]>.29 and audio[36000]>.29


def test_soft_transition_does_not_change_duration(tmp_path,monkeypatch):
    import io,av
    from ember_video import scene_render_cache
    monkeypatch.setattr(media,'STORE',tmp_path/'media');monkeypatch.setattr(scene_render_cache,'STORE',tmp_path/'media')
    monkeypatch.setattr('ember_video.media_options.dimensions',lambda _: (160,90))
    ids=[]
    for color in ['red','blue']:
        b=io.BytesIO();Image.new('RGB',(160,90),color).save(b,'PNG');ids.append(media.asset(b.getvalue(),'fixture')['id'])
    scenes,audio=media_worker.timeline(dict(scenes=[projects.Scene(id=c*32,title=c,image_id=ids[i],duration=1,transition_in=.25 if i else 0).model_dump() for i,c in enumerate('ab')]))
    out=tmp_path/'out';out.mkdir();media_worker.encode(out,scenes,audio,dict(words=[]),OutputSettings(subtitles='none').model_dump(),lambda **_:None)
    with av.open(str(out/'output.mp4')) as source:frames=[f.to_ndarray(format='rgb24') for f in source.decode(video=0)]
    assert len(frames)==48
    assert frames[24][40,40,0]>200
    assert frames[35][40,40,2]>200


def test_edit_regions_keep_moving_video_animation_and_audio_continuous(tmp_path,monkeypatch):
    import av,copy,soundfile as sf
    from fractions import Fraction
    from ember_video import scene_render_cache,scene_builder
    from ember_video.animation import Layer
    monkeypatch.setattr(media,'STORE',tmp_path/'media');monkeypatch.setattr(scene_render_cache,'STORE',tmp_path/'media')
    monkeypatch.setattr('ember_video.media_options.dimensions',lambda _: (160,90))
    cid='c'*32;path=media.item('clips',cid)/'video.mp4';path.parent.mkdir(parents=True)
    with av.open(str(path),'w') as out:
        stream=out.add_stream('libx264',rate=24);stream.width=160;stream.height=90;stream.pix_fmt='yuv420p'
        for n in range(96):
            pixels=np.zeros((90,160,3),dtype=np.uint8);pixels[:,:,1]=n*2;pixels[:,n:n+12,0]=255
            frame=av.VideoFrame.from_ndarray(pixels,format='rgb24');frame.pts=n;frame.time_base=Fraction(1,24)
            for packet in stream.encode(frame):out.mux(packet)
        for packet in stream.encode():out.mux(packet)
    voice=tmp_path/'voice.wav';sf.write(voice,np.full(96000,.2,dtype=np.float32),24000)
    monkeypatch.setattr(media_worker,'audio_path',lambda _:voice);monkeypatch.setattr(media,'audio_path',lambda _:voice)
    scene=projects.Scene(id='a'*32,title='region',duration=4,clip_id=cid,audio_job_id='a'*24,layers=[Layer(kind='ring',start=0,end=4,motion='pulse').model_dump()]).model_dump()
    whole=dict(scenes=[scene]);split=copy.deepcopy(whole)
    scene_builder.split_region(split,scene['id'],1.37)
    scene_builder.split_region(split,split['scenes'][1]['id'],1.21)
    assert split['scenes'][1]['region_offset']==1.37 and split['scenes'][2]['transition_in']==0
    a,audio=media_worker.timeline(whole);b,parts=media_worker.timeline(split)
    assert np.array_equal(audio[72:-72],parts[72:-72])
    decoded=[]
    for name,scenes,voice_data in [('whole',a,audio),('split',b,parts)]:
        folder=tmp_path/name;folder.mkdir();media_worker.encode(folder,scenes,voice_data,dict(words=[]),OutputSettings(subtitles='none').model_dump(),lambda **_:None)
        with av.open(str(folder/'output.mp4')) as source:decoded.append([f.to_ndarray(format='rgb24').astype(float) for f in source.decode(video=0)])
    assert len(decoded[0])==len(decoded[1])==96
    # Same source time/animation phase at every output frame, including off-frame splits.
    assert max(np.mean(abs(x-y)) for x,y in zip(*decoded))<3


def test_local_music_keeps_phase_and_fades_only_at_content_edges(tmp_path,monkeypatch):
    import soundfile as sf
    from ember_video import music
    from ember_video.scene_audio import mix_scene_music
    monkeypatch.setattr(media,'STORE',tmp_path)
    ident='f'*32;folder=media.item('music',ident);folder.mkdir(parents=True)
    track=np.sin(np.arange(96000)*.02).astype(np.float32)*.1
    sf.write(folder/'audio.wav',np.repeat(track[:,None],2,axis=1),24000)
    monkeypatch.setattr(music,'read_track',lambda _:dict(id=ident,duration=4))
    scene=dict(start=0,duration=4,music_id=ident,music_gain=.2)
    audio=np.zeros((96000,2),dtype=np.float32)
    original=mix_scene_music(audio,[scene])
    regions=[dict(scene,start=i*2,duration=2,region_offset=i*2,region_duration=4) for i in range(2)]
    assert np.array_equal(original,mix_scene_music(audio,regions))
