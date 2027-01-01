"""Named settings of an image or video model, in the same spirit as the voice profiles.

"Recommended" comes from the catalog and cannot be changed or deleted. Everything a person saves
stays in the Ember data folder, so an update never touches it.
"""
import json,secrets,threading,time
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from .config import HOME,ROOT,t
from .voice_job_io import write_json
from . import visual_engines as engines

router=APIRouter(prefix='/visual-profiles');lock=threading.RLock()
STORE=HOME/'visual-profiles.json'
RECOMMENDED='recommended'
ORIENTATIONS=['landscape','portrait','square']
SAMPLERS=['euler','euler_a','heun','dpm++2m']

def load():
    """Saved profiles and the default of each model. A damaged file is reported, never replaced."""
    if not STORE.is_file():return dict(profiles=[],default={})
    try:data=json.loads(STORE.read_text(encoding='utf-8'));return dict(profiles=list(data['profiles']),default=dict(data['default']))
    except (OSError,ValueError,KeyError,TypeError):raise engines.EngineError('visual_profiles_unreadable')

def put(data):STORE.parent.mkdir(parents=True,exist_ok=True);write_json(STORE,dict(schema=1,**data))

def adjustable(model_id):
    """What can be set for a model, with its limits and recommended value. Shown as is to pages and tools."""
    if engines.kind_of(model_id) is None:raise engines.EngineError('visual_unknown_model')
    row=engines.describe(model_id,engines.cards());model=engines.MODELS.get(model_id,{});good=model.get('recommended',{});result={}
    for key,(low,high,step) in model.get('limits',{}).items():
        result[key]=dict(type='integer' if key=='steps' else 'number',min=low,max=high,step=step,recommended=good[key])
    if model:result['sampler']=dict(type='choice',choices=SAMPLERS,recommended=good['sampler'])
    sizes=list(row['sizes'])
    result['quality']=dict(type='choice',choices=sizes,recommended=good.get('quality') or ('hd_fast' if 'hd_fast' in sizes else sizes[0]))
    result['orientation']=dict(type='choice',choices=ORIENTATIONS,recommended='portrait' if row['kind']=='image' else 'landscape')
    if row['frames']:
        frames=row['frames'];result['frames']=dict(type='choice',choices=frames,recommended=good.get('frames') or min(frames,key=lambda n:abs(n-2*row['fps'])))
    result['seed_mode']=dict(type='choice',choices=['fixed','random'],recommended='fixed')
    result['seed']=dict(type='integer',min=0,max=2147483647,step=1,recommended=42)
    return result

def label(key):return t('visual_set_'+key)

def checked(model_id,values,rules=None):
    """The given values after checking. Every refusal names the setting and what is allowed."""
    rules=rules or adjustable(model_id);result={}
    for key,value in values.items():
        rule=rules.get(key)
        if not rule:raise engines.EngineError('visual_setting_unknown',name=str(key)[:40],allowed=', '.join(rules))
        if rule['type']=='choice':
            if isinstance(value,bool) or value not in rule['choices']:raise engines.EngineError('visual_setting_choice',name=label(key),allowed=', '.join(map(str,rule['choices'])))
        else:
            whole=rule['type']=='integer'
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not rule['min']<=value<=rule['max'] or whole and value!=int(value):
                raise engines.EngineError('visual_setting_range',name=label(key),low=rule['min'],high=rule['max'])
            if whole and (value-rule['min'])%rule['step']:raise engines.EngineError('visual_setting_step',name=label(key),low=rule['min'],high=rule['max'],step=rule['step'])
            value=int(value) if whole else round(float(value),3)
        result[key]=value
    return result

def recommended(rules):return {k:v['recommended'] for k,v in rules.items()}

def find(model_id,profile=''):
    """A profile by ID or by name. Empty means the default of the model."""
    data=load();wanted=(profile or data['default'].get(model_id) or RECOMMENDED).strip();rows=[r for r in data['profiles'] if r['model']==model_id]
    if wanted.casefold() in (RECOMMENDED,t('visual_profile_recommended').casefold()):return dict(id=RECOMMENDED,name=t('visual_profile_recommended'),model=model_id,settings={})
    row=next((r for r in rows if r['id']==wanted),None) or next((r for r in rows if r['name'].casefold()==wanted.casefold()),None)
    if row:return row
    if not profile:return dict(id=RECOMMENDED,name=t('visual_profile_recommended'),model=model_id,settings={})
    raise engines.EngineError('visual_profile_missing',name=profile[:100])

def usable(model_id,settings,rules):
    """Saved values that this version still supports; anything else falls back to the recommended value."""
    good=recommended(rules)
    for key,value in settings.items():
        try:good.update(checked(model_id,{key:value},rules))
        except engines.EngineError:pass
    return good

