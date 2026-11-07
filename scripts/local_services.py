"""Manage only explicitly allowlisted Ember processes, with PID/create-time receipts."""
from pathlib import Path
import json,sys,subprocess,os,threading
import psutil
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
STATE=ROOT/'.tools/services'
MUTEX=threading.Lock()
COMMANDS={
 'voice_service':[str(ROOT/'.tools/voice/venv/Scripts/python.exe'),str(ROOT/'ember_video/run_audio.py')],
 'video_relay':[str(ROOT/'.venv/Scripts/python.exe'),str(ROOT/'ember_video/relay.py')],
 'video_gateway':[str(ROOT/'.venv/Scripts/python.exe'),str(ROOT/'ember_video/gateway.py')],
 'video_panel':[str(ROOT/'.venv/Scripts/python.exe'),str(ROOT/'ember_video/panel.py')],
 'text_image_service':[str(ROOT/'.venv/Scripts/python.exe'),str(ROOT/'ember_video/text_image_service.py')],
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
                for path in (ROOT/'.tools/voice/training').glob('*/session.json'):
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
                startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
                env=os.environ.copy();env.update(TEMP=str(ROOT/'.tools/voice/tmp'),TMP=str(ROOT/'.tools/voice/tmp'),PYTHONUTF8='1')
                Path(env['TEMP']).mkdir(parents=True,exist_ok=True)
                if name=='voice_service':env['HF_HUB_OFFLINE']='1'
                child=subprocess.Popen(cmd,cwd=ROOT,stdout=log,stderr=log,startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW,env=env)
            p=psutil.Process(child.pid)
            (STATE/(name+'.json')).write_text(json.dumps(dict(pid=p.pid,created=p.create_time(),command=p.cmdline())))
        return status()

if __name__=='__main__':
    if len(sys.argv)==3:control(sys.argv[1],sys.argv[2])
