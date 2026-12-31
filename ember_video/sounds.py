"""Independent sound-effects catalog backed by the game's licensed asset manifest."""
import json,re
from pathlib import Path
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field,ConfigDict
from .config import ROOT,HOME,t
from .media import write,lock
from .i18n import CATALOGS, language
from typing import Literal

SoundLanguage = Literal["he", "en", "ru"]
LABELS = json.loads(Path(__file__).with_name("sound_labels.json").read_text(encoding="utf-8"))
SOUND_CATALOGS = {**CATALOGS, "en": json.loads((ROOT/"app/locales/en.json").read_text(encoding="utf-8"))}
router=APIRouter(prefix='/sounds')
OVERRIDES=HOME/'sound-library.json'

class SoundText(BaseModel):
    name:str=Field(min_length=1,max_length=200)
    description:str=Field(default="",max_length=2000)

class Metadata(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=200)
    folder:str=Field(min_length=1,max_length=150)
    tags:list[str]=Field(default_factory=list,max_length=40)
    description:str=Field(default='',max_length=2000)
    revision:int=Field(default=0,ge=0)
    favorite:bool|None=None
    translations:dict[SoundLanguage,SoundText]|None=None

def rows():
    manifest=json.loads((ROOT/'assets/assets_manifest.json').read_text(encoding='utf-8'))['assets']
    saved=json.loads(OVERRIDES.read_text(encoding='utf-8')) if OVERRIDES.exists() else {}
    result=[]
    for asset in manifest:
        if not asset['path'].startswith('audio/') or not (ROOT/'assets'/asset['path']).is_file():continue
        ident=asset['asset_id'];category=asset['category']
        result.append({**asset,'id':ident,'name':Path(asset['path']).stem,'folder':category,'tags':[category],'description':'','revision':0,**saved.get(ident,{})})
    from . import media
    for path in (media.STORE/'sounds').glob('*/meta.json'):
        asset=json.loads(path.read_text(encoding='utf-8'))
        result.append({**asset,**saved.get(asset['id'],{})})
    return result

def read(ident):
    row=next((r for r in rows() if r['id']==ident),None)
    if row is None:raise HTTPException(404,t('missing'))
    return row

def source(ident):
    row=read(ident)
    if row.get('library_kind')=='sound':
        from .media import item
        path=item('sounds',ident)/'audio.wav'
        if not path.is_file():raise HTTPException(404,t('missing'))
        return path
    base=(ROOT/'assets/audio').resolve();path=(ROOT/'assets'/row['path']).resolve()
    if not path.is_relative_to(base) or not path.is_file():raise HTTPException(404,t('missing'))
    return path

@router.get('')
def search(query:str='',folder:str='',tags:str='',lang:SoundLanguage|None=None,favorites:bool=False):
    result=[]
    for row in rows():
        if favorites and not row.get('favorite'):continue
        if folder and row['folder']!=folder:continue
        if not set(filter(None,tags.casefold().split(',')))<={v.casefold() for v in row['tags']}:continue
        terms=' '.join(str(row[k]) for k in ('name','folder','tags','description'))
        label=LABELS.get(row['id'])
        localized={}
        if label:
            key,variant,original,original_description=label
            seconds=round(row.get('duration_ms',0)/1000 or row.get('duration',0),2)
            for code,strings in SOUND_CATALOGS.items():
                title=strings['ui.local_voice.'+key]
                if variant>1:title+=f' ({variant})'
                description=strings['ui.local_voice.sfx_audio_description'].format(name=title,seconds=seconds)
                localized[code]=(title,description)
                terms+=' '+title+' '+description
            title,description=localized[lang or language.get()]
            row['display_name']=title if row['name']==original else row['name']
            row['display_description']=description if row.get('description','')==original_description else row['description']
        for code,fields in row.get('translations',{}).items():
            terms+=' '+fields['name']+' '+fields['description']
            if code==(lang or language.get()):
                row['display_name']=fields['name']
                row['display_description']=fields['description']
        row['display_language']=lang or language.get()
        for code in ('en','ru','he'):
            terms+=' '+CATALOGS[code].get('ui.local_voice.sfx_category_'+row['category'],'')
        if not all(q in terms.casefold() for q in query.casefold().split()):continue
        result.append(row)
    return result

