import json
import pytest
from fastapi import HTTPException
from ember_video import media, projects, social


def test_import_queues_existing_project_and_rejects_local(tmp_path, monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    queued=[]
    monkeypatch.setattr(media,'queue',lambda spec: queued.append(spec) or dict(id='a'*32,status='queued'))
    project=projects.create(projects.Project(title='fixture'))
    result=media.import_video(media.ImportVideo(download_url='https://example.org/video.mp4',name='fixture',project_id=project['id']))
    assert result['project_id']==project['id'] and queued[0]['kind']=='import_video'
    for url in ('sandbox:/mnt/data/video.mp4','file:///secret','http://127.0.0.1/video'):
        with pytest.raises(HTTPException):media.import_video(media.ImportVideo(download_url=url,name='fixture'))
    assert len(projects.listing())==1


def test_import_is_publishable_only_when_ready_and_same_project(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    project=projects.create(projects.Project(title='fixture'))
    ident='b'*32
    media.write(media.item('jobs',ident)/'spec.json',dict(project=project))
    media.write(media.item('jobs',ident)/'status.json',dict(kind='import_video',status='ready'))
    (media.item('jobs',ident)/'output.mp4').write_bytes(b'validated-video-fixture')
    projects.approve_video(project['id'],projects.VideoApproval(video_job_id=ident))
    draft=social.Draft(project_id=project['id'],video_job_id=ident,platform='youtube',title='fixture')
    social.validate_draft(draft)
    assert media.renders()[0]['id']==ident
    media.write(media.item('jobs',ident)/'status.json',dict(kind='import_video',status='running'))
    with pytest.raises(HTTPException):social.validate_draft(draft)


def test_import_worker_preserves_bytes_and_removes_url(tmp_path,monkeypatch):
    av=pytest.importorskip('av')
    from ember_video import media_worker, media_download
    source=tmp_path/'source.mp4'
    import numpy as np
    with av.open(str(source),'w') as output:
        stream=output.add_stream('libx264',rate=24);stream.width=32;stream.height=32;stream.pix_fmt='yuv420p'
        for _ in range(24):
            for packet in stream.encode(av.VideoFrame.from_ndarray(np.zeros((32,32,3),dtype=np.uint8),format='rgb24')):output.mux(packet)
        for packet in stream.encode():output.mux(packet)
    folder=tmp_path/'job';folder.mkdir()
    media.write(folder/'spec.json',dict(kind='import_video',download_url='https://example.org/video.mp4',project={'id':'c'*32}))
    monkeypatch.setattr(media_download,'download',lambda url,**kwargs:kwargs['destination'].write_bytes(source.read_bytes()))
    media_worker.run(folder)
    assert (folder/'output.mp4').read_bytes()==source.read_bytes()
    assert json.loads((folder/'status.json').read_text())['status']=='ready'
    assert 'download_url' not in json.loads((folder/'spec.json').read_text())
    assert not (folder/'import.part').exists()


def test_find_existing_video_by_expired_link_without_import(monkeypatch):
    from ember_video import gateway
    ident='d'*32
    rows=[dict(id=ident,project_id='e'*32)]
    calls=[]
    monkeypatch.setattr(gateway.audio_client,'request',lambda path: calls.append(path) or rows)
    monkeypatch.setattr(gateway,'get_video_job',lambda jid:dict(id=jid,status='ready'))
    result=gateway.find_ready_video(gateway.PUBLIC+'/media-file/'+ident+'/video?expires=1&signature=old')
    assert result['found'] and result['video_job_id']==ident and result['project_id']=='e'*32
    assert calls==['/media/renders']
    assert not gateway.find_ready_video('sandbox:/mnt/data/video.mp4')['found']
    assert not gateway.find_ready_video('https://example.org/media-file/'+ident+'/video')['found']
