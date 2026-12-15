import pytest
from fastapi import HTTPException
from ember_video import media
from ember_video.media_options import caption_ranges

@pytest.fixture
def aligned(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path)
    ident='a'*32
    words=[dict(text=text,start=i*.5,end=i*.5+.4,probability=1) for i,text in enumerate(['One','two.','Three','four'])]
    media.write(media.item('jobs',ident)/'spec.json',dict(kind='align'))
    media.write(media.item('jobs',ident)/'status.json',dict(status='ready',kind='align'))
    media.write(media.item('jobs',ident)/'alignment.json',dict(revision=1,words=words,duration=2))
    return ident,words

@pytest.mark.parametrize('scope,index,end,selected',[('all',0,None,[0,1,2,3]),('caption',1,None,[2,3]),('word',1,None,[1]),('range',1,2,[1,2])])
def test_scope_preserves_words_and_timing(aligned,scope,index,end,selected):
    ident,original=aligned
    result=media.caption_effect(ident,media.CaptionEffect(revision=1,scope=scope,index=index,end_index=end,caption={'style':'bounce','color':'#FF0000'}))
    assert result['revision']==2
    for i,word in enumerate(result['words']):
        assert {key:word[key] for key in original[i]}==original[i]
        assert (word.get('caption',{}).get('style')=='bounce')==(i in selected)
    with pytest.raises(HTTPException):media.caption_effect(ident,media.CaptionEffect(revision=1,scope='all'))

def test_grouping_matches_export_and_invalid_selection_is_atomic(aligned):
    ident,words=aligned
    from ember_video.media_worker import cues
    assert caption_ranges(words,'phrase')==[[0,1],[2,3]]
    groups=media.caption_groups(ident)['groups']
    assert [g['text'] for g in groups]==[c['text'] for c in cues(words,'phrase')]
    with pytest.raises(HTTPException):media.caption_effect(ident,media.CaptionEffect(revision=1,scope='range',index=3,end_index=9))
    assert media.words(ident)['revision']==1

@pytest.mark.parametrize('style',['bounce','shake'])
def test_animation_changes_active_frame_only(style):
    pytest.importorskip('bidi')
    from PIL import Image,ImageChops
    from ember_video.media_captions import draw_caption
    cue=dict(text='Test',start=0,end=1,words=[dict(text='Test',start=.2,end=.6)])
    frame=Image.new('RGB',(320,180))
    options=dict(font_size=32,margin=20,position='bottom',caption_style=style)
    before=draw_caption(frame,cue,options,.1)
    during=draw_caption(frame,cue,options,.3)
    after=draw_caption(frame,cue,options,.8)
    assert ImageChops.difference(before,during).getbbox()
    assert not ImageChops.difference(before,after).getbbox()
