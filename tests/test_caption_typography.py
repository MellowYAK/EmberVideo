import numpy as np
import pytest
from PIL import Image
from pydantic import ValidationError
from ember_video.media_options import OutputSettings, CaptionOverride
from ember_video.media_captions import draw_caption, font_for
from ember_video.voice_dialogue import plan


def test_real_bold_and_outline_pixels():
    cue=dict(text='дарить',start=0,end=1)
    base=OutputSettings(caption_style='outline',caption_stroke_width=0,font_size=60).model_dump()
    frame=Image.new('RGB',(480,240),'#557799')
    regular=np.asarray(draw_caption(frame,cue,base,.5))
    bold=np.asarray(draw_caption(frame,cue,{**base,'caption_weight':'bold'},.5))
    outlined=np.asarray(draw_caption(frame,cue,{**base,'caption_weight':'bold','caption_stroke_width':6},.5))
    assert not np.array_equal(regular,bold)
    assert ((outlined==0).all(axis=2)).sum()>((bold==0).all(axis=2)).sum()+100
    assert font_for('дарить','impact',60).getname()!=font_for('дарить','sans',60).getname()


def test_word_typography_overrides_global_without_changing_timing():
    options=OutputSettings(caption_style='outline',caption_weight='bold',caption_stroke_width=6).model_dump()
    frame=Image.new('RGB',(480,240),'#557799')
    cue=dict(text='тест',start=0,end=1,words=[dict(text='тест',start=0,end=1,caption=dict(weight='regular',stroke_width=0))])
    actual=draw_caption(frame,cue,options,.5)
    expected=draw_caption(frame,dict(text='тест',start=0,end=1),{**options,'caption_weight':'regular','caption_stroke_width':0},.5)
    assert np.array_equal(actual,expected)
    assert cue['words'][0]['end']==1
    with pytest.raises(ValidationError): CaptionOverride(stroke_width=17)


def test_same_voice_three_speeds():
    text='[voice=story|speed=1.1] Начало. [voice=story|speed=1.2] Продолжение. [voice=story|speed=1] Конец.'
    result=plan(dict(voice='story',text=text),[dict(id='story')],lambda _:dict(speed=.9))
    assert [x['speed_override'] for x in result]==[1.1,1.2,1]
    assert [x['voice'] for x in result]==['story']*3
    assert all('[voice' not in x['text'] for x in result)


def test_preview_endpoint_uses_bounded_real_typography():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from ember_video.media_previews import router
    app=FastAPI();app.include_router(router)
    client=TestClient(app)
    a=client.get('/media/previews/caption/outline?font=impact&weight=bold&stroke_width=5&font_size=42')
    b=client.get('/media/previews/caption/outline?font=sans&weight=regular&stroke_width=0&font_size=42')
    assert a.status_code==200 and a.headers['content-type']=='image/gif'
    assert a.content!=b.content
    assert client.get('/media/previews/caption/outline?stroke_width=99').status_code==422
