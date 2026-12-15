import io
import numpy as np
import pytest
from PIL import Image,ImageDraw
from pydantic import ValidationError
from ember_video import media,projects
from ember_video.animation import Layer,draw_layers
from ember_video.image_layers import cutout,Cutout,review

def add(image):
    data=io.BytesIO();image.save(data,format='PNG');return media.asset(data.getvalue(),'fixture')['id']

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(media,'STORE',tmp_path/'media');monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    return tmp_path

def test_alpha_order_time_and_original_retention(isolated):
    image=Image.new('RGBA',(100,100));ImageDraw.Draw(image).rectangle((25,25,75,75),fill='red')
    ident=add(image);assert Image.open(media.item('assets',ident)/'image.png').getpixel((0,0))[3]==0
    base=Image.new('RGB',(100,100),'blue')
    layer=Layer(kind='image',image_id=ident,width=1,x=.5,y=.5,motion='none',start=1,end=2).model_dump()
    assert draw_layers(base,[layer],0).getpixel((50,50))==(0,0,255)
    result=draw_layers(base,[layer],1.5)
    assert result.getpixel((50,50))==(255,0,0) and result.getpixel((0,0))==(0,0,255)
    assert draw_layers(base,[layer],2).getpixel((50,50))==(0,0,255)
    green=add(Image.new('RGBA',(100,100),'green'));front=dict(layer,image_id=green)
    assert draw_layers(base,[layer,front],1.5).getpixel((50,50))==(0,128,0)

def test_crop_is_separate_asset(isolated):
    ident=add(Image.new('RGBA',(100,80),'red'));original=(media.item('assets',ident)/'image.png').read_bytes()
    result=cutout(Cutout(image_id=ident,name='crop',remove_background=False,left=.25,right=.75))
    assert result['width']==50 and result['height']==80 and result['id']!=ident
    assert (media.item('assets',ident)/'image.png').read_bytes()==original

def test_word_stack_follows_aligned_words():
    layer=Layer(text='ONE TWO',motion='word_stack',end=4).model_dump();base=Image.new('RGB',(360,640))
    words=[dict(text='ONE',start=1,end=1.4),dict(text='TWO',start=3,end=3.5)]
    a=np.asarray(draw_layers(base,[layer],.5,words=words));b=np.asarray(draw_layers(base,[layer],1.5,words=words));c=np.asarray(draw_layers(base,[layer],3.2,words=words))
    assert not a.any() and b.any() and not np.array_equal(b,c)

def test_layer_limits():
    for data in [dict(kind='image'),dict(text='x',end=0),dict(text='x',x=float('nan')),dict(text='x',color='red')]:
        with pytest.raises(ValidationError):Layer(**data)

@pytest.mark.parametrize('font',['sans','impact','serif','mono'])
def test_multiline_fractional_bounds(font):
    base=Image.new('RGB',(1080,1920))
    for text in ['СОВЕТСКИЕ\nСУПЕРГЕРОИ','ONE\nTWO\nTHREE','שלום\nעולם']:
        result=draw_layers(base,[Layer(text=text,font=font,motion='none').model_dump()],1)
        assert np.asarray(result).any()

def test_media_write_retries_temporary_windows_lock(tmp_path,monkeypatch):
    from pathlib import Path
    original=Path.replace;attempts=[]
    def replace(path,target):
        attempts.append(1)
        if len(attempts)<3:raise PermissionError('sharing violation')
        return original(path,target)
    monkeypatch.setattr(Path,'replace',replace)
    media.write(tmp_path/'status.json',{'status':'running'})
    assert len(attempts)==3

def test_saved_scene_review_and_mp4(isolated,monkeypatch):
    from ember_video import media_worker
    from ember_video.media_options import OutputSettings
    ident=add(Image.new('RGBA',(240,426),'navy'));sid='a'*32
    layer=Layer(text='TEST',motion='slide_up',end=1).model_dump()
    project=projects.create(projects.Project(title='Fixture',scenes=[projects.Scene(id=sid,title='Scene',image_id=ident,duration=1,layers=[layer])]))
    assert review(project['id'],sid).media_type=='image/jpeg'
    scenes,audio=media_worker.timeline(project);folder=isolated/'export';folder.mkdir()
    monkeypatch.setattr(__import__('ember_video.media_options',fromlist=['dimensions']),'dimensions',lambda _: (240,426))
    media_worker.encode(folder,scenes,audio,{'words':[]},OutputSettings(subtitles='none').model_dump(),lambda **_:None)
    import av
    with av.open(str(folder/'output.mp4')) as video:
        frames=list(video.decode(video=0))
    assert len(frames)==24 and not np.array_equal(frames[0].to_ndarray(),frames[12].to_ndarray())

