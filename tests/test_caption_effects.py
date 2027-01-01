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

def timed(text,times):return [dict(text=t,start=a,end=b,probability=1) for t,(a,b) in zip(text.split(),times)]
SONG=timed('A little boat, sets out while waves sing.',[(4.46,5),(5,5.34),(5.34,5.72),(5.72,6.24),(6.24,6.82),(6.82,7.24),(7.24,7.39),(7.39,7.66)])
SCENES=[dict(start=0,duration=4.6),dict(start=4.6,duration=3.4,transition_in=.5),dict(start=8.0,duration=7,transition_in=.5)]

def test_last_word_is_never_left_alone():
    assert caption_ranges(SONG,'phrase')==[[0,2],[3,7]]  # Divided at the comma.
    for count in range(2,60):
        words=[dict(text='w',start=i*.3,end=i*.3+.3) for i in range(count)]
        ranges=caption_ranges(words,'phrase')
        assert [i for a,b in ranges for i in range(a,b+1)]==list(range(count))
        assert all(2<=b-a+1<=7 for a,b in ranges)
    breath=timed('They sing. Hello my dear friend.',[(0,.4),(.4,.8),(.9,1.2),(1.2,1.5),(1.5,1.9),(2.5,2.9)])
    assert caption_ranges(breath,'phrase')==[[0,1],[2,5]]
    assert caption_ranges(timed('Good night. Goodbye.',[(0,.4),(.4,.8),(1,1.5)]),'phrase')==[[0,1],[2,2]]

def test_caption_waits_for_its_scene():
    from ember_video.media_worker import cues
    words=SONG+timed('Later, she returns.',[(7.72,8.54),(8.64,9.2),(9.2,9.8)])
    found=cues(words,'phrase',SCENES)
    assert [c['text'] for c in found]==['A little boat,','sets out while waves sing.','Later, she returns.']
    assert found[0]['start']==4.6 and found[1]['end']==7.66 and found[2]['start']==8
    late=cues(timed('It ends here. Next one.',[(6,6.5),(6.5,7),(7,8.3),(8.3,8.8),(8.8,9.2)]),'phrase',SCENES)
    assert 7.9<late[0]['end']<8-1/24 and late[1]['start']==8.3  # The blended frame has no caption.
    middle=cues(timed('one two three four five six',[(6.5+i*.5,7+i*.5) for i in range(6)]),'phrase',SCENES)
    assert [c['text'] for c in middle]==['one two three','four five six']
    assert [c['text'] for c in cues(words,'word',SCENES)]==[w['text'] for w in words]

def test_rendered_scene_shows_only_its_own_caption(tmp_path,monkeypatch):
    pytest.importorskip('bidi')
    import numpy as np
    from ember_video import scene_render_cache,media_worker
    monkeypatch.setattr(scene_render_cache,'STORE',tmp_path)
    drawn=[]
    def draw(folder,scenes,audio,alignment,options,progress,music=None):
        drawn.append([(c['text'],round(c['start'],2)) for c in alignment['cues']]);(folder/'output.mp4').write_bytes(b'')
        if len(drawn)==3:raise InterruptedError
    monkeypatch.setattr(media_worker,'encode_full',draw)
    words=SONG+timed('Later, she returns.',[(7.72,8.54),(8.64,9.2),(9.2,9.8)])
    scenes=[dict(start=s['start'],duration=s['duration'],id=str(i)) for i,s in enumerate(SCENES)]
    with pytest.raises(InterruptedError):scene_render_cache.encode(tmp_path,scenes,np.zeros(24000*15),dict(words=words),dict(subtitles='phrase',narration_gain=1),lambda **k:None)
    assert drawn==[[],[('A little boat,',0),('sets out while waves sing.',1.12)],[('Later, she returns.',0)]]
