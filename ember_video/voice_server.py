"""Loopback-only voice workbench with same-origin mutation protection."""
from .windows_shell import powershell_executable
from pathlib import Path
import sys,os,re,json,time,secrets,threading,subprocess
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from voice_engine import Engine,HOME,profiles,enroll,resolve_voice
from ember_video.voice_job_io import read_json,write_json
from ember_video.library_paths import voices_dir
from ember_video import voice_groups,voice_meta
from voice_processing import Processing,effective,read as read_processing,save as save_processing,with_training_models
from fastapi import FastAPI,Request,UploadFile,File,Form,HTTPException
from fastapi.responses import FileResponse,JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,Field,field_validator
from typing import Literal

HOME.mkdir(parents=True,exist_ok=True)
from local_gpu_slot import recover_stale as recover_gpu_lease
recover_gpu_lease()
CATALOG=json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
from ember_video.i18n import translate, catalog as media_catalog, locale_boundary
def text(key):return translate(key)
app=FastAPI(docs_url=None,redoc_url=None)
from ember_video.help_pages import router as help_router
app.include_router(help_router)
from ember_video.voice_packs import router as voice_packs_router
app.include_router(voice_packs_router)
from ember_video.voice_settings_profiles import router as voice_profiles_router
app.include_router(voice_profiles_router)
from ember_video.enhance_studio import router as enhance_router
app.include_router(enhance_router)
from ember_video.dubbing import router as dubbing_router,recover as recover_dubbing
app.include_router(dubbing_router)
recover_dubbing()

@app.get('/dubbing-studio')
def dubbing_page():return FileResponse(ROOT/'ember_video/dubbing.html')
@app.get('/dubbing.js')
def dubbing_js():return FileResponse(ROOT/'ember_video/dubbing.js')
@app.get('/dubbing.css')
def dubbing_css():return FileResponse(ROOT/'ember_video/dubbing.css')
from ember_video.projects import router as projects_router
from ember_video import project_tracking
app.include_router(projects_router)
from ember_video.channel_history import router as channel_history_router
app.include_router(channel_history_router)
from ember_video.video_library import router as video_library_router
app.include_router(video_library_router)
from ember_video.video_templates import router as video_templates_router,project_router as project_template_router
app.include_router(project_template_router)
app.include_router(video_templates_router)
from ember_video.chat_recovery import router as recovery_router
app.include_router(recovery_router)
from ember_video.word_avoidance import router as word_avoidance_router
app.include_router(word_avoidance_router)
from ember_video.media import router as media_router
app.include_router(media_router)
from ember_video.stock_video import router as stock_router
app.include_router(stock_router)
from ember_video.clip_review import router as clip_review_router
app.include_router(clip_review_router)
from ember_video.music import router as music_router
app.include_router(music_router)
from ember_video.sounds import router as sounds_router
app.include_router(sounds_router)
from ember_video.media_previews import router as previews_router
app.include_router(previews_router)
from ember_video.social import router as social_router
app.include_router(social_router)
from ember_video.comment_inbox import router as comment_inbox_router
app.include_router(comment_inbox_router)
from ember_video.youtube import router as youtube_router
app.include_router(youtube_router)
from ember_video.tiktok import router as tiktok_router
app.include_router(tiktok_router)
from ember_video.download_tools import router as download_router, recover as recover_downloads
app.include_router(download_router)
recover_downloads()
from ember_video.image_layers import router as animation_router
app.include_router(animation_router)
from ember_video.scene_builder import router as scene_builder_router
app.include_router(scene_builder_router)
from ember_video.voice_designer import router as designer_router, recover as recover_designs
app.include_router(designer_router)
recover_designs()
from ember_video.voice_training import router as training_router, recover as recover_training
app.include_router(training_router)
recover_training()
from ember_video.activity import router as activity_router,watch as watch_activity
app.include_router(activity_router)
from ember_video.image_video import router as image_video_router, recover as recover_image_video
app.include_router(image_video_router)
from ember_video.text_image import router as text_image_router
app.include_router(text_image_router)
from ember_video.visual_engines import router as visual_engines_router
app.include_router(visual_engines_router)
from ember_video.visual_profiles import router as visual_profiles_router
app.include_router(visual_profiles_router)
recover_image_video()
@app.on_event('startup')
def start_activity_monitor():threading.Thread(target=watch_activity,daemon=True,name='video-activity').start()

@app.get('/voice-training.js')
def training_js():return FileResponse(ROOT/'ember_video/voice-training.js')

@app.get('/voice-designer.js')
def designer_js():return FileResponse(ROOT/'ember_video/voice-designer.js')


@app.get('/animation.js')
def animation_js():return FileResponse(ROOT/'ember_video/animation.js')

@app.get('/download-tools.js')
def download_tools_js():return FileResponse(ROOT/'ember_video/download-tools.js')
app.middleware('http')(locale_boundary)
pool=ThreadPoolExecutor(max_workers=1);engine=Engine()
last_work=time.monotonic()
inference=None
inference_active=0
release_requested=False
inference_lock=threading.Lock()

@app.exception_handler(RequestValidationError)
@app.exception_handler(ValueError)
async def invalid(request,error):return JSONResponse({'detail':text('ui.local_voice.error')},400)

@app.exception_handler(Exception)
async def failed(request,error):return JSONResponse({'detail':text('ui.local_voice.error')},500)

def retire_inference():
    global inference,engine_control_future
    if inference is not None:
        engine_control_future=inference.submit(control_inference,None)
        inference.shutdown(wait=False,cancel_futures=False)
        inference=None

def release_idle():
    global inference
    while True:
        time.sleep(20)
        with inference_lock:
            if inference_active or (engine_control_future is not None and not engine_control_future.done()) or engine_preferences().get('keep_warm') or time.monotonic()-last_work<120:continue
            if inference:
                retire_inference()

