"""Local media supervisor. This port is never forwarded to the cloud."""
import os,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ember_video.config import ROOT,PUBLIC,t,CATALOG
from ember_video import auth
sys.path.insert(0,str(ROOT/'scripts'))
import local_services
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,JSONResponse,Response
from pydantic import BaseModel,Field
from ember_video import manage
from contextlib import asynccontextmanager
import threading
@asynccontextmanager
async def update_lifetime(app):
    from ember_video.release_updates import update_status
    stop=threading.Event()
    def schedule():
        while not stop.is_set():
            update_status()
            stop.wait(60)
    worker=threading.Thread(target=schedule,name='ember-discovery',daemon=True)
    worker.start()
    try:yield
    finally:stop.set()

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,lifespan=update_lifetime)
from ember_video.i18n import catalog, locale_boundary
app.middleware('http')(locale_boundary)
SERVICES=('voice_service','text_image_service','image_video_service','video_gateway','video_relay')
@app.middleware('http')
async def boundary(req:Request,next):
    host=req.headers.get('host')
    if host not in ('127.0.0.1:8892','localhost:8892','testserver'):return JSONResponse({},400)
    if req.method not in ('GET','HEAD') and (req.headers.get('x-ember-request')!='1' or req.headers.get('origin') not in (None,'http://'+host)):return JSONResponse({},403)
    response=await next(req)
    response.headers.update({'Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'"})
    return response
@app.get('/')
def index():return FileResponse(ROOT/'ember_video/panel.html')
@app.get('/panel.js')
def js():return FileResponse(ROOT/'ember_video/panel.js')
@app.get('/shell.js')
def shell_js():return FileResponse(ROOT/'ember_video/shell.js')
@app.get('/shell.css')
def shell_css():return FileResponse(ROOT/'ember_video/shell.css')
@app.get('/catalog')
def shell_catalog(lang:str|None=None):return catalog(lang)
@app.get('/panel.css')
def css():return FileResponse(ROOT/'ember_video/voice_panel.css')
@app.get('/hub.css')
def hub_css():return FileResponse(ROOT/'ember_video/hub.css')
@app.get('/status')
def status():
    return dict(services={k:v for k,v in local_services.status().items() if k in SERVICES and (k!='video_relay' or v.get('installed'))},pending=auth.pending(),url=__import__('scripts.configure_mcp',fromlist=['current_url']).current_url(ROOT)+'/mcp',install_root=str(ROOT),version=(ROOT/'VERSION').read_text().strip(),update=__import__('ember_video.release_updates',fromlist=['update_status']).update_status(),labels={k.removeprefix('server.video.').removeprefix('ui.local_voice.'):v for k,v in catalog().items() if k.startswith(('server.video.','ui.local_voice.shell_','ui.local_voice.whats_new_'))})
@app.post('/service/{name}/{action}')
def service(name:str,action:str):
    if name not in SERVICES or action not in ('start','stop'):raise HTTPException(400,t('invalid'))
    try:return manage.control_one(name,action)
    except ValueError:raise HTTPException(409,t('busy'))

class Selection(BaseModel):
    services:list[str]=Field(min_length=1,max_length=5)

@app.post('/start-selected')
def start_selected(body:Selection):
    if any(n not in SERVICES for n in body.services):raise HTTPException(400,t('invalid'))
    return dict(results=manage.start_selected(body.services))

@app.get('/oauth-pending')
def oauth_pending():
    return {'pending':auth.pending()}

@app.post('/oauth-preview')
def oauth_preview(body:dict):
    try:
        import base64
        preview=auth.approval_preview(body.get('code',''))
        return {key+'_base64':base64.b64encode(str(preview[key]).encode('utf-8')).decode('ascii')
                for key in ('client_name','redirect_uri')}
    except ValueError:raise HTTPException(400,t('pairing_invalid'))

@app.post('/oauth-decision')
def oauth_decision(body:dict):
    if type(body.get('allow')) is not bool or not isinstance(body.get('code'),str):raise HTTPException(400)
    try:auth.approval_by_code(body['code'],body['allow'])
    except ValueError:raise HTTPException(400,t('pairing_invalid'))
    return {'ok':True}

@app.post('/mcp-origin')
def mcp_origin(body:dict):
    from scripts.configure_mcp import save_origin
    try:return save_origin(ROOT,body.get('origin'))
    except ValueError:raise HTTPException(400,t('mcp_origin_invalid'))

@app.get('/mcp-configuration')
def mcp_configuration():
    from scripts.configure_mcp import status
    return status(ROOT)

@app.get('/connection-summary')
def connection_summary():
    from ember_video import auth
    from scripts import local_services
    services = local_services.status()
    local = services.get('video_gateway', {}).get('running', False)
    relay = services.get('video_relay', {}).get('running', False)
    configured = services.get('video_relay', {}).get('installed', False)
    return {'state': 'ok' if local and (relay or not configured) else 'warning' if local else 'error',
            'local': bool(local), 'relay': bool(relay), 'relay_configured': bool(configured)}

@app.get('/connection-diagnostics')
def connection_diagnostics():
    from ember_video.connection_diagnostics import diagnose
    return diagnose()
@app.get('/update-inventory')
def update_inventory():
    """Read-only setup receipts; never import model weights or run installers."""
    import json
    source=ROOT/'.tools/setup/component-inventory.json'
    if not source.is_file():return {'items':{},'status':'not_checked'}
    try:
        data=json.loads(source.read_text(encoding='utf-8-sig'))
        release_file=ROOT/'.tools/setup/installed-release.json'
        release=json.loads(release_file.read_text(encoding='utf-8-sig')) if release_file.is_file() else {}
        return {'items':data.get('items',{}),'status':'available','timestamp':data.get('timestamp',''),
                'installed_release':release.get('version'),'previous_release':release.get('previous_version')}
    except (OSError,ValueError,TypeError):
        return {'items':{},'status':'unavailable'}

@app.get('/update-status')
def update_status():
    from ember_video.release_updates import update_status as read_status
    return read_status()
@app.post('/update-check')
def update_check():
    from ember_video.release_updates import check_updates
    return check_updates()
@app.get('/updates/picture/{ident}')
def update_picture(ident:str):
    from ember_video.release_updates import picture
    content=picture(ident)
    if not content:raise HTTPException(404)
    return Response(content,media_type='image/webp')
@app.post('/update-stage')
def update_stage():
    from ember_video.release_updates import stage_update
    return stage_update()
@app.post('/update-install')
def update_install():
    from ember_video.release_updates import launch_update
    return launch_update()
VOICE_HOME=Path(os.environ.get('EMBER_VOICE_HOME',ROOT/'.tools/voice'))
browse_lock=threading.Lock()

def folder_error(error):
    message=t(error.key)
    return HTTPException(409 if error.key=='busy' else 400,message+(' '+error.detail if error.detail else ''))

class FolderChoice(BaseModel):
    kind:str=Field(max_length=40)
    path:str=Field(default='',max_length=1000)

@app.get('/library-folders')
def library_folders():
    from ember_video.library_paths import status as folder_status
    return folder_status(VOICE_HOME)

@app.post('/library-folders')
def choose_library_folder(body:FolderChoice):
    from ember_video.library_paths import choose,FolderError,status as folder_status
    try:choose(VOICE_HOME,body.kind,body.path)
    except FolderError as error:raise folder_error(error)
    return folder_status(VOICE_HOME)

@app.post('/library-folders/detect')
def detect_library_folders(body:FolderChoice):
    from ember_video.library_paths import discover,FolderError
    try:return discover(VOICE_HOME,body.path)
    except FolderError as error:raise folder_error(error)

@app.post('/library-folders/browse')
def browse_library_folder(body:FolderChoice):
    """Native folder dialog on this computer; the browser cannot return a full path."""
    from ember_video.windows_shell import powershell_executable
    if not browse_lock.acquire(blocking=False):raise HTTPException(409,t('library_browse_open'))
    try:
        script=("[Console]::OutputEncoding=[Text.Encoding]::UTF8;Add-Type -AssemblyName System.Windows.Forms;"
                "$d=New-Object System.Windows.Forms.FolderBrowserDialog;$d.ShowNewFolderButton=$true;"
                "if($env:EMBER_BROWSE_PATH){$d.SelectedPath=$env:EMBER_BROWSE_PATH};"
                "$o=New-Object System.Windows.Forms.Form;$o.TopMost=$true;$o.ShowInTaskbar=$false;$o.Opacity=0;$o.Show();$o.Activate();"
                "if($d.ShowDialog($o) -eq 'OK'){[Console]::Write($d.SelectedPath)};$o.Close()")
        run=subprocess.run([powershell_executable(),'-NoProfile','-STA','-Command',script],env={**os.environ,'EMBER_BROWSE_PATH':body.path},
                           capture_output=True,timeout=900,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if run.returncode:raise HTTPException(500,t('library_browse_failed'))
        return {'path':run.stdout.decode('utf-8','replace').strip().lstrip('\ufeff')}
    except (OSError,subprocess.TimeoutExpired):raise HTTPException(500,t('library_browse_failed'))
    finally:browse_lock.release()

@app.get('/diagnostics')
def diagnostics():
    import httpx,concurrent.futures,time
    endpoints={'voice_service':'http://127.0.0.1:8890/models','text_image_service':'http://127.0.0.1:8894/health','video_gateway':'http://127.0.0.1:8893/health','video_relay':PUBLIC+'/health','chat_auth':PUBLIC+'/.well-known/oauth-protected-resource/mcp'}
    def check(pair):
        key,url=pair
        try:
            with httpx.Client(timeout=5) as client:r=client.get(url)
            return key,r.status_code==200
        except httpx.HTTPError:return key,False
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:checks=dict(pool.map(check,endpoints.items()))
    with auth.db() as db:
        grants=db.execute("SELECT count(*) FROM records WHERE kind='grant' AND (expires=0 OR expires>?)",(time.time(),)).fetchone()[0]
    return dict(checks=checks,authorized_connections=grants)
@app.post('/approve/{key}')
def approve(key:str,body:dict):
    if type(body.get('allow')) is not bool:raise HTTPException(400)
    try:auth.approve(key,body['allow'],body.get('code',''))
    except ValueError:raise HTTPException(400,t('pairing_invalid'))
    return {'ok':True}
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8892,access_log=False)
