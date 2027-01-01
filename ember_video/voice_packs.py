"""Voices offered for download, and what kind of voice each installed one is.

A pack is one ZIP: voice.json, reference.wav, optional settings.json and, for a
fine-tuned voice, adapter.pt with receipt.json. The catalog is read from the
repository, so a voice can be offered without a new program version.
"""
import hashlib,json,re,shutil,threading,time,zipfile
from pathlib import Path
from fastapi import APIRouter,HTTPException,UploadFile,File
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict
from .config import ROOT,t
from . import voice_groups,voice_meta
from .i18n import translate
from .library_paths import training_dir,voices_dir
from .voice_job_io import read_json,write_json

REPO='MellowYAK/EmberVideo'
CATALOG=ROOT/'assets/voice-catalog.json'
LIVE='https://raw.githubusercontent.com/'+REPO+'/rc12-copper/assets/voice-catalog.json'
RELEASES='https://github.com/'+REPO+'/releases/download/'
ENGINES=('chatterbox','espeech_ru','cosyvoice3','qwen3_1_7b')
FILES={'profiles.json','voice.json','reference.wav','settings.json','adapter.pt','receipt.json'}
LIMIT=256*1024*1024
router=APIRouter(prefix='/voice-packs');lock=threading.RLock();jobs={};cache={'at':0,'rows':None}

def home():
    import voice_engine
    return voice_engine.HOME

NAMES={'chatterbox':'Chatterbox','espeech_ru':'ESpeech','cosyvoice3':'CosyVoice 3','qwen3_1_7b':'Qwen3-TTS'}
# Words people use for the same detail, in the languages of the interface.
WORDS={'he':'hebrew עברית иврит','ru':'russian רוסית русский','en':'english אנגלית английский','female':'female woman נשי נשית אישה женский','male':'male man גברי גבר мужской',
       'unknown':'','fine_tuned':'fine-tuned finetuned fine-tuning trained פיינטיונינג פיינטיון מאומן אומן дообученный','sample':'sample cloned דוגמית מדוגמית образец','engine':'engine default מנוע движок'}

def describe(row):
    """One line that says what a voice is, for people and for chat clients."""
    kind=row.get('kind');engines=row.get('compatible_models') or row.get('engines') or []
    if kind=='fine_tuned':engine='works only on '+NAMES.get(row.get('best_engine') or row.get('training_engine'),'its own engine')
    elif row.get('best_engine'):engine='engine '+NAMES[row['best_engine']]
    else:engine='no engine chosen; supported: '+', '.join(NAMES.get(e,e) for e in engines)
    label={'fine_tuned':'fine-tuned voice','sample':'plain voice imitated from a recording, not fine-tuned','engine':"the engine's default voice"}.get(kind,'')
    language={'he':'Hebrew','ru':'Russian','en':'English'}.get(row.get('language'),'language not set')
    return ' | '.join([row.get('name') or row['id'],language,row.get('gender') or 'unknown',label,engine])

def search(rows,query='',language='all',gender='all',kind='all',model=None):
    """Exact filters plus free words in any order, in Hebrew, Russian or English."""
    result=[];words=[w for w in re.split(r'[\s,]+',query.casefold()) if w]
    for row in rows:
        engines=row.get('compatible_models') or row.get('engines') or []
        if language!='all' and row.get('language')!=language or gender!='all' and (row.get('gender') or 'unknown')!=gender:continue
        if kind!='all' and row.get('kind')!=kind or model and model not in engines:continue
        details=[row.get(k) or '' for k in ('name','id','category','accent','group','variation')]+list(row.get('selection_aliases') or [])+list(row.get('tags') or [])+list((row.get('description') or {}).values())+list((row.get('tagline') or {}).values())+list(row.get('uses') or [])
        exact=set(' '.join(WORDS.get(row.get(k) or 'unknown','') for k in ('language','gender','kind')).split())
        text=' '.join(details+[NAMES.get(e,'')+' '+e for e in engines]).casefold()
        if all(w in exact or w in text or w[:1] in 'בהול' and w[1:] in exact for w in words):result.append({'summary':describe(row),**row})
    return result