def infer(spec,folder):
    # A disposable process releases native CPU allocators as well as CUDA caches.
    saved=folder/'status.json'
    state=read_json(saved) if saved.exists() else dict(id=folder.name,started_at=time.time())
    state['status']='running'
    def progress(**values):
        if (folder/'cancel.request').exists():raise RuntimeError('job_cancelled')
        state.update(values,updated_at=time.time())
        try:write_status(folder,state)
        except PermissionError:pass  # A transient status reader must not abort audio generation.
    if spec.get('mode')=='enhance':
        from ember_video.voice_enhance import standalone
        result=standalone(folder,progress)
    elif (folder/'dialogue.json').exists():
        from ember_video.voice_dialogue import render
        result=render(engine,json.loads((folder/'dialogue.json').read_text(encoding='utf-8')),folder,progress)
    else:result=engine.run(spec,folder,progress)
    if spec.get('cleanup')=='resemble' and result.get('audio'):
        from ember_video.voice_enhance import finish
        result=finish(folder,result,progress,engine)
    write_json(HOME/'engine-runtime.json',runtime_snapshot())
    return result

def run_inference(spec,folder,worker=None):
    global inference,inference_active,last_work,release_requested
    with inference_lock:
        if inference is None:
            import multiprocessing
            inference=ProcessPoolExecutor(max_workers=1,mp_context=multiprocessing.get_context('spawn'))
        inference_active+=1
        future=inference.submit(worker or infer,spec,folder)
    try:return future.result()
    finally:
        with inference_lock:
            inference_active-=1;last_work=time.monotonic()
            if not inference_active and release_requested:
                retire_inference();release_requested=False

@app.middleware('http')
async def boundary(request,call_next):
    host=request.headers.get('host','')
    if host not in ('127.0.0.1:8890','localhost:8890','testserver'):return JSONResponse({},400)
    if request.method not in ('GET','HEAD') and (request.headers.get('x-ember-request')!='1' or request.headers.get('origin') not in (None,'http://'+host)):
        return JSONResponse({},403)
    response=await call_next(request)
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'"
    response.headers['Cache-Control']='no-store'
    return response

@app.get('/')
def index():return FileResponse(ROOT/'ember_video/voice_panel.html')
@app.get('/workspace.js')
def workspace_js():return FileResponse(ROOT/'ember_video/workspace.js')
@app.get('/media.js')
def media_js():return FileResponse(ROOT/'ember_video/media.js')
@app.get('/stock.js')
def stock_js():return FileResponse(ROOT/'ember_video/stock.js')
@app.get('/sounds.js')
def sounds_js():return FileResponse(ROOT/'ember_video/sounds.js')

@app.get('/youtube-management.js')
def youtube_management_js():return FileResponse(ROOT/'ember_video/youtube-management.js')

@app.get('/media-extras.js')
def media_extras_js():return FileResponse(ROOT/'ember_video/media-extras.js')

@app.get('/panel.js')
def js():return FileResponse(ROOT/'ember_video/voice_panel.js')
@app.get('/update-signal')
def update_signal():
    """The control centre checks for updates; the studio only shows what it found."""
    import urllib.request
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:8892/update-status',timeout=3) as r:data=json.load(r)
        return {k:data.get(k) for k in ('signal','status','version','installed','checked_at')}
    except (OSError,ValueError):return dict(signal='unknown',status='not_checked')

@app.get('/shell.js')
def shell_js():return FileResponse(ROOT/'ember_video/shell.js')
@app.get('/shell.css')
def shell_css():return FileResponse(ROOT/'ember_video/shell.css')
@app.get('/studio-layout.js')
def studio_layout_js():return FileResponse(ROOT/'ember_video/studio-layout.js')
@app.get('/panel.css')
def css():return FileResponse(ROOT/'ember_video/voice_panel.css')
@app.get('/catalog')
def catalog(lang: str = None):return media_catalog(lang)
def localized_names(rows):
    """An old edit stored the Russian default name of a supplied voice. Show that name in the chosen language."""
    from ember_video.i18n import CATALOGS
    result=[]
    for row in rows:
        name,key=row.get('name'),row.get('label_key')
        if name and key:
            plain=re.sub(r'(ru|en|heb)f?$','',name).strip().casefold()
            if any(str(c.get(key,'')).strip().casefold() in (plain,name.casefold()) for c in CATALOGS.values()):row={k:v for k,v in row.items() if k!='name'}
        result.append(row)
    return result

def listed():return voice_groups.merge(HOME,localized_names(profiles()))

@app.get('/voices')
def voices():return listed()

@app.get('/voice-catalog')
def voice_catalog():
    from voice_engine import reference
    from ember_video.voice_training import voice_adapter
    from ember_video.voice_profiles import PROFILES
    installed=models()
    chosen=read_processing(HOME).get('voices',{})
    settings=with_training_models(HOME,read_processing(HOME))
    fields=('id','name','group','variation','tags','uses','tagline','description','share_permission','label_key','language','gender','category','source_voice_id','source_name','reference_revision','selection_aliases','training_engine','training_review','accent','favorite','mode','source_seconds','reference_seconds','source_count','analyzed_segments','license')
    rows=[]
    for voice in listed():
        row={k:voice[k] for k in fields if k in voice}
        row['name']=row.get('name') or text(row.get('label_key',row['id']))
        try:
            ref=reference(row['id'])
            has_reference=bool(ref and Path(ref).is_file())
        except (OSError,ValueError):has_reference=False
        compatible=[];available=[];adapter_ready=False
        for model in installed:
            mid=model['id']
            if row.get('language') not in model['languages'] or (mid!='chatterbox' and not has_reference):continue
            if voice.get('training_id'):
                if mid!=voice.get('training_engine'):continue
                try:adapter_ready=bool(voice_adapter(row['id'],mid,row['language']))
                except (OSError,ValueError,KeyError,HTTPException):adapter_ready=False
            compatible.append(mid)
            if model['available'] and (not voice.get('training_id') or adapter_ready):available.append(mid)
        saved={**settings.get('global',{}),**settings.get('voices',{}).get(row['id'],{})}
        # What the voice is: trained for one engine, a recording any engine imitates, or an engine's own voice.
        kind='fine_tuned' if voice.get('training_id') else 'sample' if has_reference else 'engine'
        best=voice.get('training_engine') if kind=='fine_tuned' else chosen.get(row['id'],{}).get('model') if kind=='sample' else 'chatterbox'
        row['missing']=voice_meta.missing(row)
        row.update(kind=kind,best_engine=best if best in compatible else None,engine_chosen=bool(best),downloaded=bool(voice.get('downloaded')),
                   reference_audio=has_reference,compatible_models=compatible,available_models=available,
                   saved_quality=saved.get('quality','quality'),saved_model=saved.get('model','chatterbox'),
                   quality_score=None,quality_assessment='not_measured',
                   fine_tuning=dict(status=('adapter_ready' if adapter_ready else 'adapter_unavailable') if voice.get('training_id') else 'reference_only' if has_reference else 'base',engine=voice.get('training_engine'),review=voice.get('training_review')))
        rows.append(row)
    return dict(voices=rows,models=installed,quality_modes=PROFILES,quality_note='Synthesis settings are not measured voice quality. Use listening review to assess output.')

