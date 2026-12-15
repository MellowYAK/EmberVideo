import io
import time
import base64
from urllib.parse import urlsplit
import pytest
from PIL import Image
from fastapi import HTTPException
from fastapi.testclient import TestClient
from ember_video import gateway, auth, media, projects


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, 'HOME', tmp_path/'auth')
    monkeypatch.setattr(media, 'STORE', tmp_path/'media')
    monkeypatch.setattr(projects, 'STORE', tmp_path/'projects')
    project=projects.create(projects.Project(title='upload fixture'))
    def request(path, data=None):
        if path.startswith('/projects/'):return projects.read(path.split('/')[-1])
        assert path=='/media/assets/bytes'
        return media.upload_bytes(media.ImageBytes(**data))
    monkeypatch.setattr(gateway.audio_client,'request',request)
    image=io.BytesIO();Image.new('RGB',(32,48),'blue').save(image,format='PNG')
    return project, image.getvalue(), TestClient(gateway.app)


def test_upload_stores_project_image_and_retry_is_idempotent(setup):
    project, raw, client=setup
    ticket=gateway.prepare_image_upload(project['id'],'scene one')
    path=urlsplit(ticket['upload_url']).path
    result=client.put(path,content=raw)
    assert result.status_code==200
    data=result.json()
    assert data['project_id']==project['id'] and (data['width'],data['height'])==(32,48)
    assert client.put(path,content=raw).json()==data
    assert client.put(path,content=raw+b'changed').status_code==409
    assert len(media.assets())==1
    assert projects.workspace(project['id'])['assets'][0]['asset_id']==data['id']


def test_invalid_expired_and_oversized_uploads(setup):
    project, raw, client=setup
    assert client.put('/image-upload/unknown',content=raw).status_code==403
    ticket=gateway.prepare_image_upload(project['id'],'fixture')
    path=urlsplit(ticket['upload_url']).path
    assert client.put(path,content=b'x'*(20*1024*1024+1)).status_code==413
    assert client.put(path,content=b'not an image').status_code==400
    token=path.rsplit('/',1)[-1]
    with auth.db() as conn:conn.execute("UPDATE records SET expires=? WHERE kind='image_upload' AND id=?",(time.time()-1,auth.digest(token)))
    assert client.put(path,content=raw).status_code==403
    assert not media.assets()


def test_missing_project_and_invalid_base64(setup):
    project,raw,client=setup
    with pytest.raises(HTTPException):gateway.prepare_image_upload('a'*32,'fixture')
    with pytest.raises(HTTPException):media.upload_bytes(media.ImageBytes(project_id=project['id'],data_base64='!'))


def test_chat_file_contract_and_rotating_url_retry(setup,monkeypatch):
    import asyncio
    project,raw,client=setup
    tool=next(t for t in asyncio.run(gateway.mcp.list_tools()) if t.name=='import_chat_image')
    assert tool.meta['openai/fileParams']==['file']
    schema=tool.inputSchema['$defs']['ChatImageFile']
    assert set(schema['required'])=={'file_id','download_url'}
    assert set(schema['properties'])=={'file_id','download_url','mime_type','file_name'}
    calls=[]
    def imported(url,name,pid):
        calls.append(url)
        return media.upload_bytes(media.ImageBytes(project_id=pid,name=name,data_base64=base64.b64encode(raw).decode()))
    monkeypatch.setattr(gateway,'import_storyboard_image',imported)
    first=gateway.import_chat_image(project['id'],gateway.ChatImageFile(file_id='file-fixture',download_url='https://example.com/first'))
    second=gateway.import_chat_image(project['id'],gateway.ChatImageFile(file_id='file-fixture',download_url='https://example.com/refreshed'))
    assert second==dict(first,reused=True) and len(calls)==1
    assert projects.workspace(project['id'])['assets'][0]['asset_id']==first['id']
    with pytest.raises(HTTPException):gateway.import_chat_image('b'*32,gateway.ChatImageFile(file_id='file-fixture',download_url='https://example.com/first'))
    assert len(calls)==1
