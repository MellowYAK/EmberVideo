import pytest
from ember_video.voice_dialogue import plan,render

VOICES=[{'id':'one','name':'DINON'},{'id':'two','name':'Other'}]
def settings(vid):return {'model':'chatterbox','speed':1 if vid=='one' else .9,'pronunciations':{'a':'b'}}

def test_turn_order_profiles_and_original():
    spec={'voice':'one','text':'[voice=DINON] Hello. [voice=two] Hi! [voice=one] Bye.','language':'en'}
    turns=plan(spec,VOICES,settings)
    assert [t['voice'] for t in turns]==['one','two','one']
    assert [t['text'] for t in turns]==['Hello.','Hi!','Bye.']
    assert turns[1]['speed']==.9 and spec['text'].startswith('[voice=')

def test_reject_ambiguous_missing_and_empty():
    for value in ['missing','DINON']:
        with pytest.raises(ValueError):plan({'voice':'one','text':f'[voice={value}] hi'},VOICES+[{'id':'three','name':'DINON'}],settings)
    with pytest.raises(ValueError):plan({'voice':'one','text':'[voice=one]'},VOICES,settings)
    assert plan({'text':'ordinary'},VOICES,settings) is None

def test_join_preserves_order_and_duration(tmp_path):
    sf=pytest.importorskip('soundfile');np=pytest.importorskip('numpy')
    class Engine:
        def run(self,spec,folder,progress):
            sf.write(folder/'output.wav',np.ones(2400,dtype=np.float32)*spec['level'],24000)
    result=render(Engine(),[{'voice':'one','level':.1},{'voice':'two','level':.2}],tmp_path,lambda **k:None)
    audio,sr=sf.read(tmp_path/'output.wav')
    assert result['duration']==pytest.approx(.35)
    assert audio[:2400].mean()==pytest.approx(.1,abs=.001)
    assert abs(audio[2400:6000]).max()==0
    assert audio[6000:].mean()==pytest.approx(.2,abs=.001)

def test_cancel_stops_following_turn(tmp_path):
    pytest.importorskip('soundfile');np=pytest.importorskip('numpy')
    calls=[]
    class Engine:
        def run(self,*args):calls.append(1)
    def stop(**kwargs):raise RuntimeError('job_cancelled')
    with pytest.raises(RuntimeError):render(Engine(),[{'voice':'one'}],tmp_path,stop)
    assert not calls

def test_per_turn_controls_precedence_and_reset():
    spec={'voice':'one','speed_override':1.1,'text':'Intro [voice=one|speed=1.5|volume=0.4] Fast [voice=two|volume=0] Silent [voice=one] Reset'}
    turns=plan(spec,VOICES,settings)
    assert [t['speed'] for t in turns]==[1.1,1.5,1.1,1.1]
    assert [t['dialogue_volume'] for t in turns]==[1,.4,0,1]
    assert turns[1]['speed_override']==1.5
    assert [t['text'] for t in turns]==['Intro','Fast','Silent','Reset']
    inherited=plan({'voice':'one','text':'[voice=two|volume=0.8] Test'},VOICES,settings)
    assert inherited[0]['speed']==.9

@pytest.mark.parametrize('option',['speed=0.69','speed=1.51','speed=nan','volume=inf','volume=-1','volume=2.1','speed=fast','other=1','speed=1|speed=1.2','volume'])
def test_invalid_controls_rejected_before_generation(option):
    with pytest.raises(ValueError,match='dialogue_settings_invalid'):
        plan({'voice':'one','text':f'[voice=one|{option}] Test'},VOICES,settings)

def test_gain_applied_once_and_silence_keeps_duration(tmp_path):
    sf=pytest.importorskip('soundfile');np=pytest.importorskip('numpy')
    seen=[]
    class Engine:
        def run(self,spec,folder,progress):
            seen.append(spec['speed'])
            sf.write(folder/'output.wav',np.full(round(2400/spec['speed']),.4,dtype=np.float32),24000)
    turns=plan({'voice':'one','text':'[voice=one|speed=1.5|volume=0.5] A [voice=two|speed=1|volume=0] B'},VOICES,settings)
    render(Engine(),turns,tmp_path,lambda **k:None)
    audio,sr=sf.read(tmp_path/'output.wav')
    assert seen==[1.5,1]
    assert len(audio)==1600+3600+2400
    assert audio[:1600].mean()==pytest.approx(.2,abs=.001)
    assert abs(audio[1600:]).max()==0
