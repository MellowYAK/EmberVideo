import pytest
from scripts.speech_director import parse,render_plan

@pytest.mark.parametrize('tag',['surprised','בהפתעה','удивлённо'])
def test_multilingual_directions_are_not_spoken(tag):
    p=parse('['+tag+'] Hello? [pause=0.8] [sad] Goodbye.')
    assert p['text']=='Hello? Goodbye.'
    assert p['spans'][0]['style']=='surprised'
    assert p['spans'][0]['pause_after']==.8
    assert p['spans'][1]['style']=='sad'

@pytest.mark.parametrize('text',['[unknown] hello','[pause=99] hello','[pause=nan] hello','[sad=x] hello','[sad]'])
def test_invalid_directives_fail(text):
    with pytest.raises(ValueError):parse(text)

def test_per_segment_render_controls_and_identity():
    plan=render_plan(dict(text='[surprised] Really? [pause=1] [sad] Yes.',speed=1),lambda x:[x])
    assert plan[0]['expression']!=plan[1]['expression']
    assert plan[0]['pause_after']==1
    assert plan[1]['speed']==1
    assert all('voice' not in p for p in plan)

def test_plain_text_and_leading_pause():
    assert parse('Hello.\nWorld.')['text']=='Hello.\nWorld.'
    assert render_plan(dict(text='[pause=1] [calm] Hello.'),lambda x:[x])[0]['pause_before']==1


def test_explicit_zero_pause_is_preserved():
    p=render_plan(dict(text='[calm] One. [pause=0] [neutral] Two.'),lambda x:[x])
    assert p[0]['pause_after']==0

@pytest.mark.parametrize('speed',[1,.9,1.1])
def test_every_delivery_style_preserves_explicit_speed(speed):
    from scripts.speech_director import STYLES
    for style in STYLES:
        plan=render_plan(dict(text='['+style+'] Hello.',speed=speed),lambda x:[x])
        assert plan[0]['speed']==speed


def test_automatic_pause_scale_and_explicit_pause():
    from scripts.speech_director import render_plan
    chunk=lambda text:[text]
    base={'text':'First? Second.','phrasing':'narrative','auto_pause_scale':0,'expression':.1,'paragraph_pause':0,'question_pause':0}
    plan=render_plan(base,chunk)
    assert all(p['pause_after']==0 and p['expression']==.1 for p in plan)
    plan=render_plan({**base,'text':'[happy] First. [pause=0.7] [neutral] Second.'},chunk)
    assert plan[0]['pause_after']==.7
    assert plan[1]['pause_after']==0


def test_narrative_custom_pause_duration():
    from scripts.speech_director import render_plan
    plan=render_plan({'text':'First? Second.\n\nThird.','phrasing':'narrative','sentence_pause':.1,'paragraph_pause':.2,'question_pause':.3,'auto_pause_scale':.5},lambda t:[t])
    assert [p['pause_after'] for p in plan]==[.15,.1,.1]
