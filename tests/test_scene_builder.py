import io
import numpy as np
import pytest
from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from ember_video import media,projects,scene_builder
from ember_video.animation import Layer,draw_layers

def test_named_template_previews_are_real_animated_images():
    from ember_video.effect_templates import IDS
    for ident in IDS:
        response=scene_builder.template_demo(ident)
        with Image.open(io.BytesIO(response.body)) as image:
            assert image.size==(240,160) and image.n_frames>1

@pytest.mark.parametrize('kind',['smoke','sparks'])
def test_particle_frames_are_deterministic_and_animated(kind):
    base=Image.new('RGB',(240,240));layer=Layer(kind=kind,motion='none',y=.5).model_dump()
    first=np.asarray(draw_layers(base,[layer],.3));second=np.asarray(draw_layers(base,[layer],.8))
    assert first.any() and not np.array_equal(first,second)
    assert np.array_equal(first,np.asarray(draw_layers(base,[layer],.3)))
    assert not np.asarray(draw_layers(base,[dict(layer,start=1)],.3)).any()

def test_speed_scale_and_limits():
    base=Image.new('RGB',(240,240));layer=Layer(kind='ring',motion='pop',y=.5).model_dump()
    assert not np.array_equal(draw_layers(base,[layer],.1),draw_layers(base,[dict(layer,speed=3)],.1))
    assert not np.array_equal(draw_layers(base,[layer],2),draw_layers(base,[dict(layer,end_scale=2)],2))
    for key,value in [('speed',0),('end_scale',4),('intensity',float('nan'))]:
        with pytest.raises(ValidationError):Layer(text='x',**{key:value})

def test_unsaved_preview_does_not_modify_project(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects');monkeypatch.setattr(media,'STORE',tmp_path/'media')
    app=FastAPI();app.include_router(scene_builder.router);client=TestClient(app)
    scene=dict(id='a'*32,title='fixture',duration=3,layers=[Layer(kind='smoke').model_dump()])
    response=client.post('/scene-builder/frame',json=dict(scene=scene,seconds=.5,orientation='landscape'))
    assert response.status_code==200 and Image.open(io.BytesIO(response.content)).size==(480,270)
    assert not (tmp_path/'projects').exists()
    assert client.post('/scene-builder/frame',json=dict(scene=scene,seconds=-1)).status_code==422
    assert client.get('/scene-builder/demo/pop').headers['content-type']=='image/gif'
    ticket=client.post('/scene-builder/frame-ticket',json=dict(scene=scene,seconds=.5)).json()
    image=client.get(ticket['url'])
    assert image.status_code==200 and Image.open(io.BytesIO(image.content)).size==(270,480)
    assert client.get('/scene-builder/frames/missing').status_code==404

def test_new_effects_survive_save_and_actual_export(tmp_path,monkeypatch):
    from ember_video import media_worker,media_options
    import av
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects');monkeypatch.setattr(media,'STORE',tmp_path/'media')
    buffer=io.BytesIO();Image.new('RGB',(120,120),'navy').save(buffer,'PNG');asset=media.asset(buffer.getvalue(),'fixture')
    layers=[Layer(kind='smoke',motion='none',y=.5,speed=1.7),Layer(kind='sparks',motion='none',y=.5,intensity=1.3)]
    project=projects.create(projects.Project(title='fixture',scenes=[projects.Scene(id='a'*32,title='fixture',duration=1,image_id=asset['id'],layers=layers)]))
    assert projects.read(project['id'])['scenes'][0]['layers'][0]['speed']==1.7
    monkeypatch.setattr(media_options,'dimensions',lambda _: (120,120))
    scenes,audio=media_worker.timeline(project);out=tmp_path/'export';out.mkdir()
    media_worker.encode(out,scenes,audio,{'words':[]},media_options.OutputSettings(subtitles='none').model_dump(),lambda **_:None)
    with av.open(str(out/'output.mp4')) as video:frames=list(video.decode(video=0))
    assert len(frames)==24 and not np.array_equal(frames[2].to_ndarray(),frames[15].to_ndarray())
