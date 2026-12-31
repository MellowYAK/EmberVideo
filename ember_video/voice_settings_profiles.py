"""Named voice setups: every setting that shapes how one voice sounds, saved to be restored exactly.

A profile stores the complete result, including values inherited from the general
settings, and fingerprints of the voice files. Profiles stay on this computer unless
the owner marks one to travel with the voice when it is shared.
"""
import hashlib,json,re,secrets,threading,time
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from .config import t
from .library_paths import training_dir,voices_dir
from .voice_job_io import write_json
from .voice_processing import Processing,effective,save

router=APIRouter(prefix='/voice-profiles');lock=threading.RLock()

def home():
    import voice_engine
    return voice_engine.HOME

def store(base):return Path(base)/'voice-profiles.json'

def load(base):
    path=store(base)
    if not path.is_file():return []
    data=json.loads(path.read_text(encoding='utf-8'))
    return data.get('profiles',[]) if isinstance(data,dict) else []

def put(base,rows):write_json(store(base),{'schema':1,'profiles':rows})

def fingerprint(base,voice):
    """Files that decide the timbre. Empty for voices that come with the program."""
    base=Path(base);result={};path=voices_dir(base)/(voice+'.json')
    if not re.fullmatch(r'voice_[a-f0-9]{24}',voice) or not path.is_file():return result
    value=json.loads(path.read_text(encoding='utf-8'));revision=value.get('reference_revision') or voice
    files={'reference':voices_dir(base)/(str(revision)+'.wav')}
    if value.get('training_id'):files['training']=training_dir(base)/str(value['training_id'])/'adapter.pt'
    for name,file in files.items():
        if file.is_file():result[name]=hashlib.sha256(file.read_bytes()).hexdigest()
    return result

def create(base,voice,name,note='',settings=None,shared=False):
    values=Processing(**settings).model_dump() if settings is not None else effective(base,voice)
    row=dict(id='profile_'+secrets.token_hex(8),name=name,note=note,voice_id=voice,settings=values,files=fingerprint(base,voice),shared=shared,created_at=time.time())
    with lock:put(base,load(base)+[row])
    return row

def apply(base,ident):
    """Make a profile the active settings of its voice; the previous ones become a profile too."""
    with lock:
        rows=load(base);row=next((r for r in rows if r['id']==ident),None)
        if not row:raise KeyError(ident)
        current=effective(base,row['voice_id'])
        if not any(r['voice_id']==row['voice_id'] and r['settings']==current for r in rows):
            create(base,row['voice_id'],t('profile_previous')+' '+time.strftime('%Y-%m-%d %H:%M'),settings=current)
        save(base,row['voice_id'],row['settings'])
    now=fingerprint(base,row['voice_id'])
    return dict(row,active=True,files_match=not row['files'] or now==row['files'])

def adopt(base,voice,rows):
    """Add profiles that came with a downloaded or transferred voice. Existing ones stay."""
    with lock:
        saved=load(base);known={r['id'] for r in saved};added=[]
        for row in rows[:50]:
            if not isinstance(row,dict) or not re.fullmatch(r'profile_[a-f0-9]{16}',str(row.get('id'))) or row['id'] in known:continue
            values=Processing(**row['settings']).model_dump()
            files={k:v for k,v in (row.get('files') or {}).items() if k in ('reference','training') and re.fullmatch('[a-f0-9]{64}',str(v))}
            added.append(dict(id=row['id'],name=str(row.get('name',''))[:100],note=str(row.get('note',''))[:1000],voice_id=voice,settings=values,files=files,shared=bool(row.get('shared')),created_at=time.time()))
        if added:put(base,saved+added)
    return added

class Create(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    voice_id:str=Field(max_length=100)
    name:str=Field(min_length=1,max_length=100)
    note:str=Field(default='',max_length=1000)
    settings:Processing|None=None
    shared:bool=False

class Change(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    action:Literal['apply','share','keep_private','rename','delete']
    name:str=Field(default='',max_length=100)

@router.get('')
def profiles(voice_id:str=''):
    base=home();rows=[r for r in load(base) if not voice_id or r['voice_id']==voice_id];active={}
    for voice in {r['voice_id'] for r in rows}:active[voice]=effective(base,voice)
    return dict(profiles=[dict(r,active=r['settings']==active[r['voice_id']]) for r in rows])

@router.post('')
def add(body:Create):
    import voice_engine
    if body.voice_id not in {v['id'] for v in voice_engine.profiles(True)}:raise HTTPException(404,t('missing'))
    return create(home(),body.voice_id,body.name,body.note,body.settings.model_dump() if body.settings else None,body.shared)

@router.post('/{ident}')
def change(ident:str,body:Change):
    base=home()
    with lock:
        rows=load(base);row=next((r for r in rows if r['id']==ident),None)
        if not row:raise HTTPException(404,t('missing'))
        if body.action=='apply':return apply(base,ident)
        if body.action=='delete':put(base,[r for r in rows if r is not row]);return dict(id=ident,deleted=True)
        if body.action=='rename':
            if not body.name:raise HTTPException(400,t('invalid'))
            row['name']=body.name
        else:row['shared']=body.action=='share'
        put(base,rows);return row
