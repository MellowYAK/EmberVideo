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

CAPTION_WORDS=7

def ends_sentence(text):return text.endswith(('.','?','!','…'))

def scene_cuts(scenes):return [scene['start'] for scene in scenes or [] if scene.get('start',0)>0]

def cut_between(previous,word,cuts):
    """A scene change between two words, judged by where most of each word is heard."""
    before=(previous['start']+previous['end'])/2;after=(word['start']+word['end'])/2
    return any(before<cut<=after for cut in cuts)

def balanced(words,first,last):
    """Divide one long run evenly, at a comma when one is near, and never leave one word alone."""
    count=last-first+1;parts=-(-count//CAPTION_WORDS)
    if parts<2:return [[first,last]]
    ideal=count/parts;best={(0,0):(0,[])}
    for part in range(1,parts+1):
        for stop in range(1,count+1):
            options=[]
            for size in range(2,CAPTION_WORDS+1):
                known=best.get((part-1,stop-size))
                if known is None:continue
                comma=stop<count and words[first+stop-1]['text'].endswith((',',';',':'))
                options.append((known[0]+(size-ideal)**2-(3 if comma else 0),known[1]+[[first+stop-size,first+stop-1]]))
            if options:best[part,stop]=min(options)
    return best[parts,count][1]

def caption_ranges(words,mode,cuts=()):
    """First and last word of every caption. `cuts` are the times where the picture changes scene."""
    if mode=='none':return []
    if mode=='word':return [[i,i] for i in range(len(words))]
    runs=[]
    for index,word in enumerate(words):
        previous=words[index-1] if index else None
        cut=bool(index) and cut_between(previous,word,cuts)
        if not index or ends_sentence(previous['text']) or word['start']-previous['end']>.45 or cut:runs.append([index,index,cut])
        else:runs[-1][1]=index
    joined=[]
    for first,last,cut in runs:
        # One word split off by a short breath or a scene change stays with its own sentence.
        if joined and not ends_sentence(words[first-1]['text']) and words[first]['start']-words[first-1]['end']<=1 and (first==last or cut and joined[-1][0]==joined[-1][1]):joined[-1][1]=last
        else:joined.append([first,last])
    return [part for first,last in joined for part in balanced(words,first,last)]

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
