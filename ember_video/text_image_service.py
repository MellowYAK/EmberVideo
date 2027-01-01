"""Explicitly managed loopback service; CLI processes free VRAM after each job."""
import sys,os,time,uuid,json,subprocess,threading,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from ember_video import text_image as ti,media,projects
from ember_video.config import t
from ember_video.i18n import locale_boundary
from ember_video.voice_job_io import read_json,write_json
from local_gpu_slot import acquire,release
from ember_video import visual_engines as engines
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.middleware('http')(locale_boundary)
pool=ThreadPoolExecutor(max_workers=1)

@app.middleware('http')
async def boundary(req:Request,next):
    if req.headers.get('host') not in ('127.0.0.1:8894','localhost:8894','testserver'):return JSONResponse({},400)
    if req.method not in ('GET','HEAD') and (req.headers.get('x-ember-request')!='1' or req.headers.get('origin') not in (None,'http://127.0.0.1:8894','http://localhost:8894')):return JSONResponse({},403)
    return await next(req)

@app.exception_handler(RequestValidationError)
async def invalid(req,error):return JSONResponse({'detail':t('invalid')},400)
@app.get('/health')
def health():return dict(ok=True,installed=ti.installed())

def commands(spec,output):
    cfg=read_json(ti.RUNTIME/'installed.json');w,h=ti.SIZES[spec['quality']][spec['orientation']]
    return [cfg['executable'],'--diffusion-model',str(ti.RUNTIME/'z_image_turbo-Q5_0.gguf'),'--llm',str(ti.RUNTIME/'Qwen3-4B-Instruct-2507-Q4_K_M.gguf'),'--vae',str(ti.RUNTIME/'ae.safetensors'),'-p',spec['prompt'],'-W',str(w),'-H',str(h),'--steps','8','--cfg-scale','1','--seed',str(spec['seed']),'--offload-to-cpu','--clip-on-cpu','--vae-tiling','-o',str(output)]

@app.post('/jobs')
def submit(body:ti.Generate):
    from ember_video.visual_profiles import settle
    try:
        model=engines.resolve('image',body.model)
        given={k:v for k,v in dict(orientation=body.orientation,quality=body.quality,seed=body.seed).items() if v not in ('',None)}
        chosen=settle(model,body.profile,{**given,**body.settings})
        if model in engines.MODELS:engines.size_of(model,chosen['values']['quality'],chosen['values']['orientation']);engines.choose_card(model)
    except engines.EngineError as error:raise HTTPException(409,error.text())
    asked=body.model_dump()
    if body.project_id:projects.read(body.project_id)
    ident=uuid.uuid5(uuid.NAMESPACE_URL,'ember-t2i:'+body.request_id).hex;p=ti.folder(ident)
    with ti.lock:
        if (p/'spec.json').exists():
            # Jobs made before the model and profile choice lack these fields.
            saved={'model':'','profile':'','settings':{},**read_json(p/'spec.json')}
            if saved.get('asked',{k:saved.get(k) for k in asked})!=asked:raise HTTPException(409,t('conflict'))
            return ti.status(ident)
        if sum(x['status'] in ('queued','running') for x in ti.listing())>=3:raise HTTPException(429,t('download_queue_full'))
        p.mkdir(parents=True);write_json(p/'spec.json',dict(asked,**{k:chosen['values'][k] for k in ('orientation','quality','seed')},model=model,values=chosen['values'],profile_id=chosen['profile_id'],profile_name=chosen['profile_name'],changed=chosen['changed'],asked=asked))
        write_json(p/'status.json',dict(id=ident,kind='text_image',status='queued',stage='t2i_waiting',created_at=time.time(),name=body.name,project_id=body.project_id,model=model,profile_id=chosen['profile_id'],profile_name=chosen['profile_name'],changed=bool(chosen['changed'])))
        pool.submit(run,ident)
        return ti.status(ident)

