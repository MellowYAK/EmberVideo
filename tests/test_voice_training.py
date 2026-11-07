import json
import pytest
from test_voice_enrollment import client,wave
from ember_video import voice_training as vt
from ember_video.voice_job_io import write_json
HEAD={'x-ember-request':'1'}

def create(client,**kw):
    return client.post('/voice-training/sessions',headers=HEAD,json=dict(name='Synthetic',language='ru',**kw))

def reviewed(client,monkeypatch):
    monkeypatch.setattr(vt.pool,'submit',lambda *a:None)
    row=create(client).json();p=vt.folder(row['id'])
    row['status']='review';vt.put(row)
    clips=[dict(id=f'{i:016x}',text='Synthetic fixture',duration=5,included=True) for i in range(6)]
    write_json(p/'dataset.json',clips)
    response=client.post('/voice-training/sessions/'+row['id']+'/review',headers=HEAD,json=dict(revision=1,clips=[{k:c[k] for k in ('id','text','included')} for c in clips]))
    assert response.status_code==200
    return response.json()

def test_originals_snapshot_not_short_reference(client):
    raw=wave(24)
    vid=client.post('/voices',headers=HEAD,data=dict(name='Source',mode='extended',language='ru'),files={'file':('original.wav',raw)}).json()['id']
    row=create(client,voice_id=vid).json();p=vt.folder(row['id'])
    assert (p/(row['sources'][0]['id']+'.source')).read_bytes()==raw
    assert row['engine']=='espeech_ru' and row['status']=='draft'

def test_upload_review_lifecycle_and_stale_revision(client,monkeypatch):
    row=reviewed(client,monkeypatch);base='/voice-training/sessions/'+row['id']
    assert client.post(base+'/train',headers=HEAD,json=dict(revision=1)).status_code==409
    assert client.post(base+'/train',headers=HEAD,json=dict(revision=row['revision'],steps=4)).status_code==200
    assert client.post(base+'/train',headers=HEAD,json=dict(revision=row['revision'],steps=4)).status_code==409
    assert client.post(base+'/register',headers=HEAD,json={}).status_code==409
    assert client.post(base+'/cancel',headers=HEAD,json={}).status_code==200
    assert (vt.folder(row['id'])/'cancel').exists()
    vt.recover();assert vt.read(row['id'])['status']=='interrupted'
    assert client.post(base+'/retry',headers=HEAD,json={}).json()['status']=='review'

def test_unreviewed_and_invalid_inputs(client,monkeypatch):
    row=create(client).json();base='/voice-training/sessions/'+row['id']
    assert client.post(base+'/prepare',headers=HEAD,json={}).status_code==400
    assert client.post(base+'/train',headers=HEAD,json=dict(revision=1)).status_code==409
    assert client.post(base+'/sources',headers=HEAD,files={'file':('sample.wav',wave(4))}).status_code==200
    assert client.get(base+'/clips/not-a-clip').status_code==404
    assert create(client,voice_id='../bad').status_code==400
    assert client.post('/voice-training/sessions',json=dict(name='x',language='he')).status_code==403
    row['status']='review';vt.put(row)
    assert client.post(base+'/train',headers=HEAD,json=dict(revision=1)).status_code==409

def test_review_requires_exact_clip_set(client,monkeypatch):
    row=reviewed(client,monkeypatch)
    response=client.post('/voice-training/sessions/'+row['id']+'/review',headers=HEAD,json=dict(revision=row['revision'],clips=[dict(id='0'*16,text='x',included=True)]))
    assert response.status_code==400

def test_paged_review_requires_every_clip(client):
    row=create(client).json();row['status']='review';vt.put(row)
    clips=[dict(id=f'{i:016x}',text='Fixture',included=True,duration=5) for i in range(6)]
    write_json(vt.folder(row['id'])/'dataset.json',clips)
    base='/voice-training/sessions/'+row['id']
    page=client.get(base+'?offset=2&limit=2').json()
    assert page['clip_count']==6 and [x['id'] for x in page['clips']]==[x['id'] for x in clips[2:4]]
    for i,c in enumerate(clips):
        row=client.post(base+'/review',headers=HEAD,json=dict(revision=row['revision'],partial=True,clips=[{k:c[k] for k in ('id','text','included')}])).json()
        assert row['reviewed']==(i==5)

def test_registration_routes_real_adapter_and_preserves_source(client):
    row=create(client).json();p=vt.folder(row['id'])
    (p/'reference.wav').write_bytes(wave(4));(p/'adapter.pt').write_bytes(b'synthetic-checkpoint')
    sid='e'*16;original=wave(24);(p/(sid+'.source')).write_bytes(original)
    row['sources']=[dict(id=sid,name='original.wav')]
    row['status']='trained';vt.put(row)
    base='/voice-training/sessions/'+row['id']
    saved=client.post(base+'/register',headers=HEAD,json={}).json()
    vid=saved['trained_voice_id']
    assert client.post(base+'/register',headers=HEAD,json={}).json()['trained_voice_id']==vid
    assert vt.voice_adapter(vid,'espeech_ru','ru')==p/'adapter.pt'
    with pytest.raises(ValueError,match='training_model_mismatch'):vt.voice_adapter(vid,'chatterbox','he')
    assert vt.voice_adapter('general','chatterbox','he') is None
    next_session=create(client,voice_id=vid).json()
    assert (vt.folder(next_session['id'])/(next_session['sources'][0]['id']+'.source')).read_bytes()==original

def test_preparation_uses_later_original_audio(client,monkeypatch):
    import sys,types
    from ember_video.voice_training_worker import prepare
    row=create(client).json();p=vt.folder(row['id']);source='f'*16
    (p/(source+'.source')).write_bytes(wave(44));row['sources']=[dict(id=source,name='fixture.wav')]
    class ASR:
        def __init__(self,*a,**kw):pass
        def transcribe(self,*a,**kw):
            return ([types.SimpleNamespace(words=[types.SimpleNamespace(start=s,end=s+3,word='fixture')]) for s in (1,20,40)],None)
    monkeypatch.setitem(sys.modules,'faster_whisper',types.SimpleNamespace(WhisperModel=ASR))
    prepare(p,row)
    clips=json.loads((p/'dataset.json').read_text())
    assert len(clips)==3 and clips[-1]['start']>39
    assert all((p/'clips'/(c['id']+'.wav')).exists() for c in clips)

def test_lora_update_and_merged_equivalence(tmp_path):
    torch=pytest.importorskip('torch')
    from ember_video.voice_training_lora import attach,merge,save
    model=torch.nn.Sequential();model.add_module('q_proj',torch.nn.Linear(3,4));original=__import__('copy').deepcopy(model)
    names=attach(model);x=torch.randn(2,3);loss=model(x).square().mean();loss.backward()
    opt=torch.optim.SGD([p for p in model.parameters() if p.requires_grad],lr=.1);opt.step()
    assert model.q_proj.base.weight.grad is None
    assert not torch.equal(model.q_proj.b.weight,torch.zeros_like(model.q_proj.b.weight))
    path=tmp_path/'adapter.pt';save(model,names,path);merge(original,path)
    torch.testing.assert_close(original(x),model(x),atol=1e-6,rtol=1e-5)
