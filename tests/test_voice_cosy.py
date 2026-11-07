import pytest
from ember_video.voice_cosy_control import render_plan,instruction
from ember_video.voice_processing import Processing
from ember_video.voice_training import Create,EditClip

def test_instructions_and_native_events_are_not_spoken_labels():
    result=render_plan({'text':'[happy] One [laughter] two. [pause=0.3][sad] Three.','speed':1.1},lambda s:[s])
    assert [r['style'] for r in result]==['happy','sad']
    assert result[0]['text']=='One [laughter] two.'
    assert result[1]['pause_before']==.3
    assert result[0]['instruction']!=result[1]['instruction']
    assert all(x['instruction'].endswith('<|endofprompt|>') for x in result)
    assert all(x['speed']==1.1 for x in result)

@pytest.mark.parametrize('source',['[unknown] text','[pause=999] text','[happy]'])
def test_invalid_markup(source):
    with pytest.raises(ValueError):render_plan({'text':source},lambda s:[s])

def test_cosy_is_separate_model_and_training_engine():
    assert Processing(model='cosyvoice3').model=='cosyvoice3'
    assert Create(name='Synthetic',language='ru',engine='cosyvoice3').engine=='cosyvoice3'
    assert Create(name='Synthetic',language='ru').engine=='auto'
    assert EditClip(id='a'*16,text='fixture',style='tired').style=='tired'

def test_prompt_catalogs_match():
    from ember_video.i18n import CATALOGS
    from ember_video.voice_cosy_control import STYLES
    for style in STYLES:
        key='ui.local_voice.cosy_prompt_'+style
        assert CATALOGS['ru'][key]==CATALOGS['he'][key]
        assert instruction(style)==CATALOGS['ru'][key]

def test_chat_training_forwards_engine(monkeypatch):
    from ember_video import gateway
    captured=[]
    monkeypatch.setattr(gateway,'media_request',lambda request,path,body:captured.append(body) or body)
    gateway.create_voice_training('fixture-request','Synthetic','ru',engine='cosyvoice3')
    assert captured[0]['engine']=='cosyvoice3'

def test_sentences_keep_context_and_repeated_styles_do_not_split():
    text='First sentence has enough words to cross the old sixty character limit. A short ending.'
    result=render_plan({'text':'[happy] '+text+' [happy] Another sentence.'})
    assert len(result)==1
    assert result[0]['text']==text+' Another sentence.'
    assert len(render_plan({'text':text+' [pause=0.3] '+text}))==2
    assert len(render_plan({'text':'[happy] '+text+' [sad] '+text}))==2

def test_long_text_is_bounded_without_word_loss():
    from ember_video.voice_cosy_control import connected_chunks
    text=('One complete sentence. '*70)+' '.join(['long']*150)
    result=connected_chunks(text)
    assert all(len(x)<=400 for x in result)
    assert ' '.join(result).split()==text.split()

def test_join_ramps_preserve_samples_and_middle():
    import numpy as np
    from ember_video.voice_cosy_join import smooth_edges
    wave=np.ones(2400,dtype=np.float32)*.3
    out=smooth_edges(wave,24000)
    assert len(out)==len(wave) and out[0]==0 and out[-1]==0
    np.testing.assert_array_equal(out[120:-120],wave[120:-120])
    np.testing.assert_array_equal(wave,np.full(2400,.3,dtype=np.float32))
    assert len(smooth_edges(np.zeros(0),24000))==0

def test_onset_impulse_repair_preserves_length_and_other_samples():
    import numpy as np
    from ember_video.voice_cosy_join import repair_onset
    sr=24000;wave=np.zeros(sr,dtype=np.float32);wave[720:724]=[.1,-.2,.15,-.05]
    wave[3000:]=.1*np.sin(np.arange(sr-3000)*.03)
    fixed,report=repair_onset(wave,sr)
    assert report['repaired'] and len(fixed)==len(wave)
    assert np.max(np.abs(fixed[:1500]))==0
    np.testing.assert_array_equal(fixed[1500:],wave[1500:])

def test_continuous_onset_and_later_consonants_are_untouched():
    import numpy as np
    from ember_video.voice_cosy_join import repair_onset
    sr=24000
    for offset in (0,600,3000):
        wave=np.zeros(sr,dtype=np.float32)
        wave[offset:]=.1*np.sin(np.arange(sr-offset)*.05)
        fixed,report=repair_onset(wave,sr)
        assert not report['repaired']
        np.testing.assert_array_equal(fixed,wave)
