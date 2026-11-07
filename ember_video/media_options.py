"""Shared, bounded media recipes; platform presets are framing recommendations."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

PRESETS={
    'youtube':(16,9), 'youtube_shorts':(9,16), 'tiktok':(9,16),
    'instagram_reels':(9,16), 'instagram_feed':(4,5),
    'instagram_square':(1,1), 'facebook_video':(16,9), 'facebook_story':(9,16),
}
Preset=Literal['custom','youtube','youtube_shorts','tiktok','instagram_reels','instagram_feed','instagram_square','facebook_video','facebook_story']
Style=Literal['classic','karaoke','pop','fade','outline','minimal','bounce','shake']
Font=Literal['sans','serif','mono','impact']
Weight=Literal['regular','bold']

def caption_ranges(words,mode):
    if mode=='none':return []
    groups=[]
    for index,word in enumerate(words):
        if mode=='word' or not groups or index-groups[-1][0]>=7 or word['start']-words[index-1]['end']>.45 or words[index-1]['text'].endswith(('.', '?','!','…')):
            groups.append([index,index])
        else:groups[-1][1]=index
    return groups

class CaptionOverride(BaseModel):
    model_config=ConfigDict(extra='forbid')
    style: Style|None=None
    color: str|None=Field(default=None,pattern=r'^#[0-9a-fA-F]{6}$')
    font_size: int|None=Field(default=None,ge=20,le=150)
    font: Font|None=None
    weight: Weight|None=None
    stroke_width: int|None=Field(default=None,ge=0,le=16)
    stroke_color: str|None=Field(default=None,pattern=r'^#[0-9a-fA-F]{6}$')

class SoundCue(BaseModel):
    model_config=ConfigDict(extra='forbid')
    sound_id:str=Field(min_length=1,max_length=180,pattern=r'^[a-zA-Z0-9_-]+$')
    phrase:str=Field(default='',max_length=300)
    occurrence:int=Field(default=1,ge=1,le=1000)
    word_index:int|None=Field(default=None,ge=0,le=100000)
    offset:float=Field(default=0,ge=-10,le=10,allow_inf_nan=False)
    gain:float=Field(default=.3,ge=0,le=2,allow_inf_nan=False)
    duration:float=Field(default=3,gt=0,le=120,allow_inf_nan=False)
    loop:bool=False

class MusicSegment(BaseModel):
    model_config=ConfigDict(extra='forbid')
    music_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    start:float=Field(ge=0,allow_inf_nan=False)
    end:float=Field(gt=0,allow_inf_nan=False)
    source_start:float=Field(default=0,ge=0,le=1800,allow_inf_nan=False)
    gain:float=Field(default=.2,ge=0,le=1,allow_inf_nan=False)
    fade:float=Field(default=.3,ge=0,le=15,allow_inf_nan=False)
    loop:bool=True
    @model_validator(mode='after')
    def ordered(self):
        if self.end<=self.start:
            from .config import t
            raise ValueError(t('invalid'))
        return self

class OutputSettings(BaseModel):
    music_segments:list[MusicSegment]=Field(default_factory=list,max_length=100)
    sound_effects:list[SoundCue]=Field(default_factory=list,max_length=64)
    model_config=ConfigDict(extra='forbid')
    subtitles: Literal['word','phrase','none']='phrase'
    position: Literal['bottom','middle','top']='bottom'
    font_size: int=Field(default=42,ge=20,le=150)
    margin: int=Field(default=50,ge=12,le=300)
    orientation: Literal['landscape','portrait','square']='landscape'
    preset: Preset='custom'
    resolution: Literal[720,1080,2160]=720
    caption_style: Style='classic'
    caption_color: str=Field(default='#FFFFFF',pattern=r'^#[0-9a-fA-F]{6}$')
    highlight_color: str=Field(default='#FFD54F',pattern=r'^#[0-9a-fA-F]{6}$')
    caption_font: Font='sans'
    caption_weight: Weight='regular'
    caption_stroke_width: int|None=Field(default=None,ge=0,le=16)
    caption_stroke_color: str=Field(default='#000000',pattern=r'^#[0-9a-fA-F]{6}$')
    music_id: str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
    music_gain: float=Field(default=.2,ge=0,le=1,allow_inf_nan=False)
    narration_gain: float=Field(default=1,ge=0,le=2,allow_inf_nan=False)
    music_loop: bool=True
    music_offset: float=Field(default=0,ge=0,le=1800,allow_inf_nan=False)
    music_fade: float=Field(default=1.5,ge=0,le=15,allow_inf_nan=False)
    ducking: float=Field(default=.65,ge=0,le=1,allow_inf_nan=False)

def dimensions(options):
    ratio=PRESETS.get(options.get('preset'),{'landscape':(16,9),'portrait':(9,16),'square':(1,1)}[options.get('orientation','landscape')])
    short=options.get('resolution',720)
    scale=short/min(ratio)
    return tuple(round(v*scale/2)*2 for v in ratio)

def formats():
    return [dict(id=k,label_key='ui.local_voice.format_'+k,aspect=f'{v[0]}:{v[1]}',image_size=list(dimensions(dict(preset=k,resolution=1080))),resolutions=[720,1080,2160]) for k,v in PRESETS.items()]
