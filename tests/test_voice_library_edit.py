from test_voice_enrollment import client, wave
import voice_engine as engine

HEAD={'x-ember-request':'1'}

def create(client):
    return client.post('/voices',headers=HEAD,data={'name':'Synthetic','language':'ru','mode':'extended'},files={'file':('first.wav',wave(4))}).json()['id']

def test_revision_keeps_id_and_old_reference(client,tmp_path):
    vid=create(client);old=engine.reference(vid)
    r=client.post('/voices/'+vid+'/samples',headers=HEAD,data={'keep':'[]'},files={'file':('second.wav',wave(5,.2))})
    assert r.status_code==200
    assert engine.reference(vid)!=old
    assert __import__('pathlib').Path(old).is_file()
    assert [v['id'] for v in engine.profiles() if v['id'].startswith('voice_')]==[vid]
    samples=client.get('/voices/'+vid+'/samples').json()['samples']
    assert samples==[{'id':'0','name':'second.wav'}]
    assert client.get('/voices/'+vid+'/samples/0').content==wave(5,.2)
    r=client.post('/voices/'+vid+'/samples',headers=HEAD,data={'keep':'["0"]'},files={'file':('third.wav',wave(4))})
    assert r.status_code==200
    assert len(client.get('/voices/'+vid+'/samples').json()['samples'])==2

def test_reject_invalid_update_preserves_reference(client):
    vid=create(client);old=engine.reference(vid)
    for keep in ('[]','["../../x"]','["0","0"]'):
        assert client.post('/voices/'+vid+'/samples',headers=HEAD,data={'keep':keep}).status_code==400
    assert client.post('/voices/'+vid+'/samples',headers=HEAD,data={'keep':'[]'},files={'file':('bad.wav',wave(4,0))}).status_code==400
    assert engine.reference(vid)==old

def test_archive_preserves_existing_reference_and_variant(client):
    vid=create(client)
    variant=client.post('/voices/'+vid+'/variant',headers=HEAD,json={'name':'Variant'}).json()['id']
    old=engine.reference(variant)
    assert client.post('/voices/'+vid+'/archive',headers=HEAD).status_code==200
    assert vid not in [v['id'] for v in engine.profiles()]
    assert engine.reference(variant)==old

def test_builtin_revision_survives_metadata_edit(client):
    vid=next(v['id'] for v in engine.profiles() if v['id'].startswith('library_'))
    r=client.post('/voices/'+vid+'/samples',headers=HEAD,data={'keep':'[]'},files={'file':('replacement.wav',wave(4))})
    assert r.status_code==200
    ref=engine.reference(vid)
    assert client.post('/voices/'+vid,headers=HEAD,json={'name':'Edited','category':'narrator','language':'ru','gender':'female'}).status_code==200
    assert engine.reference(vid)==ref

def test_no_unprotected_mutation(client):
    vid=create(client)
    assert client.post('/voices/'+vid+'/archive').status_code==403
    assert client.post('/voices/'+vid+'/samples',data={'keep':'[]'}).status_code==403


def test_sample_download_preserves_source_bytes_and_name(client):
    vid=create(client)
    inline=client.get('/voices/'+vid+'/samples/0')
    download=client.get('/voices/'+vid+'/samples/0?download=true')
    assert download.status_code==200 and download.content==wave(4)==inline.content
    assert 'attachment;' in download.headers['content-disposition']
    assert 'first.wav' in download.headers['content-disposition']
    assert 'content-disposition' not in inline.headers
    assert client.get('/voices/'+vid+'/samples/999?download=true').status_code==404
