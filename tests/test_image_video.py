import json
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from ember_video import image_video as iv, media, activity, projects

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    monkeypatch.setattr(iv,'RUNTIME',tmp_path/'runtime')
    iv.RUNTIME.mkdir();(iv.RUNTIME/'installed.json').write_text('{}')
    p=media.item('assets','a'*32);p.mkdir(parents=True);(p/'image.png').write_bytes(b'synthetic image')
    monkeypatch.setattr(iv.pool,'submit',lambda *a:None)
    return tmp_path

def spec(**kw):return iv.Generate(**dict(dict(image_id='a'*32,name='fixture',prompt='camera moves slowly'),**kw))

def test_bounds_and_snapshot(local):
    for bad in [dict(frames=10000),dict(seed=-1),dict(image_id='../escape'),dict(orientation='ultra'),dict(arbitrary=True)]:
        with pytest.raises(ValidationError):spec(**bad)
    row=iv.create(spec());p=iv.folder(row['id'])
    assert (p/'input.png').read_bytes()==b'synthetic image'
    (media.item('assets','a'*32)/'image.png').write_bytes(b'changed')
    assert (p/'input.png').read_bytes()==b'synthetic image'
    assert iv.status(row['id'])['status']=='queued'
    with pytest.raises(HTTPException):iv.status('../escape')
    with pytest.raises(HTTPException):iv.video(row['id'])

def test_queue_cancel_recovery_and_install_gate(local):
    rows=[iv.create(spec()) for _ in range(3)]
    with pytest.raises(HTTPException) as err:iv.create(spec())
    assert err.value.status_code==429
    iv.cancel(rows[0]['id']);iv.run(rows[0]['id'])
    assert iv.status(rows[0]['id'])['status']=='cancelled'
    iv.recover()
    assert iv.status(rows[1]['id'])['status']=='failed'
    (iv.RUNTIME/'installed.json').unlink()
    with pytest.raises(HTTPException) as err:iv.create(spec())
    assert err.value.status_code==409

def test_result_reuses_clip_and_activity(local,monkeypatch):
    row=iv.create(spec());p=iv.folder(row['id'])
    def fake(*args,**kwargs):
        (p/'result.json').write_text(json.dumps(dict(clip_id='b'*32,duration=49/24,video_url='/stock/clips/'+'b'*32+'/video')))
    monkeypatch.setattr(iv.subprocess,'run',fake)
    iv.run(row['id']);state=iv.status(row['id'])
    assert state['status']=='ready' and state['clip_id']=='b'*32
    observed=activity.inspect('image_video',p/'status.json')
    assert observed['result']['url']=='/image-video/jobs/'+row['id']+'/video'
    assert observed['progress']==1

def test_localization_and_markup():
    from ember_video.i18n import catalog
    import re
    source=(iv.ROOT/'ember_video/image-video.html').read_text(encoding='utf-8')
    for language in ('he','ru'):
        labels=catalog(language)
        for key in re.findall('data-t="([^"]+)"',source):assert 'ui.local_voice.'+key in labels or 'server.video.'+key in labels
        assert labels['server.video.i2v_guide']

def clip(ident,duration=2,**extra):
    p=media.item('clips',ident);p.mkdir(parents=True)
    (p/'video.mp4').write_bytes(b'fixture')
    iv.write_json(p/'meta.json',dict(id=ident,name='fixture',duration=duration,**extra))

def test_continuation_source_and_lineage(local,monkeypatch):
    monkeypatch.setattr(projects,'STORE',local/'projects')
    clip('b'*32);clip('c'*32,continuation=True,source_kind='clip',source_id='b'*32)
    row=iv.create(iv.Generate(source_kind='clip',source_id='b'*32,name='next',prompt='moves forward'))
    assert not (iv.folder(row['id'])/'input.png').exists()
    assert iv.read_json(iv.folder(row['id'])/'spec.json')['source_id']=='b'*32
    for args in [dict(source_kind='clip',source_id='b'*32,image_id='a'*32),dict(source_kind='video'),dict(source_kind='image')]:
        with pytest.raises(ValidationError):iv.Generate(name='bad',prompt='moves',**args)
    new=iv.append_clip(iv.Append(clip_id='c'*32))
    assert [s['clip_id'] for s in new['scenes']]==['b'*32,'c'*32]
    before=new['scenes'].copy()
    updated=iv.append_clip(iv.Append(clip_id='c'*32,project_id=new['id'],revision=new['revision']))
    assert updated['scenes'][:-1]==before
    assert projects.read(new['id'])['revision']==2
    with pytest.raises(HTTPException) as error:iv.append_clip(iv.Append(clip_id='c'*32,project_id=new['id'],revision=1))
    assert error.value.status_code==409
    assert iv.read_json(projects.folder(new['id'])/'versions/1.json')['scenes']==before

