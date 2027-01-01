"""Image and video engines behind one interface: local sd-cli, the LTX worker and connected servers.

Model IDs come from visual_models.json, from the two engines setup installed before the catalog
existed, or from a server the person connected on the engines page ("http:<id>").
"""
import base64,ctypes,json,os,re,subprocess,threading,time,uuid
import urllib.error,urllib.parse,urllib.request
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from .config import HOME,ROOT,t
from .voice_job_io import read_json,write_json
from . import library_paths,visual_download

router=APIRouter(prefix='/visual-engines')
CATALOG=visual_download.catalog()
# A model marked untested in the catalog stays out of every list.
MODELS={k:v for k,v in CATALOG['models'].items() if not v.get('untested')}
TOOLS=(ROOT/'.tools/voice').resolve().parent
OWN=TOOLS/'visual'
SETTINGS=HOME/'visual-engines.json'
# Kept apart from the settings, so no page, tool or log can return a key by accident.
KEYS=HOME/'visual-engine-keys.json'
LEGACY={
    'z-image-turbo-q5':dict(kind='image',name='Z-Image Turbo Q5',license='apache-2.0',min_vram_mb=6000,estimate=True),
    'ltx-2b':dict(kind='video',name='LTX-Video 2B',license='LTX-Video Open Weights',min_vram_mb=7000,estimate=True),
}
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)
lock=threading.RLock()

class EngineError(RuntimeError):
    """key is a locale key that is safe to show."""
    def __init__(self,key,**values):super().__init__(key);self.key=key;self.values=values
    def text(self):
        text=t(self.key)
        for name,value in self.values.items():text=text.replace('{'+name+'}',str(value))
        return text

# Settings ---------------------------------------------------------------------------------------
def settings():
    try:data=read_json(SETTINGS)
    except (OSError,ValueError):data={}
    if not isinstance(data,dict):data={}
    return dict(folder=str(data.get('folder') or ''),image=str(data.get('image') or ''),video=str(data.get('video') or ''),
                cards={k:v for k,v in (data.get('cards') or {}).items() if isinstance(v,str)},
                connections=[c for c in data.get('connections') or [] if isinstance(c,dict) and c.get('id')])

def save(data):
    SETTINGS.parent.mkdir(parents=True,exist_ok=True);write_json(SETTINGS,data)

def _keys():
    try:data=read_json(KEYS);return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}

# Finding files ----------------------------------------------------------------------------------
def roots():
    """Folders that may hold models\\<id> and engines\\: the chosen one, the common one, the installed one."""
    common=''
    try:common=library_paths.read(TOOLS/'voice').get('engines') or ''
    except (OSError,ValueError):pass
    return list(dict.fromkeys([*visual_download.search_roots(settings()['folder'],common),OWN]))

def write_root():
    """Where the Download button writes: the chosen folder, an existing visual folder, or the installation."""
    chosen=settings()['folder']
    if chosen:
        base=Path(chosen);return base.parent if base.name.lower()=='models' else base
    return next((r for r in roots() if r!=OWN and r.name.lower()=='visual' and r.is_dir()),OWN)

def model_folder(model_id):
    return visual_download.located(model_id,roots())

def program():
    return next((p for p in map(visual_download.program,roots()) if p),None)

def legacy_installed(model_id):
    from . import image_video,text_image
    if model_id=='ltx-2b':return (image_video.RUNTIME/'installed.json').is_file()
    try:
        config=read_json(text_image.RUNTIME/'installed.json')
        names=('z_image_turbo-Q5_0.gguf','Qwen3-4B-Instruct-2507-Q4_K_M.gguf','ae.safetensors')
        return Path(config['executable']).is_file() and all((text_image.RUNTIME/n).is_file() for n in names)
    except (OSError,ValueError,KeyError):return False

def connection(model_id):
    return next((c for c in settings()['connections'] if model_id=='http:'+c['id']),None)

def kind_of(model_id):
    if model_id in MODELS:return MODELS[model_id]['kind']
    if model_id in LEGACY:return LEGACY[model_id]['kind']
    return 'image' if connection(model_id) else None

def installed(model_id):
    if model_id in MODELS:return bool(model_folder(model_id) and program())
    if model_id in LEGACY:return legacy_installed(model_id)
    return connection(model_id) is not None