def valid(row):
    """A catalog row that is safe to show and to download."""
    try:
        assert re.fullmatch(r'voice_[a-f0-9]{24}',row['id']) and re.fullmatch(r'[a-f0-9]{64}',row['sha256'])
        assert row['kind'] in ('fine_tuned','sample') and row['language'] in ('he','ru','en') and row['gender'] in ('male','female','unknown')
        assert row['engines'] and all(e in ENGINES for e in row['engines']) and row['best_engine'] in row['engines']
        assert row['kind']=='sample' or len(row['engines'])==1
        assert row['url'].startswith(RELEASES) and '..' not in row['url'] and 0<int(row['size'])<=LIMIT
        assert 0<len(row['name'])<=100 and isinstance(row.get('description',{}),dict)
        return True
    except (AssertionError,KeyError,TypeError,ValueError):return False

def catalog():
    if cache['rows'] is not None and time.time()-cache['at']<300:return cache['rows'],cache['live']
    live=False
    try:
        import httpx
        with httpx.Client(timeout=8,trust_env=False) as client:
            reply=client.get(LIVE);reply.raise_for_status();data=reply.json();live=True
    except Exception:data=json.loads(CATALOG.read_text(encoding='utf-8'))
    rows=[{**{k:v for k,v in row.items() if k not in voice_meta.FIELDS},**voice_meta.clean(row)} for row in data.get('voices',[]) if valid(row)] if isinstance(data,dict) else []
    cache.update(at=time.time(),rows=rows,live=live)
    return rows,live

@router.get('')
def packs():
    rows,live=catalog();folder=voices_dir(home())
    return dict(online=live,voices=[{**row,'installed':(folder/(row['id']+'.json')).is_file(),'job':jobs.get(row['id'])} for row in rows])

def unpack(archive,row,base):
    """Check and place one pack. Existing voices, trainings and settings are never replaced."""
    from .voice_processing import Processing,read,save
    from .voice_settings_profiles import adopt
    voices=voices_dir(base);target=voices/(row['id']+'.json')
    with zipfile.ZipFile(archive) as z:
        names=[i.filename for i in z.infolist()]
        if set(names)-FILES or len(names)!=len(set(names)) or sum(i.file_size for i in z.infolist())>LIMIT:raise ValueError('pack')
        extra=json.loads(z.read('profiles.json').decode('utf-8')) if 'profiles.json' in names else []
        if target.exists():return adopt(base,row['id'],extra)
        value=json.loads(z.read('voice.json').decode('utf-8'));trained=row['kind']=='fine_tuned'
        if value.get('id')!=row['id'] or trained!=bool(value.get('training_id')):raise ValueError('pack')
        if trained:
            ident=value['training_id']
            if not re.fullmatch('[a-f0-9]{24}',ident) or value.get('training_engine')!=row['best_engine'] or value.get('language')!=row['language']:raise ValueError('pack')
            place=training_dir(base)/ident;partial=place.with_name(ident+'.partial')
            if not place.exists():
                shutil.rmtree(partial,ignore_errors=True);partial.mkdir(parents=True)
                for name in ('adapter.pt','receipt.json','reference.wav'):(partial/name).write_bytes(z.read(name))
                write_json(partial/'session.json',dict(id=ident,name=value['name'],language=value['language'],engine=value['training_engine'],accent=value.get('accent',''),voice_id='',
                    status='trained',revision=1,created_at=time.time(),sources=[],experimental=True,trained_voice_id=row['id'],downloaded=True))
                partial.replace(place)
        voices.mkdir(parents=True,exist_ok=True)
        (voices/(row['id']+'.wav')).write_bytes(z.read('reference.wav'))
        if row['id'] not in read(base).get('voices',{}):
            settings=json.loads(z.read('settings.json').decode('utf-8')) if 'settings.json' in names else {'quality':'quality'}
            save(base,row['id'],Processing(**{**settings,'model':row['best_engine']}).model_dump())
        allowed=('id','name','category','language','gender','accent','training_id','training_engine','training_review','reference_seconds','source_seconds','source_count','mode','analyzed_segments')
        try:place={k:voice_groups.clean(k,value[k]) for k in voice_groups.LIMITS if value.get(k)}
        except ValueError:place={}
        if place:voice_groups.assign(base,row['id'],**place)
        # The JSON is written last: a voice appears only when all its files are in place.
        write_json(target,{**{k:value[k] for k in allowed if k in value},**voice_meta.clean(value),'downloaded':True})
        adopt(base,row['id'],extra)