@app.get('/voice-categories')
def categories():
    from voice_engine import CATEGORIES
    return [dict(id=k,label_key='ui.voice.'+k) for k in CATEGORIES]

@app.get('/voices/{vid}/reference')
def voice_reference(vid:str):
    from voice_engine import reference
    if vid=='general':return FileResponse(ROOT/'assets/local_voices/general_he.ogg',media_type='audio/ogg')  # A ready sample: this voice has no recording.
    try:path=reference(vid)
    except ValueError:raise HTTPException(404)
    if not path:raise HTTPException(404)
    return FileResponse(path)

async def save_upload(upload,target):
    size=0
    try:
        with target.open('wb') as f:
            while raw:=await upload.read(1024*1024):
                size+=len(raw)
                if size>512*1024*1024:raise HTTPException(413,text('ui.local_voice.too_large'))
                f.write(raw)
    except Exception:
        target.unlink(missing_ok=True);raise
    if not size:raise HTTPException(400,text('ui.local_voice.empty'))

@app.post('/voices')
async def add_voice(file:list[UploadFile]=File(...),name:str=Form(...),category:str=Form('general'),language:Literal['he','ru','en']=Form('he'),gender:Literal['male','female','unknown']=Form('unknown'),mode:Literal['quick','extended']=Form('quick')):
    if not 1<=len(name.strip())<=100:raise HTTPException(400,text('ui.local_voice.empty'))
    if not 1<=len(file)<=20:raise HTTPException(400,text('ui.local_voice.reference_count'))
    folder=HOME/'uploads';folder.mkdir(exist_ok=True);paths=[];total=0
    try:
        import asyncio
        for upload in file:
            path=folder/secrets.token_hex(12);paths.append(path)
            await save_upload(upload,path)
            total+=path.stat().st_size
            if total>512*1024*1024:raise HTTPException(413,text('ui.local_voice.too_large'))
        data=await asyncio.to_thread(enroll,paths,name.strip(),category,mode)
        data['language']=language;data['gender']=gender;data['source_names']=[Path(upload.filename or str(i)).name for i,upload in enumerate(file)]
        (voices_dir(HOME)/(data['id']+'.json')).write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        return data
    except HTTPException:raise
    except Exception:raise HTTPException(400,text('ui.local_voice.reference_error'))
    finally:
        for path in paths:path.unlink(missing_ok=True)