def resolve(kind,model_id=''):
    """The model for one job: the requested one, the saved default, an older installation, then any installed one."""
    if model_id:
        if kind_of(model_id)!=kind:raise EngineError('visual_unknown_model')
        if not installed(model_id):raise EngineError('visual_not_installed')
        return model_id
    saved=settings()[kind]
    if saved and kind_of(saved)==kind and installed(saved):return saved
    order=[m for m in LEGACY if LEGACY[m]['kind']==kind]+[m for m in MODELS if MODELS[m]['kind']==kind]
    found=next((m for m in order if installed(m)),None)
    if not found:raise EngineError('t2i_not_installed' if kind=='image' else 'i2v_not_installed')
    return found

# Graphics cards ---------------------------------------------------------------------------------
_cards=(0.0,[])
def cards(fresh=False):
    global _cards
    if not fresh and time.monotonic()-_cards[0]<4:return _cards[1]
    rows=[]
    try:
        found=subprocess.run(['nvidia-smi','--query-gpu=uuid,name,memory.total,memory.free','--format=csv,noheader,nounits'],
                             capture_output=True,text=True,timeout=15,check=True,creationflags=NO_WINDOW).stdout
        for line in found.splitlines():
            ident,name,total,free=[x.strip() for x in line.split(',')]
            if re.fullmatch(r'GPU-[0-9a-fA-F-]{8,64}',ident):rows.append(dict(uuid=ident,name=name,total_mb=int(total),free_mb=int(free)))
    except (OSError,ValueError,subprocess.SubprocessError):pass
    _cards=(time.monotonic(),rows);return rows

_voice=None
def voice_card():
    """UUID of cuda:0 for the voice engines. Asked from the driver, without loading PyTorch."""
    global _voice
    if _voice is None:
        _voice=''
        try:
            cuda=ctypes.WinDLL('nvcuda.dll') if os.name=='nt' else ctypes.CDLL('libcuda.so.1')
            device=ctypes.c_int();raw=(ctypes.c_ubyte*16)()
            ask=getattr(cuda,'cuDeviceGetUuid_v2',cuda.cuDeviceGetUuid)
            if not cuda.cuInit(0) and not cuda.cuDeviceGet(ctypes.byref(device),0) and not ask(ctypes.byref(raw),device):
                _voice='GPU-'+str(uuid.UUID(bytes=bytes(raw)))
        except (OSError,AttributeError):pass
    return _voice

def minimum(model_id):return (MODELS.get(model_id) or LEGACY.get(model_id) or {}).get('min_vram_mb',0)

def choose_card(model_id,rows=None):
    """The chosen card, or the one with most free memory. A card that is only busy may still be returned."""
    rows=cards() if rows is None else rows;need=minimum(model_id)
    if not rows:raise EngineError('visual_no_card')
    wanted=settings()['cards'].get(model_id)
    if wanted:
        row=next((c for c in rows if c['uuid']==wanted),None)
        if not row:raise EngineError('visual_card_missing')
        if row['total_mb']<need:raise EngineError('visual_card_small')
        return row
    fitting=[c for c in rows if c['total_mb']>=need]
    if not fitting:raise EngineError('visual_card_small')
    # When every card is busy, wait for the largest one: Ember's own jobs free it when they end.
    return max(fitting,key=lambda c:(c['free_mb']>=need,c['free_mb'] if c['free_mb']>=need else c['total_mb']))

def lease_path(card):
    """One lease per card. The card of the voice engines, or an unknown one, keeps the existing shared lease."""
    from scripts.local_gpu_slot import LOCK
    return LOCK if not voice_card() or card['uuid'].lower()==voice_card().lower() else LOCK.with_name('gpu-'+card['uuid'].lower()+'.lock')

def wait_for_memory(model_id,card,check,seconds=60):
    """Speech frees its memory soon after its lease. Any other program keeps what it uses: refuse, never stop it."""
    until=time.monotonic()+seconds
    while True:
        check();row=next((c for c in cards(True) if c['uuid']==card['uuid']),None)
        if not row:raise EngineError('visual_card_missing')
        if row['free_mb']>=minimum(model_id):return row['free_mb']
        if time.monotonic()>until:raise EngineError('visual_card_busy')
        time.sleep(2)

def child_env(card,**extra):
    return dict(os.environ,CUDA_VISIBLE_DEVICES=card['uuid'],EMBER_GPU_LEASE=lease_path(card).name,**extra)

def legacy_env(model_id):
    """Environment and lease for the two older engines. Without a choice they keep the card they always used."""
    wanted=settings()['cards'].get(model_id);rows=cards() if wanted else []
    card=next((c for c in rows if c['uuid']==wanted),None)
    if wanted and not card:raise EngineError('visual_card_missing')
    return (child_env(card),lease_path(card)) if card else (os.environ.copy(),None)