def download(row):
    job=jobs[row['id']];temporary=home()/'tmp'/('pack-'+row['id']+'.zip')
    try:
        import httpx
        temporary.parent.mkdir(parents=True,exist_ok=True);digest=hashlib.sha256();size=0
        with httpx.Client(timeout=60,follow_redirects=True,trust_env=False) as client,client.stream('GET',row['url']) as reply,temporary.open('wb') as out:
            reply.raise_for_status()
            for block in reply.iter_bytes(1024*1024):
                size+=len(block)
                if size>row['size']:raise ValueError('size')
                digest.update(block);out.write(block);job['progress']=round(100*size/row['size'])
        if size!=row['size'] or digest.hexdigest()!=row['sha256']:raise ValueError('hash')
        with lock:unpack(temporary,row,home())
        job.update(status='ready',progress=100)
    except Exception as exc:job.update(status='failed',error=t('voice_pack_failed'),detail=type(exc).__name__)
    finally:temporary.unlink(missing_ok=True)

class Share(BaseModel):
    model_config=ConfigDict(extra='forbid')
    permission:bool=False

@router.get('/file/{ident}')
def transfer_file(ident:str):
    """One file with the voice, its training, settings and all profiles, for another computer."""
    if not re.fullmatch(r'voice_[a-f0-9]{24}',ident) or not (voices_dir(home())/(ident+'.json')).is_file():raise HTTPException(404,t('missing'))
    try:row=export(home(),ident,home()/'tmp'/'voice-files',private=True)
    except (OSError,KeyError,ValueError):raise HTTPException(400,t('voice_share_failed'))
    name=re.sub(r'[<>:"/\\\\|?*\x00-\x1f]','_',row['name'])[:80]
    return FileResponse(home()/'tmp'/'voice-files'/(ident+'.zip'),filename='Ember voice - '+name+'.zip')

@router.post('/file')
async def transfer_import(file:UploadFile=File(...)):
    temporary=home()/'tmp'/('import-'+str(time.time_ns())+'.zip');temporary.parent.mkdir(parents=True,exist_ok=True);size=0
    try:
        with temporary.open('wb') as out:
            while block:=await file.read(1024*1024):
                size+=len(block)
                if size>LIMIT:raise ValueError('size')
                out.write(block)
        with zipfile.ZipFile(temporary) as z:
            if z.getinfo('voice.json').file_size>1024*1024:raise ValueError('pack')
            value=json.loads(z.read('voice.json').decode('utf-8'))
            settings=json.loads(z.read('settings.json').decode('utf-8')) if 'settings.json' in z.namelist() else {}
        trained=bool(value.get('training_id'));engine=value.get('training_engine') if trained else settings.get('model','chatterbox')
        row=dict(id=value['id'],name=value['name'],kind='fine_tuned' if trained else 'sample',language=value['language'],gender=value.get('gender') or 'unknown',engines=[engine],best_engine=engine,
                 url=RELEASES+'local.zip',size=size,sha256='0'*64)
        if not valid(row):raise ValueError('pack')
        with lock:unpack(temporary,row,home())
        return dict(id=row['id'],name=row['name'])
    except Exception:raise HTTPException(400,t('voice_pack_failed'))
    finally:temporary.unlink(missing_ok=True)

@router.post('/share/{ident}')
def share(ident:str,body:Share):
    """Prepare files for the voice repository on this computer. Nothing is sent anywhere."""
    if not re.fullmatch(r'voice_[a-f0-9]{24}',ident) or not (voices_dir(home())/(ident+'.json')).is_file():raise HTTPException(404,t('missing'))
    if not body.permission:raise HTTPException(400,t('voice_share_permission'))
    gaps=voice_meta.missing(read_json(voices_dir(home())/(ident+'.json')))
    if gaps:raise HTTPException(400,t('voice_share_missing')+' '+', '.join(translate('ui.local_voice.sort_need_'+g) for g in gaps))
    folder=home()/'shared-voices'
    try:row=export(home(),ident,folder)
    except (OSError,KeyError,ValueError):raise HTTPException(400,t('voice_share_failed'))
    write_json(folder/(ident+'.json'),row)
    return dict(folder=str(folder),files=[ident+'.zip',ident+'.json'],entry=row)

class ShareMany(BaseModel):
    model_config=ConfigDict(extra='forbid')
    permission:bool=False
    voices:list[str]|None=None

