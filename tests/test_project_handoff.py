from ember_video import projects, media
from ember_video.project_handoff import build


def test_sources_ranges_notes_and_cutout_ancestry(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, 'STORE', tmp_path/'projects')
    monkeypatch.setattr(media, 'STORE', tmp_path/'media')
    clip, image, original = 'b'*32, 'c'*32, 'd'*32
    media.write(media.item('clips', clip)/'meta.json', dict(duration=30, source_url='https://example.com/source', download_url='secret'))
    media.write(media.item('assets', image)/'provenance.json', dict(source_image_id=original, crop=dict(left=.2, right=.8)))
    (media.item('clips', clip)/'video.mp4').write_bytes(b'fixture')
    project = projects.create(projects.Project(title='fixture', editorial_notes='Keep narration', scenes=[projects.Scene(
        id='a'*32, title='intro', editorial_notes='A person enters from left', clip_id=clip,
        clip_start=4, clip_end=25, clip_speed=2, duration=5,
        layers=[dict(kind='image', image_id=image, x=.3, sound_id='test_sound')])]))
    data = projects.workspace(project['id'])
    handoff = data['handoff']
    scene = handoff['scenes'][0]
    assert scene['timeline_end'] == 5
    assert scene['clip']['selected_source_end'] == 25
    assert scene['clip']['used_source_end'] == 14
    assert scene['editorial_notes'] == 'A person enters from left'
    assert len(handoff['assets']) == 3
    source = next(a for a in handoff['assets'] if a['asset_id'] == clip)
    assert source['available'] and 'download_url' not in source['meta']
    assert ('sound', 'test_sound') in {(a['kind'], a['asset_id']) for a in data['assets']}
    project['scenes'][0]['clip_loop'] = True
    assert build(project)['scenes'][0]['clip']['used_source_end'] is None
    project['scenes'][0]['duration_mode'] = 'audio'
    assert build(project)['scenes'][0]['timeline_end'] is None
    updated = projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields})
    saved = projects.save(project['id'], updated)
    assert saved['editorial_notes'] == 'Keep narration'
    assert projects.read(project['id'])['scenes'][0]['editorial_notes'] == 'A person enters from left'
