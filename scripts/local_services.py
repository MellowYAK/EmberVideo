"""Manage only explicitly allowlisted Ember processes, with PID/create-time receipts."""
from pathlib import Path
import json,sys,subprocess,os,threading
import psutil
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
STATE=ROOT/'.tools/services'
MUTEX=threading.Lock()
from scripts.runtime_platform import python_in,detached_options
MAIN_PYTHON=python_in(ROOT/'.venv')
VOICE_PYTHON=python_in(ROOT/'.tools/voice/venv')
if not VOICE_PYTHON.is_file():VOICE_PYTHON=MAIN_PYTHON
COMMANDS={
 'voice_service':[str(VOICE_PYTHON),str(ROOT/'ember_video/run_audio.py')],
 'video_relay':[str(MAIN_PYTHON),str(ROOT/'ember_video/relay.py')],
 'video_gateway':[str(MAIN_PYTHON),str(ROOT/'ember_video/gateway.py')],
 'video_panel':[str(MAIN_PYTHON),str(ROOT/'ember_video/panel.py')],
 'text_image_service':[str(MAIN_PYTHON),str(ROOT/'ember_video/text_image_service.py')],
}

def command(name):
    return list(COMMANDS[name])

def process(name):
    path=STATE/(name+'.json')
    try:
        receipt=json.loads(path.read_text());p=psutil.Process(receipt['pid'])
        if abs(p.create_time()-receipt['created'])>.01 or p.cmdline()!=receipt['command']:return None
        return p
    except (OSError,ValueError,psutil.Error):return None

def status():
    result={name:dict(running=process(name) is not None,installed=name=='relay' or Path(cmd[0]).is_file()) for name,cmd in COMMANDS.items()}
    try:
        cfg=json.loads((STATE/'host.json').read_text(encoding='utf-8'))
        result['video_relay']['installed']=bool(cfg.get('relay_host') and Path(cfg.get('identity_file','')).is_file() and (STATE/'known_hosts').is_file())
    except (OSError,ValueError):result['video_relay']['installed']=False
    from ember_video.text_image import installed
    from ember_video.image_video import capabilities
    result['text_image_service']['installed']=installed()
    video=capabilities()
    result['image_video_service']=dict(running=video['enabled'],installed=video['installed'])
    return result

def owned_children(name,parent):
    # A service started from the hub is independently managed, not a worker of
    # that hub. Closing/reloading a parent must not kill another service tree.
    children=parent.children(recursive=True);descendants={p.pid for p in children};protected=set()
    for other in COMMANDS:
        if other==name:continue
        service=process(other)
        if service is not None and service.pid in descendants:
            protected.add(service.pid)
            try:protected.update(p.pid for p in service.children(recursive=True))
            except psutil.NoSuchProcess:pass
    return [p for p in children if p.pid not in protected]

def shutdown_owned():
    """Explicit tray exit. Only service receipts belonging to this installation."""
    errors=[]
    for name in ('video_relay','video_gateway','text_image_service','voice_service','video_panel'):
        try:
            p=process(name)
            if p is None:continue
            expected=command(name)
            actual=p.cmdline()
            if len(actual)<2 or any(os.path.normcase(os.path.realpath(x))!=os.path.normcase(os.path.realpath(y)) for x,y in zip(actual[:2],expected[:2])):
                raise ValueError('service ownership mismatch: '+name)
            children=owned_children(name,p)
            for child in reversed(children):
                try:child.terminate()
                except psutil.NoSuchProcess:pass
            try:p.terminate()
            except psutil.NoSuchProcess:pass
            _,alive=psutil.wait_procs(children+[p],timeout=5)
            for child in alive:
                try:child.kill()
                except psutil.NoSuchProcess:pass
            _,alive=psutil.wait_procs(alive,timeout=5)
            if alive:raise ValueError('service still running: '+name)
        except (OSError,ValueError,psutil.Error) as exc:errors.append(str(exc))
    try:
        from ember_video.config import HOME
        from ember_video.voice_job_io import write_json
        write_json(HOME/'image-video-settings.json',dict(enabled=False))
    except Exception as exc:errors.append(str(exc))
    if errors:raise RuntimeError('; '.join(errors))
    return status()

