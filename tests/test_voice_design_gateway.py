import asyncio,time
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from ember_video import auth,gateway

def test_voice_file_contract_and_retry(tmp_path,monkeypatch):
    monkeypatch.setattr(auth,'HOME',tmp_path)
    calls=[]
    def request(path,data=None,**kw):
        calls.append((path,data));return dict(id='voice_'+'a'*24)
    monkeypatch.setattr(gateway.audio_client,'request',request)
    f=gateway.ChatImageFile(file_id='file-test',download_url='https://example.org/one')
    a=gateway.import_chat_voice(f,'Test')
    b=gateway.import_chat_voice(f.model_copy(update={'download_url':'https://example.org/two'}),'Test')
    assert a['id']==b['id'] and b['reused'] and len(calls)==1
    tool=next(t for t in asyncio.run(gateway.mcp.list_tools()) if t.name=='import_chat_voice')
    assert tool.meta['openai/fileParams']==['file']

def test_upload_ticket_replay_and_expiry(tmp_path,monkeypatch):
    import httpx
    monkeypatch.setattr(auth,'HOME',tmp_path)
    calls=[]
    def post(*args,**kwargs):
        calls.append(kwargs);return httpx.Response(200,json={'id':'voice_'+'b'*24})
    monkeypatch.setattr(httpx,'post',post)
    client=TestClient(gateway.app)
    path=urlsplit(gateway.prepare_voice_upload('Test')['upload_url']).path
    assert client.put(path,content=b'fixture').status_code==200
    assert client.put(path,content=b'fixture').status_code==200 and len(calls)==1
    assert client.put(path,content=b'changed').status_code==409
    assert client.put('/voice-upload/missing',content=b'fixture').status_code==403
    token=path.rsplit('/',1)[-1]
    with auth.db() as c:c.execute("UPDATE records SET expires=? WHERE kind='voice_upload' AND id=?",(time.time()-1,auth.digest(token)))
    assert client.put(path,content=b'fixture').status_code==403

def test_training_tools_and_signed_clip(tmp_path,monkeypatch):
    monkeypatch.setattr(gateway,'HOME',tmp_path)
    sid='a'*24;cid='b'*16;calls=[]
    def request(path,data=None,**kw):
        calls.append(path)
        return b'RIFFfixture' if kw.get('binary') else {'clips':[{'id':cid}],'clip_count':1}
    monkeypatch.setattr(gateway.audio_client,'request',request)
    result=gateway.get_voice_training(sid,offset=0,limit=10)
    link=result['data']['clips'][0]['audio_url'];url=urlsplit(link)
    client=TestClient(gateway.app)
    assert client.get(url.path+'?'+url.query).content==b'RIFFfixture'
    assert client.get(url.path+'?expires=1&signature=wrong').status_code==403
    names={t.name for t in asyncio.run(gateway.mcp.list_tools())}
    assert {'get_voice_training','create_voice_training','review_voice_training','control_voice_training'}<=names
    assert calls[0].endswith('?offset=0&limit=10')
