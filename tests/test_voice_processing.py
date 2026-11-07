import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from voice_processing import Processing,effective,save,phrases

def test_global_voice_override_and_inheritance(tmp_path):
    save(tmp_path,'global',{'speed':1.1,'sentence_pause':.4})
    assert effective(tmp_path,'new_voice')['speed']==1.1
    save(tmp_path,'voice_a',{'speed':.9,'echo':.2})
    assert effective(tmp_path,'voice_a')['speed']==.9
    assert effective(tmp_path,'voice_b')['speed']==1.1
    save(tmp_path,'voice_a',None)
    assert effective(tmp_path,'voice_a')['speed']==1.1

def test_bounds_and_clean_defaults():
    assert Processing().echo==0 and Processing().speed==1
    for field,value in [('echo',1),('speed',0),('sentence_pause',10),('gain',-1)]:
        with pytest.raises(ValueError):Processing(**{field:value})

def test_punctuation_preserved_and_pause_policy():
    result=list(phrases('Hello, friend. Next!',.4,.2,lambda x:[x]))
    assert result==[('Hello,',.2),('friend.',.4),('Next!',.4)]
    assert list(phrases('Hello, friend.',.4,0,lambda x:[x]))==[('Hello, friend.',.4)]


def test_narrative_preserves_words_and_separates_beats():
    from voice_processing import narrative_phrases
    text='First sentence. Still connected. Really? Yes!\n\nFinal punchline.'
    result=list(narrative_phrases(text,.16,0,lambda x:[x]))
    assert result==[('First sentence. Still connected. Really?',.6),('Yes!',.8),('Final punchline.',.8)]
    assert ' '.join(t for t,p in result).split()==text.split()
    assert list(narrative_phrases('Wait… Then.',.9,0,lambda x:[x]))==[('Wait…',.6),('Then.',.8)]


def test_hebrew_and_phrasing_settings_roundtrip(tmp_path):
    save(tmp_path,'voice_a',dict(hebrew_frontend='phonikud',phrasing='narrative'))
    assert effective(tmp_path,'voice_a')['hebrew_frontend']=='phonikud'
    assert effective(tmp_path,'voice_a')['phrasing']=='narrative'
    assert effective(tmp_path,'voice_b')['hebrew_frontend']=='dicta'
    with pytest.raises(ValueError):Processing(hebrew_frontend='unknown')


@pytest.mark.parametrize('rate',[.7,.9,1.1,1.3])
def test_tempo_changes_duration_preserves_pitch_and_no_echo_tail(rate):
    import numpy as np
    pytest.importorskip("av")
    from voice_processing import change_tempo
    sr=24000
    tone=(.2*np.sin(2*np.pi*220*np.arange(sr*2)/sr)).astype('float32')
    source=np.concatenate([np.zeros(sr//2,dtype='float32'),tone,np.zeros(sr//2,dtype='float32')])
    output=change_tempo(source,sr,rate)
    assert abs(len(output)-len(source)/rate)<sr*.06
    center=output[len(output)//2-sr//4:len(output)//2+sr//4]
    peak=np.argmax(abs(np.fft.rfft(center)))*sr/len(center)
    assert abs(peak-220)<4
    assert np.max(abs(output[-sr//5:]))<1e-5
    assert np.isfinite(output).all()


def test_tempo_identity_and_empty():
    import numpy as np
    pytest.importorskip("av")
    from voice_processing import change_tempo
    data=np.array([.1,.2],dtype='float32')
    assert change_tempo(data,24000,1) is data
    assert len(change_tempo(np.array([],dtype='float32'),24000,.8))==0
