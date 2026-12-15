import json
import numpy as np
import pytest
from ember_video import voice_server as server,voice_enhance,gateway,auth
from ember_video.enhance_options import EnhanceOptions
from ember_video.enhance_studio import page

def test_recording_does_not_inherit_voice_or_synthesize(monkeypatch,tmp_path):
    monkeypatch.setattr(voice_enhance,'available',lambda:True)
    monkeypatch.setattr(server,'effective',lambda *a:pytest.fail('voice settings inherited'))
    body,turns=server.prepare_job(json.dumps({'mode':'enhance','use_saved':True,'cleanup':'off'}))
    assert body.cleanup=='resemble' and not body.use_saved and turns is None
    monkeypatch.setattr(server.engine,'run',lambda *a:pytest.fail('TTS invoked'))
    monkeypatch.setattr(voice_enhance,'standalone',lambda *a:dict(audio='output.wav',duration=5))
    monkeypatch.setattr(voice_enhance,'finish',lambda f,r,*a:r)
    assert server.infer(body.model_dump(),tmp_path)['duration']==5

def test_mix_preserves_length_and_bounds():
    source=np.array([.2,-.2,.4],dtype=np.float32)
    assert np.allclose(voice_enhance.mix(source,source*0,0),source)
    assert len(voice_enhance.mix(source,source*10,1,2))==3
    assert abs(voice_enhance.mix(source,source*10,1,2)).max()<=1
    with pytest.raises(ValueError):voice_enhance.mix(source,np.array([np.nan]*3),1)

@pytest.mark.parametrize('setting',[{'enhance_strength':1.1},{'enhance_steps':7},{'enhance_gain':0},{'enhance_method':'fake'}])
def test_invalid_controls(setting):
    with pytest.raises(ValueError):EnhanceOptions(**setting)

@pytest.mark.parametrize('lang',['he','ru'])
def test_page_translated(lang):
    result=page(lang)
    assert 'id="ab-switch"' in result and 'id="dropzone"' in result
    assert 'enhance_studio_title' not in result
    assert 'dir="'+('rtl' if lang=='he' else 'ltr')+'"' in result

def test_chat_upload_is_deduplicated(tmp_path,monkeypatch):
    monkeypatch.setattr(auth,'HOME',tmp_path);monkeypatch.setattr(gateway,'HOME',tmp_path)
    calls=[]
    monkeypatch.setattr(gateway,'send_chat_audio',lambda f,p,d:calls.append(json.loads(d['spec'])) or {'id':'b'*24})
    file=gateway.ChatImageFile(download_url='https://example.com/a.wav',file_id='fixture')
    first=gateway.enhance_chat_recording(file)
    assert gateway.enhance_chat_recording(file)==first and len(calls)==1
    assert calls[0]['mode']=='enhance' and calls[0]['use_saved'] is False
    assert (tmp_path/'jobs'/('b'*24+'.json')).exists()

def test_reprocess_reads_original_not_processed(tmp_path,monkeypatch):
    import asyncio
    from ember_video.enhance_studio import reprocess,Retry
    (tmp_path/'status.json').write_text(json.dumps({'status':'ready'}))
    (tmp_path/'original.wav').write_bytes(b'original')
    (tmp_path/'output.wav').write_bytes(b'processed')
    monkeypatch.setattr(server,'job_folder',lambda *a:tmp_path)
    async def submit(spec,file):
        assert file.file.read()==b'original'
        assert json.loads(spec)['mode']=='enhance'
        return {'id':'c'*24}
    monkeypatch.setattr(server,'submit',submit)
    assert asyncio.run(reprocess(Retry(job_id='a'*24)))['id']=='c'*24
