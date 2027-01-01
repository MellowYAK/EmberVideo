"""Persistent studio defaults shared by panel jobs and game speech."""
import json,re
from pathlib import Path
from typing import Literal
from pydantic import BaseModel,Field,ConfigDict,field_validator

class Processing(BaseModel):
    model_config=ConfigDict(extra='forbid')
    cleanup: Literal['off','resemble']='off'
    model: Literal['chatterbox','qwen3_1_7b','espeech_ru','cosyvoice3']='chatterbox'
    instructions: str=Field(default='',max_length=8000)
    voice_script: str=Field(default='',max_length=16000)

    @field_validator('voice_script')
    @classmethod
    def valid_script(cls,value):
        from ember_video.voice_script import parse
        parse(value)
        return value
    pronunciations: dict[str,str]=Field(default_factory=dict,max_length=32)
    letter_rules: dict[str,str]=Field(default_factory=dict,max_length=32)

    @field_validator('pronunciations','letter_rules')
    @classmethod
    def valid_rules(cls,value):
        from ember_video.voice_pronunciation import validate
        return validate(value)
    quality: Literal['fast','quality','super_fast','ultra_fast']='fast'
    hebrew_frontend: Literal['dicta','phonikud']='dicta'
    phrasing: Literal['legacy','narrative']='legacy'
    speed: float=Field(default=1,ge=.7,le=1.5)
    pitch: float=Field(default=0,ge=-6,le=6)
    expression: float=Field(default=.5,ge=0,le=1)
    gain: float=Field(default=1,ge=0,le=2)
    echo: float=Field(default=0,ge=0,le=.5)
    sentence_pause: float=Field(default=.16,ge=0,le=2)
    comma_pause: float=Field(default=0,ge=0,le=1)
    auto_pause_scale: float=Field(default=1,ge=0,le=2)
    paragraph_pause: float=Field(default=.8,ge=0,le=2)
    question_pause: float=Field(default=.6,ge=0,le=2)
    # 0: every recording is a new take. Any other number repeats the same take for the same text.
    seed: int=Field(default=0,ge=0,le=999999)

def seed_take(spec,index=0):
    """Fix the random choices of one speech part when the voice has a take number."""
    import torch
    if spec.get('seed'):torch.manual_seed(int(spec['seed'])*1000+index)
    elif index==0:torch.seed()  # A warm engine must not continue the previous fixed take.

def read(home):
    path=home/'processing.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'global':{},'voices':{}}

# Read connected sentences together. Separate short sentences restart the melody each time.
HEBREW_READING={'hebrew_frontend':'phonikud','phrasing':'narrative','quality':'quality'}
# A: every sentence is generated alone. B: the natural default.
HEBREW_PROFILES={'A':{'hebrew_frontend':'dicta','phrasing':'legacy','quality':'fast'},'B':HEBREW_READING}

def hebrew_profile(home,name):
    from ember_video.voice_hebrew import available
    values=dict(HEBREW_PROFILES[name])
    if values['hebrew_frontend']=='phonikud' and not available('phonikud',home):values['hebrew_frontend']='dicta'
    return values

def hebrew_reading(home,common):
    """Natural Hebrew values, except for those changed in the general settings."""
    factory=Processing().model_dump()
    return {k:v for k,v in hebrew_profile(home,'B').items() if common.get(k,factory[k])==factory[k]}