@router.post('/share-many')
def share_many(body:ShareMany):
    """Prepare every chosen voice and one catalog for all of them. Without a list: voices marked as permitted."""
    if not body.permission:raise HTTPException(400,t('voice_share_permission'))
    base=home();folder=base/'shared-voices';ready=[];skipped=[];rows=[]
    for path in sorted(voices_dir(base).glob('voice_*.json')):
        value=read_json(path)
        if value.get('hidden') or (value['id'] not in body.voices if body.voices is not None else not value.get('share_permission')):continue
        rows.append(value)
    for ident in set(body.voices or [])-{v['id'] for v in rows}:skipped.append(dict(id=ident,name=ident,missing=[],error=t('missing')))
    for value in rows:
        gaps=voice_meta.missing(value)
        if gaps:skipped.append(dict(id=value['id'],name=value['name'],missing=gaps,error=''));continue
        try:row=export(base,value['id'],folder)
        except (OSError,KeyError,ValueError):skipped.append(dict(id=value['id'],name=value['name'],missing=[],error=t('voice_share_failed')));continue
        write_json(folder/(value['id']+'.json'),row);ready.append(row)
    if ready:write_json(folder/'voice-catalog.json',dict(schema=1,voices=ready))
    return dict(folder=str(folder),ready=ready,skipped=skipped,uploaded=False)

@router.post('/{ident}')
def install(ident:str):
    row=next((r for r in catalog()[0] if r['id']==ident),None)
    if not row:raise HTTPException(404,t('missing'))
    with lock:
        if jobs.get(ident,{}).get('status')!='running':
            jobs[ident]=dict(status='running',progress=0)
            threading.Thread(target=download,args=(row,),daemon=True).start()
    return jobs[ident]

def current_reference(base,value):
    folder=voices_dir(base);seen=set()
    while value.get('reference_revision') or value.get('source_voice_id'):
        ident=value.get('reference_revision') or value['source_voice_id']
        if ident in seen or not re.fullmatch(r'voice_[a-f0-9]{24}',ident):raise ValueError('reference')
        seen.add(ident);value=read_json(folder/(ident+'.json'))
    return folder/(value['id']+'.wav')

def export(base,ident,output,description=None,private=False):
    """Prepare a pack and its catalog row. Recordings, transcripts and source names are left out.

    A public pack has only profiles marked for sharing. A private one, for moving to
    another computer, has all profiles and the exact current settings.
    """
    base=Path(base);value=read_json(voices_dir(base)/(ident+'.json'));trained=bool(value.get('training_id'))
    from .voice_processing import effective
    engine=value.get('training_engine') if trained else effective(base,ident)['model']
    if not private and value.get('gender') not in ('male','female'):raise ValueError('Set the gender of this voice first')
    clean={k:value[k] for k in ('id','name','category','language','gender','training_id','training_engine','training_review','reference_seconds') if k in value}
    place={k:v for k,v in voice_groups.merge(base,[value])[0].items() if k in voice_groups.LIMITS};clean.update(voice_meta.clean(value));clean.update(place)
    settings=effective(base,ident);active=dict(settings)
    if not private:
        for key in ('instructions','voice_script','pronunciations','letter_rules'):settings.pop(key,None)
    from .voice_settings_profiles import load as saved_profiles
    chosen=[p for p in saved_profiles(base) if p['voice_id']==ident and (private or p.get('shared'))]
    output=Path(output);output.mkdir(parents=True,exist_ok=True);path=output/(ident+'.zip')
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('voice.json',json.dumps(clean,ensure_ascii=False));z.writestr('settings.json',json.dumps(settings,ensure_ascii=False))
        if chosen:z.writestr('profiles.json',json.dumps(chosen,ensure_ascii=False))
        # An edited voice speaks from its newest recording, a copy from the recording of its source.
        z.write(current_reference(base,value),'reference.wav')
        if trained:
            for name in ('adapter.pt','receipt.json'):z.write(training_dir(base)/value['training_id']/name,name)
    row=dict(id=ident,name=value['name'],kind='fine_tuned' if trained else 'sample',language=value['language'],gender=value.get('gender') or 'unknown',profiles=[p['name'] for p in chosen],engines=[engine],best_engine=engine,
             category=value.get('category','general'),**place,**{**voice_meta.clean(value),'description':description or value.get('description') or {}},recommended_profile=next((p['name'] for p in chosen if p['settings']==active),''),
             hebrew_profile=('B' if settings['phrasing']=='narrative' else 'A') if value['language']=='he' and engine=='chatterbox' else '',url=RELEASES+'voices/'+path.name,size=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    if not valid(row):raise ValueError('Voice cannot be offered with these details')
    return row