def settle(model_id,profile='',settings=None):
    """Exact values of one job: recommended, then the profile, then what was given for this job."""
    rules=adjustable(model_id);row=find(model_id,profile);given=checked(model_id,settings or {},rules)
    base=usable(model_id,row['settings'],rules);values={**base,**given}
    if 'seed' in given and 'seed_mode' not in given:values['seed_mode']='fixed'
    if values['seed_mode']=='random':values['seed']=secrets.randbelow(2147483648)
    changed=sorted(k for k in values if values[k]!=base[k] and not (k=='seed' and values['seed_mode']=='random'))
    return dict(profile_id=row['id'],profile_name=row['name'],values=values,changed=changed)

def public(model_id):
    rules=adjustable(model_id);data=load();default=find(model_id)['id']
    rows=[dict(id=RECOMMENDED,name=t('visual_profile_recommended'),settings=recommended(rules),builtin=True)]
    rows+=[dict(id=r['id'],name=r['name'],settings=usable(model_id,r['settings'],rules),builtin=False) for r in data['profiles'] if r['model']==model_id]
    return dict(model=model_id,settings=rules,profiles=[dict(r,default=r['id']==default) for r in rows],tips=t('visual_tips_'+model_id) if model_id in engines.MODELS or model_id in engines.LEGACY else '')

def unique(data,model_id,name,skip=''):
    taken={r['name'].casefold() for r in data['profiles'] if r['model']==model_id and r['id']!=skip}|{RECOMMENDED,t('visual_profile_recommended').casefold()}
    if name.casefold() in taken:raise engines.EngineError('visual_profile_name_taken',name=name)
    return name

class Save(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    model:str=Field(max_length=80)
    name:str=Field(min_length=1,max_length=100)
    settings:dict=Field(default_factory=dict,max_length=20)
    # Values that are not given come from this profile.
    based_on:str=Field(default='',max_length=100)
    default:bool=False

class Change(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    model:str=Field(max_length=80)
    profile:str=Field(min_length=1,max_length=100)
    action:Literal['rename','copy','update','default','delete']
    name:str=Field(default='',max_length=100)
    settings:dict=Field(default_factory=dict,max_length=20)

def refused(error):return HTTPException(404 if error.key in ('visual_profile_missing','visual_unknown_model') else 400,error.text())

@router.get('/app.js')
def javascript():return FileResponse(ROOT/'ember_video/visual-profiles.js')

@router.get('/{model_id}')
def profiles(model_id:str):
    try:return public(model_id)
    except engines.EngineError as error:raise refused(error)

@router.post('')
def save(body:Save):
    try:
        with lock:
            rules=adjustable(body.model);base=usable(body.model,find(body.model,body.based_on or RECOMMENDED)['settings'],rules);data=load()
            row=dict(id='profile_'+secrets.token_hex(8),model=body.model,name=unique(data,body.model,body.name),settings={**base,**checked(body.model,body.settings,rules)},created_at=time.time())
            data['profiles'].append(row)
            if body.default:data['default'][body.model]=row['id']
            put(data)
        return dict(public(body.model),saved=row['id'])
    except engines.EngineError as error:raise refused(error)

@router.post('/change')
def change(body:Change):
    try:
        with lock:
            found=find(body.model,body.profile);data=load();fixed=found['id']==RECOMMENDED;saved=found['id']
            if fixed and body.action not in ('copy','default'):raise engines.EngineError('visual_profile_fixed')
            row=None if fixed else next(r for r in data['profiles'] if r['id']==found['id'])
            if body.action in ('rename','copy') and not body.name:raise engines.EngineError('visual_profile_name_needed')
            if body.action=='rename':row['name']=unique(data,body.model,body.name,row['id'])
            elif body.action=='update':row['settings']={**row['settings'],**checked(body.model,body.settings)}
            elif body.action=='default':
                if fixed:data['default'].pop(body.model,None)
                else:data['default'][body.model]=row['id']
            elif body.action=='delete':
                data['profiles']=[r for r in data['profiles'] if r is not row]
                if data['default'].get(body.model)==row['id']:data['default'].pop(body.model)
            else:
                settings=recommended(adjustable(body.model)) if fixed else dict(row['settings'])
                copy=dict(id='profile_'+secrets.token_hex(8),model=body.model,name=unique(data,body.model,body.name),settings=settings,created_at=time.time())
                data['profiles'].append(copy);saved=copy['id']
            put(data)
        return dict(public(body.model),saved=saved if body.action!='delete' else '')
    except engines.EngineError as error:raise refused(error)
