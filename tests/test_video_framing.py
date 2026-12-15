import io
import numpy as np
import pytest
from PIL import Image
from pydantic import ValidationError
from ember_video import projects, media, media_worker, scene_builder
from ember_video.scene_visual import SceneVisual


def bands():
    pixels = np.zeros((90, 160, 3), dtype=np.uint8)
    pixels[:, :53, 0] = 255
    pixels[:, 53:107, 1] = 255
    pixels[:, 107:, 2] = 255
    return Image.fromarray(pixels)


def test_cover_can_keep_left_or_right_subject_and_contain_keeps_both():
    image = bands()
    for x, channel in [(0, 0), (.5, 1), (1, 2)]:
        frame = media_worker.picture(image, (50, 90), 'none', 0, {'frame_x': x})
        assert np.asarray(frame)[45, 25, channel] > 240
    frame = np.asarray(media_worker.picture(image, (90, 160), 'zoom_in', 1, {'frame_fit': 'contain'}))
    assert frame[0].max() == 0 and frame[-1].max() == 0
    assert frame[80, 5, 0] > 240 and frame[80, 85, 2] > 240


def test_patch_persists_framing_without_changing_voice_or_speed(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, 'STORE', tmp_path)
    project = projects.create(projects.Project(title='fixture', scenes=[projects.Scene(
        id='a'*32, title='source', audio_job_id='b'*24, clip_speed=1.2,
        shots=[projects.Shot(start=0, end=5, image_id='c'*32)])]))
    result = scene_builder.edit_scene(project['id'], scene_builder.ScenePatch(
        revision=1, scene_id='a'*32, changes={'frame_x': 0, 'frame_x_end': 1,'frame_zoom':1.3,'frame_zoom_end':1.5}))
    scene = projects.read(project['id'])['scenes'][0]
    assert scene['frame_x'] == 0 and scene['frame_x_end'] == 1
    assert scene['frame_zoom']==1.3 and scene['frame_zoom_end']==1.5
    assert scene['audio_job_id'] == 'b'*24 and scene['clip_speed'] == 1.2
    scene_builder.edit_scene(project['id'], scene_builder.ScenePatch(
        revision=result['revision'], scene_id='a'*32, shot_index=0, changes={'frame_fit': 'contain'}))
    assert projects.read(project['id'])['scenes'][0]['shots'][0]['frame_fit'] == 'contain'
    for bad in [-.01, 1.01, float('nan')]:
        with pytest.raises(ValidationError):
            projects.Scene(id='a'*32, title='bad', frame_x=bad)


def test_reframe_continuity_after_region_split(tmp_path, monkeypatch):
    monkeypatch.setattr(media, 'STORE', tmp_path)
    data = io.BytesIO(); bands().save(data, 'PNG')
    ident = media.asset(data.getvalue(), 'fixture')['id']
    scene = projects.Scene(id='a'*32, title='pan', image_id=ident,
                           duration=4, frame_x=0, frame_x_end=1, frame_zoom=1.3,frame_zoom_end=1.8).model_dump()
    project = dict(scenes=[scene])
    scene_builder.split_region(project, scene['id'], 2)
    whole = SceneVisual(scene, (50, 90))
    right = SceneVisual(project['scenes'][1], (50, 90))
    try:
        assert np.array_equal(np.asarray(whole.frame(2.5)), np.asarray(right.frame(.5)))
    finally:
        whole.close(); right.close()


def test_actual_video_export_respects_crop_and_letterbox(tmp_path, monkeypatch):
    import av
    from fractions import Fraction
    from ember_video import scene_render_cache
    from ember_video.media_options import OutputSettings
    monkeypatch.setattr(media, 'STORE', tmp_path/'media')
    monkeypatch.setattr(scene_render_cache, 'STORE', tmp_path/'media')
    monkeypatch.setattr('ember_video.media_options.dimensions', lambda _: (90, 160))
    clip = media.item('clips', 'c'*32)/'video.mp4'; clip.parent.mkdir(parents=True)
    with av.open(str(clip), 'w') as out:
        stream = out.add_stream('libx264', rate=24)
        stream.width = 160; stream.height = 90; stream.pix_fmt = 'yuv420p'
        for n in range(24):
            frame = av.VideoFrame.from_image(bands()); frame.pts = n; frame.time_base = Fraction(1, 24)
            for packet in stream.encode(frame): out.mux(packet)
        for packet in stream.encode(): out.mux(packet)
    scenes = [projects.Scene(id=c*32, title=c, duration=1, clip_id='c'*32,
                            frame_fit=fit, frame_x=x).model_dump()
              for c, fit, x in [('a', 'cover', 0), ('b', 'cover', 1), ('d', 'contain', .5)]]
    scenes.append(projects.Scene(id='e'*32,title='zoom',duration=1,clip_id='c'*32,
                                 frame_fit='contain',frame_zoom=1.5).model_dump())
    resolved, audio = media_worker.timeline(dict(scenes=scenes))
    folder = tmp_path/'export'; folder.mkdir()
    media_worker.encode(folder, resolved, audio, {'words': []},
                        OutputSettings(subtitles='none').model_dump(), lambda **_: None)
    with av.open(str(folder/'output.mp4')) as source:
        frames = [f.to_ndarray(format='rgb24') for f in source.decode(video=0)]
    assert len(frames) == 96
    assert frames[12][80, 45, 0] > 220
    assert frames[36][80, 45, 2] > 220
    assert frames[60][0].max() < 10
    assert frames[60][80, 5, 0] > 220 and frames[60][80, 85, 2] > 220
    assert frames[60][50].max()<10 and frames[84][50].max()>220
    assert frames[84][0].max()<10


def test_precise_zoom_interpolates_and_positions_without_legacy_zoom():
    def rendered(phase,**kw):
        return np.asarray(media_worker.picture(bands(),(90,160),'zoom_in',phase,
            dict(frame_fit='contain',frame_zoom=1.3,frame_zoom_end=1.7,**kw)))
    heights=[np.count_nonzero(rendered(p).max(axis=(1,2))) for p in (0,.5,1)]
    assert heights[0]<heights[1]<heights[2]
    assert rendered(.5,frame_y=0)[0].max()>200
    assert rendered(.5,frame_y=1)[-1].max()>200
    assert rendered(.5,frame_x=0)[80,0,0]>220
    assert rendered(.5,frame_x=1)[80,-1,2]>220
    for bad in (0,4.01,float('nan'),float('inf')):
        with pytest.raises(ValidationError):projects.Scene(id='a'*32,title='bad',frame_zoom=bad)