def test_render_source_preserves_editable_snapshot(local,monkeypatch):
    monkeypatch.setattr(projects,'STORE',local/'projects')
    saved=projects.create(projects.Project(title='source',scenes=[projects.Scene(id='f'*32,title='original',image_id='a'*32)]))
    p=media.item('jobs','d'*32);p.mkdir(parents=True)
    iv.write_json(p/'status.json',dict(status='ready',kind='render'));iv.write_json(p/'spec.json',dict(project=saved));(p/'output.mp4').write_bytes(b'fixture')
    clip('c'*32,continuation=True,source_kind='video',source_id='d'*32)
    new=iv.append_clip(iv.Append(clip_id='c'*32))
    assert new['id']!=saved['id'] and new['scenes'][0]==saved['scenes'][0]
    assert projects.read(saved['id'])==saved
    assert any(s['id']=='d'*32 for s in iv.sources())

def test_imported_video_keeps_original_bytes(local,monkeypatch):
    monkeypatch.setattr(projects,'STORE',local/'projects')
    saved=projects.create(projects.Project(title='imported'))
    p=media.item('jobs','d'*32);p.mkdir(parents=True)
    iv.write_json(p/'status.json',dict(status='ready',kind='import_video',duration=4));iv.write_json(p/'spec.json',dict(kind='import_video',project=saved));(p/'output.mp4').write_bytes(b'original mp4')
    clip('c'*32,continuation=True,source_kind='video',source_id='d'*32)
    new=iv.append_clip(iv.Append(clip_id='c'*32))
    assert len(new['scenes'])==2 and new['scenes'][0]['duration']==4
    assert (media.item('clips',new['scenes'][0]['clip_id'])/'video.mp4').read_bytes()==b'original mp4'
    assert projects.read(saved['id'])==saved

def test_long_editable_project(local,monkeypatch):
    monkeypatch.setattr(projects,'STORE',local/'projects')
    clip('b'*32,3601)
    new=iv.append_clip(iv.Append(clip_id='b'*32))
    assert sum(s['duration'] for s in new['scenes'])==pytest.approx(3601)
    assert new['scenes'][-1]['clip_end']==pytest.approx(3601)
    import uuid
    value=projects.Project(title='long',scenes=[projects.Scene(id=uuid.uuid4().hex,title='part') for _ in range(101)])
    assert len(value.scenes)==101

def test_tail_extraction_exact_last_frame(tmp_path):
    np=pytest.importorskip('numpy');imageio=pytest.importorskip('imageio');pytest.importorskip('imageio_ffmpeg')
    from PIL import Image
    from ember_video.image_video_worker import last_frame
    frames=[np.full((32,32,3),v,dtype=np.uint8) for v in (0,40,80,120,160,200)]
    path=tmp_path/'source.mp4';target=tmp_path/'tail.png'
    imageio.mimwrite(path,frames,fps=24,codec='libx264',macro_block_size=1)
    last_frame(path,target)
    decoded=imageio.mimread(path)[-1]
    assert np.array_equal(np.asarray(Image.open(target)),decoded)

def test_timeline_beyond_thirty_minutes(monkeypatch):
    pytest.importorskip('soundfile')
    from ember_video import media_worker
    monkeypatch.setattr(media_worker,'RATE',1)
    scenes,audio=media_worker.timeline(dict(scenes=[dict(duration=600) for _ in range(4)]))
    assert len(audio)==2400 and scenes[-1]['start']==1800

@pytest.mark.parametrize("orientation,expected", [
    ("landscape", (1280, 720)), ("portrait", (720, 1280)), ("square", (1024, 1024))
])
def test_hd_dimensions_and_persistence(local, orientation, expected):
    request = iv.Generate(image_id='a'*32, name='HD', prompt='slow motion',
                          quality='hd', orientation=orientation)
    row = iv.create(request)
    assert iv.read_json(iv.folder(row['id'])/'spec.json')['quality'] == 'hd'
    assert iv.OUTPUT_SIZES['hd'][orientation] == expected
    generated = iv.generation_size('hd', orientation)
    assert all(size % 32 == 0 for size in generated)
    assert all(0 <= actual - target < 32 for actual, target in zip(generated, expected))
    assert iv.capabilities()['qualities']['hd'][orientation] == expected

def test_legacy_quality_default():
    assert spec().quality == 'standard'
    assert iv.generation_size('standard', 'landscape') == (512, 320)
    with pytest.raises(ValidationError):
        iv.Generate(image_id='a'*32, name='bad', prompt='motion', quality='4k')


@pytest.mark.parametrize("orientation,expected", [
    ("landscape", (800, 448)), ("portrait", (448, 800)), ("square", (576, 576))
])
def test_fast_hd_preserves_output_and_limits_generation(local, orientation, expected):
    request = iv.Generate(image_id='a'*32, name='fast HD', prompt='slow motion',
                          quality='hd_fast', orientation=orientation, frames=97)
    row = iv.create(request)
    saved = iv.read_json(iv.folder(row['id'])/'spec.json')
    assert saved['quality'] == 'hd_fast' and saved['frames'] == 97
    assert iv.generation_size('hd_fast', orientation) == expected
    assert iv.OUTPUT_SIZES['hd_fast'][orientation] == iv.OUTPUT_SIZES['hd'][orientation]
    assert max(expected) <= 800