class EditVoice(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    category:str=Field(max_length=40)
    language:Literal['he','ru','en']='he'
    gender:Literal['male','female','unknown']='unknown'

class VoiceDetails(BaseModel):
    """Only the fields that are sent change."""
    name:str|None=Field(default=None,min_length=1,max_length=100)
    category:str|None=None
    language:Literal['he','ru','en']|None=None
    gender:Literal['male','female','unknown']|None=None
    tags:list[str]|None=Field(default=None,max_length=40)
    uses:list[str]|None=None
    # Text by language. Languages that are not sent stay as they are.
    tagline:dict[str,str]|None=None
    description:dict[str,str]|None=None
    share_permission:bool|None=None
    # Folder of the voice and what is different in this one. Empty text removes it.
    group:str|None=Field(default=None,max_length=300)
    variation:str|None=Field(default=None,max_length=40)

    @field_validator('name')
    @classmethod
    def plain_name(cls,value):
        if value is not None and not value.strip():raise ValueError('name')
        return value.strip() if value else value

    @field_validator('category')
    @classmethod
    def known_category(cls,value):
        from voice_engine import CATEGORIES
        if value is not None and value not in CATEGORIES:raise ValueError('category')
        return value

    @field_validator('tags')
    @classmethod
    def plain_tags(cls,value):return value if value is None else voice_meta.clean_tags(value)

    @field_validator('uses')
    @classmethod
    def known_uses(cls,value):return value if value is None else voice_meta.clean_uses(value)

    @field_validator('tagline')
    @classmethod
    def short_line(cls,value):return value if value is None else voice_meta.clean_text('tagline',value)

    @field_validator('description')
    @classmethod
    def full_text(cls,value):return value if value is None else voice_meta.clean_text('description',value)

@app.post('/voices/{vid}/details')
def edit_voice_details(vid:str,body:VoiceDetails):
    changes={k:v for k,v in body.model_dump(exclude_unset=True).items() if v is not None}
    with voice_edit_lock:
        if vid not in {v['id'] for v in profiles()}:raise HTTPException(404,text('ui.local_voice.voice_missing'))
        if vid=='general' and changes.get('language','he')!='he':raise HTTPException(400,text('ui.local_voice.error'))
        place={k:changes.pop(k) for k in ('group','variation') if k in changes}
        if place:voice_groups.assign(HOME,vid,**place)
        before=next(v for v in profiles() if v['id']==vid)
        for key in ('tagline','description'):
            if key in changes:changes[key]={k:v for k,v in {**(before.get(key) or {}),**changes[key]}.items() if v}
        if vid.startswith('voice_'):
            p=voices_dir(HOME)/(vid+'.json');data=read_json(p);data.update(changes);write_json(p,data)
        else:
            p=HOME/'library-overrides.json';saved=read_json(p) if p.exists() else {}
            saved.setdefault(vid,{}).update(changes);write_json(p,saved)
        return next(v for v in listed() if v['id']==vid)

class FolderVoice(BaseModel):
    id:str
    variation:str|None=Field(default=None,max_length=40)

class VoiceFolder(BaseModel):
    name:str=Field(min_length=1,max_length=300)
    previous:str=Field(default='',max_length=300)
    # A folder that holds only other folders has no voices of its own.
    voices:list[FolderVoice]=Field(default=[],max_length=500)

def folder_problem(error):return text('ui.local_voice.'+({'inside':'folder_inside_itself','group':'folder_too_deep','changed':'folder_undo_late'}.get(str(error)) or 'error'))

@app.post('/voice-folders')
def save_voice_folder(body:VoiceFolder):
    with voice_edit_lock:
        known={v['id'] for v in profiles()}
        if any(v.id not in known for v in body.voices):raise HTTPException(404,text('ui.local_voice.voice_missing'))
        if not body.voices and not any(v.get('group','').startswith(body.previous+'/') for v in listed() if body.previous):raise HTTPException(400,text('ui.local_voice.folder_pick'))
        try:name=voice_groups.save(HOME,body.name,[v.model_dump() for v in body.voices],body.previous)
        except ValueError as error:raise HTTPException(400,folder_problem(error))
        return dict(name=name,voices=[v for v in listed() if v.get('group')==name])

class FolderMove(BaseModel):
    source:str=Field(min_length=1,max_length=300)
    # Empty: the top level. A name that does not exist yet becomes a new folder.
    target:str=Field(default='',max_length=300)
    contents:bool=False

@app.post('/voice-folders/move')
def move_voice_folder(body:FolderMove):
    """Move a folder into another one, or only its voices and subfolders. No voice file moves."""
    with voice_edit_lock:
        try:name,undo=voice_groups.move(HOME,body.source,body.target,body.contents)
        except KeyError:raise HTTPException(404,text('ui.local_voice.folder_missing'))
        except ValueError as error:raise HTTPException(400,folder_problem(error))
        return dict(name=name,undo=undo,voices=len([v for v in listed() if v.get('group') and voice_groups.inside(v['group'],name)]))

class FolderUndo(BaseModel):
    undo:str=Field(min_length=24,max_length=24)

@app.post('/voice-folders/undo')
def undo_voice_folder(body:FolderUndo):
    with voice_edit_lock:
        try:voice_groups.undo(HOME,body.undo)
        except ValueError as error:raise HTTPException(409,folder_problem(error))
        return dict(undone=True)

class VoiceFolderName(BaseModel):
    name:str=Field(min_length=1,max_length=300)

@app.post('/voice-folders/remove')
def remove_voice_folder(body:VoiceFolderName):
    """Only the folder goes. Its voices and subfolders move one level up."""
    with voice_edit_lock:voice_groups.remove(HOME,body.name)
    return dict(removed=True)

class VoiceVariant(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    settings:Processing|None=None

@app.post('/voices/{vid}/variant')
def create_variant(vid:str,body:VoiceVariant):
    source=next((v for v in profiles() if v['id']==vid),None)
    if not source:raise HTTPException(404)
    new_id='voice_'+secrets.token_hex(12)
    data={k:source[k] for k in ('language','gender','category') if k in source}
    data.update(id=new_id,name=body.name,source_voice_id=source.get('source_voice_id',vid),source_name=source.get('source_name') or source.get('name') or text(source.get('label_key','ui.local_voice.base_he')),reference_audio=True)
    settings=body.settings.model_dump() if body.settings else effective(HOME,vid)
    save_processing(HOME,new_id,settings)
    folder=voices_dir(HOME);folder.mkdir(parents=True,exist_ok=True)
    (folder/(new_id+'.json')).write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    return data

@app.post('/voices/{vid}')
def edit_voice(vid:str,body:EditVoice):
    with voice_edit_lock:
        from voice_engine import reference
        try:reference(vid)
        except ValueError:raise HTTPException(404)
        if vid.startswith('library_'):
            p=HOME/'library-overrides.json'
            saved=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
            saved.setdefault(vid,{}).update(body.model_dump());write_json(p,saved)
            return saved[vid]
        if not vid.startswith('voice_'):raise HTTPException(400)
        p=voices_dir(HOME)/(vid+'.json');data=json.loads(p.read_text(encoding='utf-8'));data.update(body.model_dump());write_json(p,data);return data

class ProcessingUpdate(BaseModel):
    scope:str=Field(max_length=100)
    settings:Processing|None=None

# References are immutable revisions. Only the profile pointer is swapped after
# successful analysis, so concurrent inference never reads half-written audio.
voice_edit_lock=threading.RLock()

def editable_profile(vid):
    value=next((v for v in profiles() if v['id']==vid),None)
    if not value or vid=='general':raise HTTPException(404)
    return value

def source_profile(value):
    seen=set()
    while value.get('reference_revision') or value.get('source_voice_id'):
        vid=value.get('reference_revision') or value['source_voice_id']
        if vid in seen:raise HTTPException(400)
        seen.add(vid)
        value=next((v for v in profiles(True) if v['id']==vid),{})
    return value

def voice_samples(value):
    from voice_engine import reference
    source=source_profile(value);vid=source['id']
    folder=voices_dir(HOME)/'sources'/vid
    result=[]
    for index in range(source.get('source_count',0)):
        path=folder/str(index)
        if path.is_file():
            names=source.get('source_names',[])
            result.append((str(index),path,names[index] if index<len(names) else str(index)))
    if not result:
        result=[('0',Path(reference(value['id'])),value.get('name',value['id'])+'.wav')]
    return result

@app.get('/voices/{vid}/samples')
def list_voice_samples(vid:str):
    value=editable_profile(vid)
    return {'voice':value,'samples':[dict(id=i,name=n) for i,p,n in voice_samples(value)]}

@app.get('/voices/{vid}/samples/{sample_id}')
def get_voice_sample(vid:str,sample_id:str,download:bool=False):
    import mimetypes
    item=next((row for row in voice_samples(editable_profile(vid)) if row[0]==sample_id),None)
    if not item:raise HTTPException(404)
    return FileResponse(item[1],media_type=mimetypes.guess_type(item[2])[0] or 'audio/wav',filename=Path(item[2]).name if download else None)

@app.post('/voices/{vid}/samples')
async def update_voice_samples(vid:str,keep:str=Form(...),file:list[UploadFile]=File(default=[])):
    import asyncio
    paths=[]
    try:
        indices=json.loads(keep)
        if not isinstance(indices,list) or any(not isinstance(i,str) for i in indices) or len(set(indices))!=len(indices):raise ValueError()
        folder=HOME/'uploads';folder.mkdir(exist_ok=True)
        for upload in file:
            path=folder/secrets.token_hex(12);paths.append(path)
            await save_upload(upload,path)
        def rebuild():
            with voice_edit_lock:
                value=editable_profile(vid)
                existing={i:(p,n) for i,p,n in voice_samples(value)}
                if any(i not in existing for i in indices):raise ValueError()
                inputs=[existing[i][0] for i in indices]+paths
                names=[existing[i][1] for i in indices]+[Path(u.filename or 'audio').name for u in file]
                if not 1<=len(inputs)<=20:raise ValueError()
                if sum(p.stat().st_size for p in inputs)>512*1024*1024:raise ValueError()
                data=enroll(inputs,value.get('name',vid),value.get('category','general'),'extended',hidden=True)
                data['source_names']=names
                write_json(voices_dir(HOME)/(data['id']+'.json'),data)
                patch={'reference_revision':data['id']}
                for key in ('source_count','source_seconds','reference_seconds','analyzed_segments'):patch[key]=data[key]
                if vid.startswith('library_'):
                    target=HOME/'library-overrides.json'
                    saved=read_json(target) if target.exists() else {}
                    saved.setdefault(vid,{}).update(patch);write_json(target,saved)
                else:
                    value.update(patch);write_json(voices_dir(HOME)/(vid+'.json'),value)
                return {'id':vid,'reference_revision':data['id']}
        return await asyncio.to_thread(rebuild)
    except HTTPException:raise
    except Exception:raise HTTPException(400,text('ui.local_voice.reference_error'))
    finally:
        for path in paths:path.unlink(missing_ok=True)

@app.post('/voices/{vid}/archive')
def archive_voice(vid:str):
    with voice_edit_lock:
        value=editable_profile(vid)
        if vid.startswith('library_'):
            target=HOME/'library-overrides.json'
            saved=read_json(target) if target.exists() else {}
            saved.setdefault(vid,{})['hidden']=True;write_json(target,saved)
        else:
            value['hidden']=True;write_json(voices_dir(HOME)/(vid+'.json'),value)
        return {'id':vid,'hidden':True}

def deleted_voices():
    """Voices a person removed. Recordings that only serve as a newer sample of another voice have no language."""
    return [v for v in profiles(True) if v.get('hidden') and (v['id'].startswith('library_') or v.get('language'))]

@app.get('/deleted-voices')
def read_deleted_voices():return localized_names(deleted_voices())

@app.post('/voices/{vid}/restore')
def restore_voice(vid:str):
    with voice_edit_lock:
        value=next((v for v in deleted_voices() if v['id']==vid),None)
        if not value:raise HTTPException(404,text('ui.local_voice.voice_missing'))
        if vid.startswith('library_'):
            target=HOME/'library-overrides.json';saved=read_json(target);saved[vid].pop('hidden');write_json(target,saved)
        else:
            target=voices_dir(HOME)/(vid+'.json');data=read_json(target);data.pop('hidden');write_json(target,data)
        return next(v for v in listed() if v['id']==vid)

@app.get('/processing')
def processing():return with_training_models(HOME,read_processing(HOME))

@app.get('/voice-sort.js')
def voice_sort_js():return FileResponse(ROOT/'ember_video/voice-sort.js')

@app.get('/voice-library.js')
def voice_library_js():return FileResponse(ROOT/'ember_video/voice-library.js')

def engine_preferences():
    path=HOME/'engine-control.json'
    return {'keep_warm':True,'allow_multiple':False,**(read_json(path) if path.exists() else {})}

def runtime_snapshot():
    cached=[]
    if engine.tts is not None:cached.append('chatterbox')
    for name,key in [('espeech_ru','espeech_worker'),('cosyvoice3','cosy_worker'),('qwen3_1_7b','qwen_worker')]:
        worker=getattr(engine,key,None)
        if worker and worker.process and worker.process.poll() is None:cached.append(name)
    return dict(pid=os.getpid(),cached_models=cached,updated_at=time.time())

def control_inference(model,preload=False,voice=None,language='he'):
    try:
        if model:
            engine.select_model(model)
            write_json(HOME/'engine-runtime.json',runtime_snapshot())
            if preload:engine.preload(model,HOME/'engine-preloads'/secrets.token_hex(12),voice,language)
        else:engine.clear_models()
    finally:write_json(HOME/'engine-runtime.json',runtime_snapshot())
    return runtime_snapshot()

engine_control_future=None
engine_control_action=None

@app.get('/engines/control')
def get_engine_control():
    import psutil
    path=HOME/'engine-runtime.json';runtime=read_json(path) if path.exists() else {}
    if not psutil.pid_exists(runtime.get('pid',0)):runtime={}
    pending=release_requested or (engine_control_future is not None and not engine_control_future.done())
    failed=engine_control_future is not None and engine_control_future.done() and (engine_control_future.cancelled() or engine_control_future.exception() is not None)
    state='failed' if failed else ('loading' if engine_control_action=='load' else 'pending') if pending else 'loaded' if runtime.get('cached_models') else 'unloaded'
    return dict(state=state,error_key='ui.local_voice.engine_load_failed' if failed else '',**engine_preferences(),default_model=read_processing(HOME).get('global',{}).get('model','chatterbox'),cached_models=runtime.get('cached_models',[]),busy=inference_active>0,pending=release_requested or (engine_control_future is not None and not engine_control_future.done()),models=models())

class EngineControl(BaseModel):
    action:Literal['load','select','release','configure']='configure'
    voice_id:str|None=Field(default=None,max_length=100)
    language:Literal['he','ru','en']='he'
    model:Literal['chatterbox','espeech_ru','cosyvoice3','qwen3_1_7b']|None=None
    keep_warm:bool|None=None
    allow_multiple:bool|None=None

@app.post('/engines/control')
def set_engine_control(body:EngineControl):
    global inference,engine_control_future,release_requested,engine_control_action
    recover_gpu_lease()
    if body.action in ('load','select'):
        if not body.model or not any(m['id']==body.model and m['available'] for m in models()):raise HTTPException(400,text('ui.local_voice.model_unavailable'))
        if body.voice_id and body.voice_id not in {v['id'] for v in profiles()}:raise HTTPException(400,text('ui.local_voice.error'))
        settings=read_processing(HOME).get('global',{})
        save_processing(HOME,'global',{**settings,'model':body.model})
    with inference_lock:
        if body.action!='configure':engine_control_action=body.action
        prefs=engine_preferences()
        prefs.update(body.model_dump(include={'keep_warm','allow_multiple'},exclude_none=True))
        write_json(HOME/'engine-control.json',prefs)
        if body.action=='release':
            release_requested=inference_active>0
            if not release_requested:retire_inference()
        elif body.action in ('select','load'):
            release_requested=False
            if body.action=='load' and inference is None:
                import multiprocessing
                inference=ProcessPoolExecutor(max_workers=1,mp_context=multiprocessing.get_context('spawn'))
            if inference is not None:engine_control_future=inference.submit(control_inference,body.model,body.action=='load',body.voice_id,'ru' if body.model=='espeech_ru' else body.language)
    return get_engine_control()

@app.get('/engine-control.js')
def engine_control_js():return FileResponse(ROOT/'ember_video/engine-control.js')

@app.get('/models')
def models():
    from ember_video.voice_models import inventory
    return inventory(HOME)

class ScriptPreview(BaseModel):
    text:str=Field(max_length=100000)
    settings:Processing

@app.post('/pronunciation/preview')
def pronunciation_preview(body:ScriptPreview):
    from ember_video.voice_script import apply as script
    from ember_video.voice_pronunciation import apply
    result=script(body.text,body.settings.voice_script)
    return {'text':apply(result,body.settings.pronunciations,body.settings.letter_rules)}

@app.post('/processing/restore-baseline')
def restore_processing_baseline():
    source=HOME/'presets'/'baseline-01-20261019'/'processing.json'
    if not source.is_file():raise HTTPException(404,text('ui.local_voice.error'))
    saved=json.loads(source.read_text(encoding='utf-8'))
    Processing(**saved.get('global',{}))
    for values in saved.get('voices',{}).values():Processing(**values)
    target=HOME/'processing.json';temporary=target.with_suffix('.tmp')
    temporary.write_text(json.dumps(saved),encoding='utf-8');temporary.replace(target)
    return saved

@app.post('/processing')
def update_processing(body:ProcessingUpdate):
    if body.scope!='global' and body.scope not in {v['id'] for v in profiles()}:raise HTTPException(400)
    if body.scope=='global' and body.settings is None:raise HTTPException(400)
    return with_training_models(HOME,save_processing(HOME,body.scope,body.settings.model_dump() if body.settings else None))

from ember_video.enhance_options import EnhanceOptions

class Job(Processing,EnhanceOptions):
    conversion_steps:int=Field(default=10,ge=1,le=128)
    speed_override: float|None=Field(default=None,ge=.7,le=1.5)
    cleanup_override: Literal['off','resemble']|None=None
    hebrew_profile: Literal['A','B']|None=None
    mode:Literal['tts','transcribe','convert','edit','enhance']='tts'
    use_saved:bool=True
    text:str=Field(default='',max_length=100000)
    language:Literal['he','ru','en']='he'
    voice:str=Field(default='general',max_length=100)
    quality:Literal['fast','quality','super_fast','ultra_fast']='fast'
    speed:float=Field(default=1,ge=.7,le=1.5)
    pitch:float=Field(default=0,ge=-6,le=6)
    expression:float=Field(default=.5,ge=0,le=1)
    pronunciations:dict[str,str]=Field(default_factory=dict,max_length=32)

    @field_validator('pronunciations')
    @classmethod
    def valid_pronunciations(cls,value):
        from ember_video.voice_pronunciation import validate
        return validate(value)

def write_status(folder,data):
    write_json(folder/'status.json',data)


def execute(folder,spec,runner=None):
    global last_work
    last_work=time.monotonic()
    state=dict(id=folder.name,status='running',stage='loading_runtime',started_at=time.time());write_status(folder,state)
    try:
        if (folder/'cancel.request').exists():raise RuntimeError('job_cancelled')
        result=(runner or run_inference)(spec,folder)
        state.update(read_json(folder/'status.json'))
        state.update(result,status='ready',stage='finishing',fraction=1,eta_seconds=0)
        if 'total' in state:state['completed']=state['total']
        if (folder/'cancel.request').exists():raise RuntimeError('job_cancelled')
        state['elapsed']=time.time()-state['started_at']
    except Exception as error:
        key='ui.local_voice.markup_error' if str(error)=='speech_markup_invalid' else 'ui.local_voice.failed'
        if str(error)=='russian_frontend_failed':key='ui.local_voice.russian_frontend_failed'
        if str(error) in ('enhance_unavailable','enhance_failed'):key='ui.local_voice.'+str(error)
        state.update(status='failed',elapsed=time.time()-state['started_at'],error=text(key),error_key=key,error_type=type(error).__name__)
        if (folder/'cancel.request').exists():
            state.update(status='cancelled',eta_seconds=None)
            for field in ('error','error_key','error_type'):state.pop(field,None)
            state.pop('audio',None)
            (folder/'output.wav').unlink(missing_ok=True)
    write_status(folder,state)
    last_work=time.monotonic()

def infer_cosy_batch(items,unused=None):
    from local_gpu_slot import acquire,release
    # One bounded batch owns the GPU. Other engines never share this lease.
    engine.batch_gpu=None
    try:
        for folder,spec in items:
            if (folder/'cancel.request').exists():
                execute(folder,spec,runner=infer);continue
            if engine.batch_gpu is None:
                def waiting():
                    if all((p/'cancel.request').exists() for p,_ in items):raise RuntimeError('job_cancelled')
                engine.batch_gpu=acquire(timeout=1800,check=waiting)
            execute(folder,spec,runner=infer)
    finally:
        try:
            worker=engine.cosy_worker
            if worker and worker.process and worker.process.poll() is None:
                # Park BEFORE returning the shared GPU lease to other services.
                worker.run(items[-1][0],lambda **kw:None,park_only=True)
        finally:
            release(engine.batch_gpu);engine.batch_gpu=None
            write_json(HOME/'engine-runtime.json',runtime_snapshot())

def execute_cosy_batch(items):
    try:run_inference(items,None,worker=infer_cosy_batch)
    except Exception as error:
        for folder,spec in items:
            state=read_json(folder/'status.json')
            if state.get('status') not in ('ready','failed','cancelled'):
                key='ui.local_voice.failed'
                state.update(status='cancelled' if (folder/'cancel.request').exists() else 'failed',error_key=key,error=text(key),error_type=type(error).__name__)
                write_status(folder,state)

def hebrew_reading_values(body):
    """Values of the requested Hebrew profile; B fills what an explicit request left out."""
    if body.mode!='tts' or body.language!='he' or (body.use_saved and not body.hebrew_profile):return {}
    from ember_video.voice_processing import hebrew_profile
    values=hebrew_profile(HOME,body.hebrew_profile or 'B')
    return values if body.use_saved else {k:v for k,v in values.items() if k not in body.model_fields_set}

def prepare_job(spec):
    body=Job.model_validate_json(spec)
    reading=hebrew_reading_values(body)
    if body.mode=='enhance':
        # Recording restoration never inherits voice identity, speed or pitch.
        body.use_saved=False
        body.cleanup='resemble'
        body.cleanup_override='resemble'
    from ember_video.voice_selection import select_voice
    from ember_video.voice_engine import PRESETS
    if body.mode in ('tts','convert') and body.voice not in PRESETS:
        try:body.voice=select_voice(body.voice,profiles(),None if body.mode=='convert' else body.language,None if body.use_saved or body.mode=='convert' else body.model)
        except ValueError:raise HTTPException(400,text('ui.local_voice.voice_missing'))
    from ember_video.voice_dialogue import plan
    try:turns=plan(body.model_dump(),profiles(),lambda vid:effective(HOME,vid,body.language)) if body.mode=='tts' else None
    except ValueError as error:raise HTTPException(400,text('ui.local_voice.'+str(error)))
    if body.use_saved:
        saved=effective(HOME,resolve_voice(body.voice,body.language),body.language)
        saved['pronunciations']={**saved['pronunciations'],**body.pronunciations}
        saved['letter_rules']={**saved['letter_rules'],**body.letter_rules}
        body=Job(**{**body.model_dump(),**saved})
    if reading and body.model=='chatterbox':body=Job(**{**body.model_dump(),**reading})
    if body.hebrew_profile:
        for turn in turns or []:
            if turn.get('model')=='chatterbox':turn.update(reading)
    if body.speed_override is not None:body.speed=body.speed_override
    if body.cleanup_override is not None:body.cleanup=body.cleanup_override
    if body.cleanup=='resemble' and body.mode!='transcribe':
        from ember_video.voice_enhance import available
        if not available():raise HTTPException(400,text('ui.local_voice.enhance_unavailable'))
    if body.mode=='tts' and not body.text.strip():raise HTTPException(400,text('ui.local_voice.empty'))
    if body.mode=='tts':
        from ember_video.voice_models import validate
        from ember_video.voice_engine import reference
        try:
            for turn in turns or [body.model_dump()]:validate(turn,HOME,reference(resolve_voice(turn['voice'],turn['language'])))
        except ValueError as error:raise HTTPException(400,text('ui.local_voice.'+str(error)))
        from scripts.speech_director import render_plan
        from ember_video.voice_engine import chunks
        from ember_video.voice_script import prepare
        try:
            for turn in turns or [body.model_dump()]:
                if turn.get('model')=='cosyvoice3':
                    from ember_video.voice_cosy_control import render_plan as cosy_plan
                    cosy_plan(prepare(turn))
                else:render_plan(prepare(turn), chunks)
        except ValueError as error:
            key='ui.local_voice.markup_error' if str(error)=='speech_markup_invalid' else 'ui.local_voice.text_invalid'
            raise HTTPException(400,text(key))
    return body,turns

@app.post('/jobs')
async def submit(spec:str=Form(...),file:UploadFile|None=File(None)):
    pending=0
    for status in (HOME/'jobs').glob('*/status.json'):
        if read_json(status).get('status') in ('queued','running'):pending+=1
    if pending>=16:raise HTTPException(429,text('ui.local_voice.busy'))
    body,turns=prepare_job(spec)
    if body.mode!='tts' and file is None:raise HTTPException(400,text('ui.local_voice.empty'))
    folder=HOME/'jobs'/secrets.token_hex(12);folder.mkdir(parents=True)
    if file:await save_upload(file,folder/'input')
    write_status(folder,dict(id=folder.name,status='queued'))
    (folder/'spec.json').write_text(body.model_dump_json(),encoding='utf-8')
    if turns:(folder/'dialogue.json').write_text(json.dumps(turns,ensure_ascii=False),encoding='utf-8')
    pool.submit(execute,folder,body.model_dump());return dict(id=folder.name)

class AudioBatch(BaseModel):
    request_id:str=Field(min_length=8,max_length=100,pattern=r'^[a-zA-Z0-9_-]+$')
    items:list[dict]=Field(min_length=1,max_length=8)

@app.post('/jobs/batch')
async def submit_batch(body:AudioBatch):
    import hashlib
    fingerprint=hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    receipt=HOME/'batches'/(body.request_id+'.json')
    if receipt.exists():
        result=read_json(receipt)
        if result['fingerprint']!=fingerprint:raise HTTPException(409,text('ui.local_voice.error'))
        return result
    prepared=[prepare_job(json.dumps(item)) for item in body.items]
    if any(job.mode!='tts' for job,turns in prepared):raise HTTPException(400,text('ui.local_voice.error'))
    pending=sum(read_json(p).get('status') in ('queued','running') for p in (HOME/'jobs').glob('*/status.json'))
    if pending+len(prepared)>16:raise HTTPException(429,text('ui.local_voice.busy'))
    jobs=[]
    for i,(job,turns) in enumerate(prepared):
        ident=hashlib.sha256((body.request_id+':'+str(i)).encode()).hexdigest()[:24]
        folder=HOME/'jobs'/ident;folder.mkdir(parents=True,exist_ok=True)
        write_json(folder/'spec.json',job.model_dump())
        if turns:write_json(folder/'dialogue.json',turns)
        write_status(folder,dict(id=ident,status='queued',batch_id=body.request_id))
        jobs.append(dict(id=ident))
    result=dict(fingerprint=fingerprint,items=jobs)
    receipt.parent.mkdir(parents=True,exist_ok=True);write_json(receipt,result)
    if all(job.model=='cosyvoice3' and job.cleanup=='off' and not turns for job,turns in prepared):
        pool.submit(execute_cosy_batch,[(HOME/'jobs'/item['id'],job.model_dump()) for item,(job,turns) in zip(jobs,prepared)])
    else:
        for item,(job,turns) in zip(jobs,prepared):pool.submit(execute,HOME/'jobs'/item['id'],job.model_dump())
    return result

@app.get('/jobs')
def job_history():
    result=[]
    for path in sorted((HOME/'jobs').glob('*/status.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:100]:
        try:
            data=read_json(path)
            if data.get('status')=='ready' and (path.parent/'output.wav').exists():
                spec_path=path.parent/'spec.json'
                spec=json.loads(spec_path.read_text(encoding='utf-8')) if spec_path.exists() else {}
                import re
                name=re.sub(r'\[[^\]]*\]','',spec.get('text','')).strip()[:80]
                result.append(dict(id=path.parent.name,name=name,elapsed=data.get('elapsed'),duration=data.get('duration')))
        except (OSError,ValueError):continue
    return result

@app.post('/jobs/{jid}/edit')
def edit_recording(jid:str,body:Processing):
    import shutil
    source=job_folder(jid)/'output.wav'
    if not source.exists():raise HTTPException(404)
    folder=HOME/'jobs'/secrets.token_hex(12);folder.mkdir(parents=True)
    shutil.copyfile(source,folder/'input')
    spec=Job(mode='edit',use_saved=False,**body.model_dump()).model_dump()
    (folder/'spec.json').write_text(json.dumps(spec),encoding='utf-8')
    write_status(folder,dict(id=folder.name,status='queued',source_job=jid))
    pool.submit(execute,folder,spec);return dict(id=folder.name)

def job_folder(jid):
    import re
    if not re.fullmatch('[a-f0-9]{24}',jid):raise HTTPException(404)
    path=HOME/'jobs'/jid
    if not path.is_dir():raise HTTPException(404)
    return path

@app.post('/jobs/{jid}/cancel')
def cancel_job(jid:str):
    folder=job_folder(jid)
    state=read_json(folder/'status.json')
    if state['status'] in ('queued','running'):
        (folder/'cancel.request').touch()
        return dict(id=jid,status='cancelling')
    return state

@app.get('/jobs/{jid}')
def job(jid:str):
    folder=job_folder(jid)
    state=read_json(folder/'status.json')
    if state.get('status') in ('queued','running') and (folder/'cancel.request').exists():state['status']='cancelling'
    if state.get('status')=='failed':
        key=state.get('error_key','ui.local_voice.failed')
        # Diagnose older failed jobs without rewriting their original records.
        if 'error_key' not in state and (folder/'spec.json').exists():
            from scripts.speech_director import parse
            spec=json.loads((folder/'spec.json').read_text(encoding='utf-8'))
            if spec.get('mode')=='tts':
                try:parse(spec['text'])
                except ValueError:key='ui.local_voice.markup_error'
        state['error_key']=key
        state['error']=text(key)
    return state
@app.get('/jobs/{jid}/audio')
def audio(jid:str):return FileResponse(job_folder(jid)/'output.wav',media_type='audio/wav',filename=jid+'.wav')

@app.get('/jobs/{jid}/original')
def original_audio(jid:str):
    path=job_folder(jid)/'original.wav'
    if not path.exists():raise HTTPException(404,text('ui.local_voice.empty'))
    return FileResponse(path,media_type='audio/wav',filename=jid+'-original.wav')

def bridge_config():
    cfg=json.loads(Path(os.getenv('EMBER_WORKER_CONFIG',ROOT/'.tools/deploy/reconstruction-worker.json')).read_text())
    if 'key_dpapi' in cfg:
        cfg['key']=subprocess.check_output([powershell_executable(),'-NoProfile','-Command','$s=ConvertTo-SecureString ([Console]::In.ReadToEnd());$p=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($s);try{[Console]::Write([Runtime.InteropServices.Marshal]::PtrToStringBSTR($p))}finally{[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p)}'],input=cfg['key_dpapi'],text=True).strip()
    return cfg

def remote_request(method,path,**kwargs):
    import requests
    cfg=bridge_config()
    with requests.Session() as session:
        session.trust_env=False
        r=session.request(method,cfg['server'].rstrip('/')+'/worker/speech'+path,headers={'Authorization':'Bearer '+cfg['key']},timeout=(15,180),allow_redirects=False,**kwargs)
        r.raise_for_status();return r.json()

@app.get('/campaigns')
def campaigns():
    import re
    values=remote_request('GET','/campaigns')
    for value in values:value['name']=re.sub(r'⟦i18n:([a-zA-Z0-9_.-]+)⟧',lambda m:CATALOG.get(m[1],m[0]),value['name'])
    return values

class ImportAudio(BaseModel):
    campaign_id:str=Field(pattern=r'^[a-zA-Z0-9_-]{1,100}$')

@app.post('/jobs/{jid}/import')
def import_audio(jid:str,body:ImportAudio):
    path=job_folder(jid)/'output.wav'
    if not path.is_file():raise HTTPException(404)
    return remote_request('POST','/import/'+body.campaign_id,data=path.read_bytes())

@app.get('/services')
def services():
    from local_services import status
    return {k:v for k,v in status().items() if k in ('voice_service','video_gateway','video_relay')}
@app.post('/services/{name}/{action}')
def service(name:str,action:str):
    from local_services import control
    if name not in ('video_gateway','video_relay'):raise HTTPException(403)
    try:return control(name,action)
    except ValueError:raise HTTPException(409,text('ui.local_voice.busy'))

def main():
    import uvicorn
    for path in (HOME/'jobs').glob('*/status.json'):
        state=read_json(path)
        if state.get('status') in ('queued','running'):
            state.update(status='failed',error=text('ui.local_voice.interrupted'));write_status(path.parent,state)
    threading.Thread(target=release_idle,daemon=True).start()

    uvicorn.run(app,host='127.0.0.1',port=8890,access_log=False)

if __name__=='__main__':main()