def run(ident):
    p=ti.folder(ident);spec=read_json(p/'spec.json');row=read_json(p/'status.json');process=None;lease=None
    def save(**changes):
        row.update(changes,updated_at=time.time());write_json(p/'status.json',row)
    def check():
        if (p/'cancel').exists():raise RuntimeError('t2i_cancelled')
    model=row.get('model') or 'z-image-turbo-q5';output=p/'output.png'
    def update(**changes):
        if changes.get('stage'):changes['stage']='t2i_'+changes['stage']
        save(owner_pid=os.getpid(),**changes)
    try:
        check();save(status='running',stage='t2i_waiting')
        if model!='z-image-turbo-q5':
            result=engines.run_http(model,spec,output,check,update) if model.startswith('http:') else engines.run_sdcpp(model,spec,p,output,check,update)
            return finish(p,row,spec,output,save,check,model,result['elapsed'])
        env,slot=engines.legacy_env(model)
        lease=acquire(timeout=900,check=check,lock=slot);check()
        cmd=commands(spec,output);start=time.monotonic()
        save(stage='t2i_generating',owner_pid=os.getpid())
        with (p/'worker.log').open('wb') as log:
            process=subprocess.Popen(cmd,cwd=ti.RUNTIME,stdout=log,stderr=log,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            import psutil
            save(worker_pid=process.pid,worker_created=psutil.Process(process.pid).create_time(),worker_command=cmd)
            while process.poll() is None:
                check()
                if time.monotonic()-start>1200:raise RuntimeError('t2i_timeout')
                progress=re.findall(rb'(\d+)/8\s+-\s+[\d.]+s/it',(p/'worker.log').read_bytes()[-8192:])
                if progress and int(progress[-1])!=row.get('completed'):save(completed=int(progress[-1]),total=8)
                time.sleep(.5)
            if process.returncode or not output.exists():raise RuntimeError('t2i_failed')
        finish(p,row,spec,output,save,check,model,round(time.monotonic()-start,1))
    except Exception as exc:
        key=exc.key if isinstance(exc,engines.EngineError) else str(exc) if str(exc) in ('t2i_cancelled','t2i_timeout','t2i_failed') else 't2i_failed'
        save(status='cancelled' if key=='t2i_cancelled' else 'failed',stage=key,error_key=key)
    finally:
        try:
            if process and process.poll() is None:
                process.terminate()
                try:process.wait(timeout=30)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
        finally:
            if lease:release(lease)

def finish(p,row,spec,output,save,check,model,elapsed):
    check();save(stage='t2i_saving')
    info=media.asset(output.read_bytes(),spec['name']);path=media.item('assets',info['id'])/'meta.json'
    if model=='z-image-turbo-q5':source=dict(provider='local_z_image',model='z-image-turbo-q5_0',runtime_release=read_json(ti.RUNTIME/'installed.json')['release'])
    elif model.startswith('http:'):source=dict(provider='connected_engine',model=(engines.connection(model) or {}).get('model',''),engine_name=row.get('card',''))
    else:source=dict(provider='local_sdcpp',model=model,runtime_release=engines.CATALOG['runtime']['release'])
    info.update(generation_job_id=p.name,prompt=spec['prompt'],seed=spec['seed'],profile_name=spec.get('profile_name',''),settings=spec.get('values') or {},**source)
    write_json(path,info)
    if spec['project_id']:projects.attach_asset(spec['project_id'],projects.AssetReference(kind='image',asset_id=info['id']))
    save(status='ready',stage='t2i_ready',image_id=info['id'],elapsed=elapsed,width=info['width'],height=info['height'])

def recover():
    import psutil
    for p in (media.STORE/'text-image').glob('*/status.json'):
        row=read_json(p)
        if row['status'] not in ('queued','running'):continue
        try:
            worker=psutil.Process(row['worker_pid'])
            if abs(worker.create_time()-row['worker_created'])<.01 and worker.cmdline()==row['worker_command']:
                worker.terminate();worker.wait(timeout=30)
        except (KeyError,psutil.NoSuchProcess):pass
        lease=ROOT/'.tools/hunyuan3d/generation.lock'
        if lease.exists() and lease.read_text()==str(row.get('owner_pid')) and not psutil.pid_exists(row['owner_pid']):lease.unlink()
        row.update(status='failed',stage='t2i_interrupted',error_key='t2i_interrupted');write_json(p,row)

if __name__=='__main__':
    import uvicorn
    recover();uvicorn.run(app,host='127.0.0.1',port=8894,access_log=False)