def control(name,action):
    if name=='image_video_service' and action in ('start','stop'):
        from ember_video.config import HOME
        from ember_video.voice_job_io import write_json
        with MUTEX:
            if action=='stop':
                for path in (HOME/'media/image-video').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
            write_json(HOME/'image-video-settings.json',dict(enabled=action=='start'))
        return status()
    if name not in COMMANDS or action not in ('start','stop'):raise ValueError('service_invalid')
    with MUTEX:
        if name in ('triposr','hunyuan','voice_service'):
            from scripts.local_gpu_slot import recover_stale
            recover_stale(ROOT/'.tools/hunyuan3d/generation.lock')
        STATE.mkdir(parents=True,exist_ok=True);p=process(name)
        if action=='stop' and p:
            if name=='text_image_service':
                for path in (ROOT/'.tools/ember-video/media/text-image').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
            # Refuse a destructive interruption of generation; stop after it is idle.
            lock=ROOT/'.tools/hunyuan3d/generation.lock'
            if name in ('triposr','hunyuan','voice_service') and lock.exists():raise ValueError('service_busy')
            if name=='voice_service':
                for path in (ROOT/'.tools/ember-video/media/dubbing').glob('*/project.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
                # Comment synchronization is background work in this process too.
                from ember_video.config import HOME as video_home
                import sqlite3
                ledger=video_home/'social.sqlite'
                if ledger.is_file():
                    with sqlite3.connect(ledger) as db:
                        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inbox_sync'").fetchone():
                            for (payload,) in db.execute('SELECT data FROM inbox_sync'):
                                record=json.loads(payload)
                                if record.get('status')=='running' and record.get('owner_pid')==p.pid:
                                    raise ValueError('service_busy')
                for path in (ROOT/'.tools/ember-video/media/text-image').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
                from ember_video.library_paths import training_dir
                for path in training_dir(ROOT/'.tools/voice').glob('*/session.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','preparing','training'):raise ValueError('service_busy')
                for path in (ROOT/'.tools/voice/designs').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
                for path in (ROOT/'.tools/voice/jobs').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
                for path in (ROOT/'.tools/ember-video/media/image-video').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
                for path in (ROOT/'.tools/ember-video/media/jobs').glob('*/status.json'):
                    if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','running'):raise ValueError('service_busy')
            children=owned_children(name,p)
            for child in reversed(children):
                try:child.terminate()
                except psutil.NoSuchProcess:pass
            p.terminate()
            _,alive=psutil.wait_procs(children+[p],timeout=8)
            if alive:raise ValueError('service_stopping')
        if action=='start' and p is None:
            cmd=command(name)
            with (STATE/(name+'.log')).open('ab') as log:
                env=os.environ.copy()
                # stdio's local authentication mode must never reach an HTTP child.
                env.pop('EMBER_MCP_TRANSPORT',None)
                env.update(TEMP=str(ROOT/'.tools/voice/tmp'),TMP=str(ROOT/'.tools/voice/tmp'),PYTHONUTF8='1')
                Path(env['TEMP']).mkdir(parents=True,exist_ok=True)
                env.update(HF_HOME=str(ROOT/'.tools/voice/models'),TORCH_HOME=str(ROOT/'.tools/cache/torch'),XDG_CACHE_HOME=str(ROOT/'.tools/cache'))
                if name=='voice_service':env['HF_HUB_OFFLINE']='1'
                child=subprocess.Popen(cmd,cwd=ROOT,stdout=log,stderr=log,env=env,**detached_options())
            p=psutil.Process(child.pid)
            (STATE/(name+'.json')).write_text(json.dumps(dict(pid=p.pid,created=p.create_time(),command=p.cmdline())))
        return status()

if __name__=='__main__':
    if len(sys.argv)==3:control(sys.argv[1],sys.argv[2])