# Local sd-cli -----------------------------------------------------------------------------------
def plain_prompt(text):
    """Angle brackets are the only way to write a LoRA tag; control characters have no use in a prompt."""
    return re.sub(r'\s+',' ',re.sub(r'[<>\x00-\x1f]',' ',text)).strip().lstrip('-').strip()

def size_of(model_id,quality,orientation):
    sizes=MODELS[model_id]['sizes']
    if quality not in sizes or orientation not in sizes[quality]:raise EngineError('visual_size_unsupported')
    return tuple(sizes[quality][orientation])

def sdcpp_command(model_id,spec,output,source=None,free_mb=None):
    model=MODELS[model_id];folder=model_folder(model_id);exe=program()
    if not folder or not exe:raise EngineError('visual_not_installed')
    prompt=plain_prompt(spec['prompt'])
    if not prompt:raise EngineError('invalid')
    width,height=size_of(model_id,spec['quality'],spec['orientation']);args=[str(exe)]
    for entry in model['files']:
        if entry['role']!='lora':args+=['--'+entry['role'],str(folder/entry['path'])]
    # The values were checked when the job was created; older jobs have none and use the recommended ones.
    value={**model['recommended'],**(spec.get('values') or {})};strength=value.get('lora',0)
    tags=''.join(' <lora:'+('|high_noise|' if l.get('stage')=='high' else '')+l['name']+':'+format(l['strength']*strength,'g')+'>' for l in model.get('loras',[]) if strength)
    if tags:args+=['--lora-model-dir',str(folder/'loras')]
    steps=int(value['steps'])
    # Wan has two models, one for the rough and one for the fine half of the steps.
    args+=['--steps',str(steps//2),'--high-noise-steps',str(steps-steps//2)] if model['kind']=='video' else ['--steps',str(steps)]
    args+=['--cfg-scale',format(value['cfg'],'g'),'--sampling-method',value['sampler']]
    if 'flow_shift' in value:args+=['--flow-shift',format(value['flow_shift'],'g')]
    args+=['-p',prompt+tags,'-W',str(width),'-H',str(height),'--seed',str(int(spec['seed'])),*model['arguments'],'-o',str(output)]
    if free_mb and free_mb<model.get('full_vram_mb',0):
        # Weights that do not fit wait in RAM. The driver needs about 0.4 GB beside this budget.
        args+=['--max-vram',format((free_mb-500)//102.4/10,'.1f')]
    if model['kind']=='video':
        if spec['frames'] not in model['frames']:raise EngineError('visual_frames_unsupported')
        args+=['-M','vid_gen','-i',str(source),'--video-frames',str(int(spec['frames'])),'--fps',str(model['fps'])]
    return args

STEP=re.compile(rb'\|\s*(\d+)/(\d+)\s+-\s+[\d.]+\s*(?:s/it|it/s)')
def progress(log,total):
    """Finished sampling steps. Wan samples in two parts, and each part counts from the start."""
    try:raw=Path(log).read_bytes()
    except OSError:return 0
    done=before=last=0
    for step,size in STEP.findall(raw):
        step,size=int(step),int(size)
        if size>total:continue
        if step<last:before+=last
        last=step;done=before+last
    return min(done,total)

def run_sdcpp(model_id,spec,folder,output,check,update,source=None):
    """Run one job on its card. check() raises to cancel; update(**row) stores progress."""
    from scripts.local_gpu_slot import acquire,release
    card=choose_card(model_id);lease=acquire(timeout=900,check=check,lock=lease_path(card));process=None
    try:
        free=wait_for_memory(model_id,card,check)
        command=sdcpp_command(model_id,spec,output,source,free);steps=int((spec.get('values') or {}).get('steps') or MODELS[model_id]['recommended']['steps']);log=Path(folder)/'worker.log'
        update(card=card['name'],total=steps,completed=0,stage='generating');started=time.monotonic();done=0
        with log.open('wb') as stream:
            process=subprocess.Popen(command,cwd=folder,stdin=subprocess.DEVNULL,stdout=stream,stderr=stream,env=child_env(card),creationflags=NO_WINDOW)
            import psutil
            update(worker_pid=process.pid,worker_created=psutil.Process(process.pid).create_time(),worker_command=command)
            while process.poll() is None:
                check()
                if time.monotonic()-started>MODELS[model_id].get('timeout',3600):raise EngineError('visual_timeout')
                now=progress(log,steps)
                if now!=done:done=now;update(completed=done)
                time.sleep(.5)
        if process.returncode or not Path(output).is_file():
            tail=log.read_bytes()[-20000:].lower()
            raise EngineError('visual_out_of_memory' if b'out of memory' in tail or b'failed to allocate' in tail else 'visual_failed')
        return dict(card=card['name'],elapsed=round(time.monotonic()-started,1))
    finally:
        try:
            if process and process.poll() is None:
                process.terminate()
                try:process.wait(timeout=30)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
        finally:release(lease)

# Connected servers ------------------------------------------------------------------------------
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None
_open=urllib.request.build_opener(_NoRedirect).open
LIMIT=80*1024*1024

def clean_address(value):
    value=value.strip().rstrip('/');parts=urllib.parse.urlsplit(value)
    if parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or re.search(r'[\s\x00-\x1f]',value):
        raise EngineError('visual_address_invalid')
    # People paste the full endpoint as often as the address.
    return re.sub(r'(/v1)?/(images/generations|models)$|/sdapi/v1(/.*)?$|/v1$','',value)

def _request(row,path,body=None,timeout=900):
    headers={'Accept':'application/json','User-Agent':'EmberVideo'};key=_keys().get(row['id'])
    if key:headers['Authorization']='Bearer '+key
    data=None
    if body is not None:data=json.dumps(body).encode();headers['Content-Type']='application/json'
    try:
        with _open(urllib.request.Request(row['address']+path,data=data,headers=headers),timeout=timeout) as r:
            raw=r.read(LIMIT+1)
    except urllib.error.HTTPError as error:raise EngineError('visual_connection_denied' if error.code in (401,403) else 'visual_connection_failed')
    except (OSError,ValueError):raise EngineError('visual_connection_failed')
    if len(raw)>LIMIT:raise EngineError('visual_connection_failed')
    return raw

def _json(raw):
    try:return json.loads(raw)
    except ValueError:raise EngineError('visual_connection_failed')

def check_connection(row):
    """Lists models only; it never starts a generation."""
    rows=_json(_request(row,'/v1/models' if row['api']=='openai' else '/sdapi/v1/sd-models',timeout=10))
    rows=rows.get('data',[]) if isinstance(rows,dict) else rows
    if not isinstance(rows,list):raise EngineError('visual_connection_failed')
    return [str(x.get('id') or x.get('title') or x.get('model_name') or '')[:200] for x in rows if isinstance(x,dict)][:100]

HTTP_SIZES={'fast':{'square':(768,768),'portrait':(576,1024),'landscape':(1024,576)},'quality':{'square':(1024,1024),'portrait':(768,1344),'landscape':(1344,768)}}
def run_http(model_id,spec,output,check,update):
    row=connection(model_id)
    if not row:raise EngineError('visual_unknown_model')
    check();update(stage='generating');started=time.monotonic()
    width,height=HTTP_SIZES[spec['quality']][spec['orientation']];prompt=plain_prompt(spec['prompt'])
    if row['api']=='openai':
        body=dict(prompt=prompt,n=1,size=f'{width}x{height}',response_format='b64_json')
        if row.get('model'):body['model']=row['model']
        answer=_json(_request(row,'/v1/images/generations',body))
        item=(answer.get('data') or [{}])[0] if isinstance(answer,dict) else {}
        encoded=item.get('b64_json') if isinstance(item,dict) else None
    else:
        body=dict(prompt=prompt,width=width,height=height,seed=spec['seed'],batch_size=1)
        if row.get('model'):body['override_settings']={'sd_model_checkpoint':row['model']}
        answer=_json(_request(row,'/sdapi/v1/txt2img',body))
        encoded=(answer.get('images') or [None])[0] if isinstance(answer,dict) else None
    try:raw=base64.b64decode(str(encoded).split(',',1)[-1],validate=True) if encoded else b''
    except ValueError:raw=b''
    if not raw:raise EngineError('visual_connection_failed')
    check();Path(output).write_bytes(raw)
    return dict(card=row['name'],elapsed=round(time.monotonic()-started,1))

# Public descriptions ----------------------------------------------------------------------------
def describe(model_id,rows=None):
    """One model for pages and tools. Folders appear only on the local settings page."""
    if model_id in MODELS:
        m=MODELS[model_id];extra=dict(sizes=m['sizes'],frames=m.get('frames',[]),fps=m.get('fps'),speed=t('visual_speed_'+model_id),about=t('visual_about_'+model_id),
                                      download_bytes=sum(f['size'] for f in m['files']))
    elif model_id=='ltx-2b':
        from .image_video import OUTPUT_SIZES
        m=LEGACY[model_id];extra=dict(sizes=OUTPUT_SIZES,frames=[25,49,73,97],fps=24,speed='',about=t('visual_about_ltx-2b'),download_bytes=0)
    elif model_id in LEGACY:
        m=LEGACY[model_id];extra=dict(sizes=HTTP_SIZES,frames=[],fps=None,speed='',about=t('visual_about_z-image-turbo-q5'),download_bytes=0)
    else:
        row=connection(model_id);m=dict(kind='image',name=row['name'],license='',min_vram_mb=0)
        extra=dict(sizes=HTTP_SIZES,frames=[],fps=None,speed='',about=t('visual_about_http'),download_bytes=0)
    ready=installed(model_id);card='';problem='';uuid_=settings()['cards'].get(model_id,'')
    if not model_id.startswith('http:'):
        try:
            if model_id in LEGACY and not uuid_:card=next((c['name'] for c in rows or cards() if c['uuid'].lower()==voice_card().lower()),'')
            else:card=choose_card(model_id,rows)['name']
        except EngineError as error:problem=t(error.key)
    return dict(id=model_id,kind=m['kind'],name=m['name'],license=m['license'],min_vram_mb=m['min_vram_mb'],estimate=bool(m.get('estimate')),
                installed=ready,card=card,card_choice=uuid_,card_problem=problem,**extra)

def listing(kind=None):
    rows=cards();ids=list(MODELS)+[m for m in LEGACY if legacy_installed(m)]+['http:'+c['id'] for c in settings()['connections']]
    return [describe(m,rows) for m in ids if kind in (None,kind_of(m))]

def defaults():
    result={}
    for kind in ('image','video'):
        try:result[kind]=resolve(kind)
        except EngineError:result[kind]=''
    return result

# Downloads --------------------------------------------------------------------------------------
_jobs={}
def _download(model_id,root):
    row=_jobs[model_id]
    def check():
        if row['cancel']:raise InterruptedError()
    def step(name,done,total):row.update(file=name,done=row['base'].get(name,0)+done)
    try:
        # Progress is counted over the whole model, so the bar does not jump back with each file.
        total=0
        for entry,rel in visual_download.files(model_id):
            row['base'][entry['name']]=total;total+=entry['size']
        row['total']=total
        visual_download.install(model_id,root,[r for r in roots() if r!=root],step,check)
        row.update(status='ready',done=total)
    except InterruptedError:row['status']='paused'
    except visual_download.DownloadError as error:row.update(status='failed',error_key=error.key)
    except OSError as error:row.update(status='failed',error_key='visual_no_space' if error.errno==28 else 'visual_download_failed')

def download_state(model_id):
    row=_jobs.get(model_id)
    if not row:return None
    result={k:row.get(k) for k in ('status','file','done','total')}
    if row.get('error_key'):result['error']=t(row['error_key'])
    return result

def _error(error,code=409):return HTTPException(code,error.text())

class Defaults(BaseModel):
    model_config=ConfigDict(extra='forbid')
    image:str|None=Field(default=None,max_length=80)
    video:str|None=Field(default=None,max_length=80)
    model:str=Field(default='',max_length=80)
    card:str|None=Field(default=None,max_length=80)

class Folder(BaseModel):
    model_config=ConfigDict(extra='forbid')
    folder:str=Field(default='',max_length=1000)

class Connection(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    id:str=Field(default='',pattern=r'^([a-f0-9]{12})?$')
    name:str=Field(min_length=1,max_length=80)
    address:str=Field(min_length=8,max_length=500)
    api:Literal['openai','sdapi']='openai'
    model:str=Field(default='',max_length=200)
    key:str=Field(default='',max_length=500)
    keep_key:bool=False

@router.get('/models')
def models():
    from .visual_profiles import public
    rows=listing()
    for row in rows:
        details=public(row['id']);row.update(settings=details['settings'],profiles=details['profiles'],tips=details['tips'])
    return dict(models=rows,defaults=defaults())

@router.get('/status')
def status():
    """For the local settings page only: it shows folders and addresses."""
    data=settings();saved=_keys();root=write_root();rows=listing();ready=program()
    for row in rows:
        m=row['id'];row['download']=download_state(m)
        if m in MODELS:
            row['folder']=str(model_folder(m) or '');row['missing_bytes']=0 if row['installed'] else visual_download.required_bytes(root,m,lambda rel:bool(ready) and rel.startswith('engines/'))
    return dict(folder=data['folder'],download_folder=str(root),free_bytes=visual_download.free_bytes(root),cards=cards(),models=rows,
                defaults=defaults(),chosen=dict(image=data['image'],video=data['video']),
                connections=[dict({k:c.get(k,'') for k in ('id','name','address','api','model')},has_key=c['id'] in saved) for c in data['connections']])

@router.post('/defaults')
def set_defaults(body:Defaults):
    with lock:
        data=settings()
        for kind in ('image','video'):
            value=getattr(body,kind)
            if value is None:continue
            if value and kind_of(value)!=kind:raise HTTPException(400,t('visual_unknown_model'))
            data[kind]=value
        if body.card is not None:
            if kind_of(body.model) is None or body.model.startswith('http:'):raise HTTPException(400,t('visual_unknown_model'))
            if not body.card:data['cards'].pop(body.model,None)
            else:
                row=next((c for c in cards(True) if c['uuid']==body.card),None)
                if not row:raise HTTPException(400,t('visual_card_missing'))
                if row['total_mb']<minimum(body.model):raise HTTPException(409,t('visual_card_small'))
                data['cards'][body.model]=body.card
        save(data)
    return models()

@router.post('/folder')
def set_folder(body:Folder):
    value=body.folder.strip().strip('"')
    if value:
        path=Path(value)
        if not path.is_absolute() or value.startswith(('\\\\','//')):raise HTTPException(400,t('library_path_invalid'))
        if not path.is_dir():raise HTTPException(400,t('library_path_missing'))
        value=os.path.abspath(path)
    with lock:data=settings();data['folder']=value;save(data)
    return status()

@router.post('/download/{model_id}')
def download(model_id:str):
    if model_id not in MODELS:raise HTTPException(404,t('visual_unknown_model'))
    with lock:
        if any(row['status']=='running' for row in _jobs.values()):raise HTTPException(409,t('visual_download_busy'))
        root=write_root();ready=program();need=visual_download.required_bytes(root,model_id,lambda rel:bool(ready) and rel.startswith('engines/'))
        if visual_download.free_bytes(root)<need+visual_download.RESERVE:raise HTTPException(409,t('visual_no_space'))
        _jobs[model_id]=dict(status='running',file='',done=0,total=0,base={},cancel=False)
        threading.Thread(target=_download,args=(model_id,root),daemon=True,name='visual-download').start()
    return download_state(model_id)

@router.post('/download/{model_id}/pause')
def pause(model_id:str):
    if model_id not in _jobs:raise HTTPException(404,t('missing'))
    _jobs[model_id]['cancel']=True
    return download_state(model_id)

@router.post('/connections')
def save_connection(body:Connection):
    try:address=clean_address(body.address)
    except EngineError as error:raise _error(error,400)
    with lock:
        data=settings();ident=body.id or uuid.uuid4().hex[:12];old=next((c for c in data['connections'] if c['id']==ident),None)
        if body.id and not old:raise HTTPException(404,t('missing'))
        row=dict(id=ident,name=body.name,address=address,api=body.api,model=body.model)
        keys=_keys();before=dict(keys)
        # A saved key belongs to its address: it is never sent to a new one.
        if body.key:keys[ident]=body.key
        elif not body.keep_key or old and old['address']!=address:keys.pop(ident,None)
        if keys!=before:KEYS.parent.mkdir(parents=True,exist_ok=True);write_json(KEYS,keys)
        data['connections']=[row if c['id']==ident else c for c in data['connections']]+([] if old else [row]);save(data)
    return dict(id=ident)

@router.post('/connections/{ident}/check')
def test_connection(ident:str):
    row=connection('http:'+ident)
    if not row:raise HTTPException(404,t('missing'))
    try:return dict(ok=True,models=check_connection(row))
    except EngineError as error:raise _error(error,502)

@router.post('/connections/{ident}/remove')
def remove_connection(ident:str):
    with lock:
        data=settings();data['connections']=[c for c in data['connections'] if c['id']!=ident]
        if data['image']=='http:'+ident:data['image']=''
        save(data);keys=_keys()
        if keys.pop(ident,None) is not None:write_json(KEYS,keys)
    return status()

@router.get('')
def page():return FileResponse(ROOT/'ember_video/visual-engines.html')
@router.get('/app.js')
def script():return FileResponse(ROOT/'ember_video/visual-engines.js')