def hebrew_voices(home):
    """The base voice, the supplied Hebrew voices and the user's own Hebrew voices."""
    from ember_video.library_paths import voices_dir
    found=['general']
    try:entries=json.loads((Path(__file__).resolve().parents[1]/'assets/local_voices/manifest.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):entries=[]
    found+=[v['id'] for v in entries if v.get('language')=='he']
    for path in voices_dir(home).glob('voice_*.json'):
        try:
            if json.loads(path.read_text(encoding='utf-8')).get('language')=='he':found.append(path.stem)
        except (OSError,ValueError,AttributeError):continue
    return found

def with_training_models(home,saved):
    """A trained voice speaks only through its own engine. Use it when nothing was saved."""
    from ember_video.library_paths import voices_dir
    known=set(Processing.model_fields['model'].annotation.__args__);rows=dict(saved.get('voices',{}))
    for path in voices_dir(home).glob('voice_*.json'):
        if path.stem in rows:continue
        try:engine=json.loads(path.read_text(encoding='utf-8')).get('training_engine')
        except (OSError,ValueError,AttributeError):continue
        if engine in known:rows[path.stem]=Processing(**{**saved.get('global',{}),'model':engine,'quality':'quality'}).model_dump()
    natural=None
    for ident in hebrew_voices(home):
        if ident in saved.get('voices',{}):continue
        row=rows.get(ident,saved.get('global',{}))
        if row.get('model','chatterbox')!='chatterbox':continue
        if natural is None:natural=hebrew_reading(home,saved.get('global',{}))
        rows[ident]=Processing(**{**row,**natural}).model_dump()
    return {**saved,'voices':rows}

def effective(home,voice,language=None):
    own=read(home);saved=with_training_models(home,own)
    values=Processing(**{**saved.get('global',{}),**saved.get('voices',{}).get(voice,{})}).model_dump()
    # A voice of another language gets the same natural default when it speaks Hebrew.
    if language=='he' and voice not in own.get('voices',{}) and values['model']=='chatterbox':
        values.update(hebrew_reading(home,own.get('global',{})))
    return values

def save(home,scope,values):
    saved=read(home)
    if scope=='global':saved['global']=Processing(**values).model_dump()
    elif values is None:saved.setdefault('voices',{}).pop(scope,None)
    else:saved.setdefault('voices',{})[scope]=Processing(**values).model_dump()
    path=home/'processing.json';tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(saved,ensure_ascii=False),encoding='utf-8');tmp.replace(path)
    return saved

def phrases(text,sentence_pause,comma_pause,chunker):
    # Keep punctuation in the model input; apply pauses at bounded phrase boundaries.
    pieces=re.split(r'(?<=[.!?。！？])\s+|(?<=[,;:，；：])\s+' if comma_pause else r'(?<=[.!?。！？])\s+',text.strip())
    for piece in pieces:
        parts=chunker(piece)
        for index,part in enumerate(parts):
            pause=(comma_pause if re.search(r'[,;:，；：]$',part) else sentence_pause) if index==len(parts)-1 else .16
            yield part,pause

def change_tempo(wav,sr,rate):
    """Pitch-preserving WSOLA tempo; avoid phase-vocoder speech smearing."""
    import av,numpy as np
    if rate==1 or len(wav)==0:return wav
    frame=av.AudioFrame.from_ndarray(np.asarray(wav,dtype=np.float32).reshape(1,-1),format='flt',layout='mono')
    frame.sample_rate=sr
    graph=av.filter.Graph()
    source=graph.add_abuffer(sample_rate=sr,format='flt',layout='mono',channels=1,time_base=f'1/{sr}')
    tempo=graph.add('atempo',str(float(rate)))
    sink=graph.add('abuffersink')
    source.link_to(tempo);tempo.link_to(sink);graph.configure()
    graph.push(frame);graph.push(None)
    parts=[]
    while True:
        try:parts.append(graph.pull().to_ndarray().reshape(-1))
        except (av.error.EOFError,av.error.BlockingIOError):break
    return np.concatenate(parts) if parts else np.empty(0,dtype=np.float32)


def process_audio(wav,sr,spec):
    import numpy as np,librosa
    if spec.get('pitch',0):wav=librosa.effects.pitch_shift(wav,sr=sr,n_steps=spec['pitch'])
    if spec.get('speed',1)!=1:wav=change_tempo(wav,sr,spec['speed'])
    strength=spec.get('echo',0)
    if strength:
        delay=int(sr*.16);out=np.zeros(len(wav)+delay,dtype=np.float32);out[:len(wav)]+=wav;out[delay:]+=wav*strength;wav=out
    wav=wav*spec.get('gain',1)
    return np.clip(wav,-1,1)


def narrative_phrases(text,sentence_pause,comma_pause,chunker,paragraph_pause=.8,question_pause=.6):
    """Group connected sentences; leave space after questions and paragraphs.

    Timing is deterministic, not an emotion classifier. Input punctuation and
    words are preserved; bounded chunks still protect the acoustic model.
    """
    for paragraph in re.split(r'\n\s*\n',text.strip()):
        units=re.split(r'(?<=[?!…])\s+|(?<=\.\.\.)\s+',paragraph.strip())
        for index,unit in enumerate(units):
            if not unit:continue
            parts=chunker(unit)
            for part_index,part in enumerate(parts):
                pause=sentence_pause
                if part_index==len(parts)-1:
                    if re.search(r'[?!…]$|\.\.\.$',part):pause=question_pause
                    if index==len(units)-1:pause=paragraph_pause
                yield part,pause