def test_subtitle_windows_and_layers():
    from ember_video.animation import SubtitleWindow,subtitles_hidden
    with pytest.raises(ValidationError): SubtitleWindow(start=2,end=1)
    with pytest.raises(ValidationError): SubtitleWindow(start=float('nan'),end=2)
    scene={'subtitle_hidden_ranges':[{'start':1,'end':2}], 'layers':[Layer(text='TEST',start=3,end=4,hide_subtitles=True).model_dump()]}
    assert [subtitles_hidden(scene,t) for t in [0,1,1.99,2,3,3.99,4]]==[False,True,True,False,True,True,False]
    scene['layers'][0]['opacity']=0
    assert not subtitles_hidden(scene,3.5)
    assert not subtitles_hidden({},0)


def test_hidden_captions_export_keeps_speech_and_srt(isolated,monkeypatch):
    from ember_video import media_worker,media_captions
    from ember_video.media_options import OutputSettings
    ident=add(Image.new('RGBA',(240,426),'navy'))
    project=projects.create(projects.Project(title='Fixture',scenes=[projects.Scene(id='b'*32,title='Scene',image_id=ident,duration=1,subtitle_hidden_ranges=[{'start':.25,'end':.5}],layers=[Layer(text='TEST',start=.5,end=.75,hide_subtitles=True)])]))
    assert projects.read(project['id'])['scenes'][0]['subtitle_hidden_ranges']==[{'start':.25,'end':.5}]
    scenes,audio=media_worker.timeline(project);folder=isolated/'hidden-export';folder.mkdir()
    monkeypatch.setattr(__import__('ember_video.media_options',fromlist=['dimensions']),'dimensions',lambda _: (240,426))
    calls=[]
    original=media_captions.draw_caption
    def traced(frame,entry,options,sec):
        calls.append(sec);return original(frame,entry,options,sec)
    monkeypatch.setattr(media_captions,'draw_caption',traced)
    media_worker.encode(folder,scenes,audio,{'words':[{'text':'TEST','start':0,'end':1}]},OutputSettings(subtitles='word').model_dump(),lambda **_:None)
    assert calls and any(t<.25 for t in calls) and any(t>=.75 for t in calls)
    assert not any(.25<=t<.75 for t in calls)
    assert 'TEST' in (folder/'subtitles.srt').read_text()
    import av
    with av.open(str(folder/'output.mp4')) as video:
        assert len(list(video.decode(video=0)))==24
    with av.open(str(folder/'output.mp4')) as video:
        assert len(list(video.decode(audio=0)))>0


def test_smart_caption_roles_and_overrides():
    from ember_video.animation import subtitles_hidden
    layer=Layer(text='TITLE',start=1,end=2).model_dump()
    scene={'layers':[layer]}
    assert subtitles_hidden(scene,1.5)
    assert not subtitles_hidden(scene,2)
    scene['subtitle_mode']='manual'
    assert not subtitles_hidden(scene,1.5)
    scene['subtitle_mode']='smart';layer['text_role']='decorative'
    assert not subtitles_hidden(scene,1.5)
    layer['subtitle_policy']='hide'
    assert subtitles_hidden(scene,1.5)
    layer['subtitle_policy']='show';layer['hide_subtitles']=True
    assert not subtitles_hidden(scene,1.5)
    layer.update(subtitle_policy='auto',hide_subtitles=False,text_role='auto',font_size=20)
    assert not subtitles_hidden(scene,1.5)
    layer['text_role']='main'
    assert subtitles_hidden(scene,1.5)


def test_entry_sound_timing_spacing_and_mix(isolated,monkeypatch):
    import soundfile as sf
    from ember_video import sounds
    from ember_video.animation import layer_sounds
    path=isolated/'tone.wav';sf.write(path,np.ones(2400,dtype=np.float32)*.2,24000)
    monkeypatch.setattr(sounds,'source',lambda ident:path)
    layer=Layer(text='TITLE',start=.5,end=2,sound_mode='auto').model_dump()
    scene={'start':1,'duration':3,'layers':[layer,dict(layer,start=.7),dict(layer,start=2,text_role='decorative')]}
    cues=layer_sounds([scene]);assert len(cues)==1 and cues[0]['start']==1.5
    assert not layer_sounds([scene],[{'start':1.4}])
    audio=sounds.overlay(np.zeros((96000,2),dtype=np.float32),cues)
    assert not np.any(audio[:36000]) and np.any(audio[36000:39000]) and not np.any(audio[40000:])
    layer.update(sound_mode='custom',sound_id='fixture',sound_gain=.4)
    assert layer_sounds([dict(scene,layers=[layer])])[0]['gain']==.4