@router.get('/facets')
def facets():
    data=rows()
    return dict(folders=sorted({r['folder'] for r in data}),tags=sorted({v for r in data for v in r['tags']}))

@router.get('/{ident}/audio')
def audio(ident:str):return FileResponse(source(ident))

@router.post('/{ident}/metadata')
def update(ident:str,body:Metadata):
    with lock:
        old=read(ident)
        if old['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        saved=json.loads(OVERRIDES.read_text(encoding='utf-8')) if OVERRIDES.exists() else {}
        saved[ident]={**saved.get(ident,{}),**body.model_dump(exclude_none=True),'revision':old['revision']+1}
        if body.translations is not None:
            saved[ident]['translations']={**old.get('translations',{}),**saved[ident]['translations']}
        OVERRIDES.parent.mkdir(parents=True,exist_ok=True);write(OVERRIDES,saved)
        return read(ident)

def normalize(text):return re.sub(r'[^\w]+',' ',text.casefold().replace('ё','е')).split()

def resolve(cues,alignment):
    result=[];words=alignment['words']
    for cue in cues:
        source(cue['sound_id'])
        index=cue.get('word_index')
        if index is None:
            wanted=normalize(cue['phrase']);matches=[]
            for start in range(len(words)):
                got=[]
                for word in words[start:]:
                    got+=normalize(word['text'])
                    if len(got)>=len(wanted):break
                if wanted and got==wanted:matches.append(start)
            occurrence=cue.get('occurrence',1)
            if len(matches)<occurrence:raise HTTPException(400,t('sfx_anchor_missing'))
            index=matches[occurrence-1]
        if index<0 or index>=len(words):raise HTTPException(400,t('sfx_anchor_missing'))
        start=words[index]['start']+cue.get('offset',0)
        if not 0<=start<alignment['duration']:raise HTTPException(400,t('sfx_anchor_missing'))
        result.append({**cue,'start':start,'word_index':index})
    return result

def overlay(audio,cues,rate=24000):
    import av,numpy as np
    result=audio.copy()
    for cue in cues:
        chunks=[]
        with av.open(str(source(cue['sound_id']))) as container:
            resampler=av.AudioResampler(format='fltp',layout='stereo',rate=rate)
            for frame in container.decode(audio=0):
                chunks.extend(r.to_ndarray().T for r in resampler.resample(frame))
            chunks.extend(r.to_ndarray().T for r in resampler.resample(None))
        if not chunks:continue
        track=np.concatenate(chunks);offset=round(cue['start']*rate)
        count=min(len(result)-offset,round(cue['duration']*rate))
        if count<=0:continue
        if cue.get('loop'):track=np.tile(track,(int(np.ceil(count/len(track))),1))
        track=track[:count].copy();fade=min(round(rate*.01),len(track)//2)
        if fade:track[:fade]*=np.linspace(0,1,fade)[:,None];track[-fade:]*=np.linspace(1,0,fade)[:,None]
        result[offset:offset+len(track)]+=track*cue['gain']
    peak=np.max(np.abs(result)) if len(result) else 0
    if peak>.98:result*=.98/peak
    return result


class AlignSound(BaseModel):
    audio_job_id:str=Field(pattern=r'^[a-f0-9]{24}$')
    language:str=Field(pattern=r'^(ru|he|en)$')

@router.post('/align')
def align_audio(body:AlignSound):
    from .media import audio_path,queue
    audio_path(body.audio_job_id)
    return queue(dict(kind='sound_align',**body.model_dump()))

from .media_options import SoundCue

class MixSound(BaseModel):
    alignment_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    words_revision:int=Field(ge=1)
    sound_effects:list[SoundCue]=Field(max_length=64)
    narration_gain:float=Field(default=1,ge=0,le=2,allow_inf_nan=False)

@router.post('/mix')
def mix_audio(body:MixSound):
    from .media import words,item,queue
    data=words(body.alignment_id)
    spec=json.loads((item('jobs',body.alignment_id)/'spec.json').read_text(encoding='utf-8'))
    if spec['kind']!='sound_align' or data['revision']!=body.words_revision:raise HTTPException(409,t('project_conflict'))
    cues=resolve([c.model_dump() for c in body.sound_effects],data)
    return queue(dict(kind='sound_mix',alignment_id=body.alignment_id,resolved_sounds=cues,narration_gain=body.narration_gain))
