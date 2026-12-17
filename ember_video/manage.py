"""Interactive media-only lifecycle console; safe PID-owned process trees."""
import sys,json,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))
import local_services
SERVICES=('voice_service','text_image_service','image_video_service','video_gateway','video_relay','video_panel')
DEPENDENCIES={'text_image_service':('voice_service',),'image_video_service':('voice_service',),'video_gateway':('voice_service',),'video_relay':('voice_service','video_gateway')}
PORTS={'voice_service':8890,'video_gateway':8893,'video_panel':8892}

def start_selected(names):
    if not names or any(n not in SERVICES for n in names):raise ValueError('service_invalid')
    required=set(names)
    for name in names:required.update(DEPENDENCIES.get(name,()))
    results={}
    for name in SERVICES:
        if name not in required:continue
        if any(results.get(dependency)!='started' for dependency in DEPENDENCIES.get(name,())):
            results[name]='failed';continue
        if not local_services.status()[name]['installed']:
            results[name]='not_installed';continue
        try:local_services.control(name,'start');results[name]='started'
        except (ValueError,OSError):results[name]='failed'
    return results

def control_one(name,action):
    if name not in SERVICES or action not in ('start','stop'):raise ValueError('service_invalid')
    if action=='start':return start_selected([name])
    # The relay watchdog must not resurrect a deliberately stopped gateway.
    if name=='video_gateway':local_services.control('video_relay','stop')
    return local_services.control(name,'stop')

def snapshot():
    states=local_services.status()
    result={name:dict(states[name]) for name in SERVICES}
    for name,port in PORTS.items():
        result[name]['responding']=False
        if result[name]['running']:
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/'+{'video_panel':'status','voice_service':'voices','video_gateway':'health'}[name],timeout=1) as r:
                    result[name]['responding']=r.status==200
            except Exception:pass
    return result

def control_all(action):
    if action not in ('start','stop','restart'):raise ValueError('service_invalid')
    if action in ('stop','restart'):
        # Voice first: a busy refusal leaves the gateway and panel operational.
        for name in ('voice_service','text_image_service','image_video_service','video_relay','video_gateway','video_panel'):local_services.control(name,'stop')
    if action in ('start','restart'):
        start_selected(['voice_service','video_gateway','video_panel','video_relay'])
    return snapshot()

def main():
    def label(key):
        return json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))['server.video.console.'+key]
    if len(sys.argv)>1:
        action=sys.argv[1]
        if action=='shutdown':
            print(json.dumps(local_services.shutdown_owned()))
            return
        if action=='open':
            # Opening Ember starts its installed MCP services, not only the panel.
            start_selected(['voice_service','video_gateway','video_panel','video_relay'])
            for _ in range(40):
                try:
                    with urllib.request.urlopen('http://127.0.0.1:8892/status',timeout=2) as response:
                        if response.status==200:break
                except OSError:time.sleep(.5)
            if '--no-browser' not in sys.argv:
                import webbrowser
                webbrowser.open('http://127.0.0.1:8892/')
            return
        print(json.dumps(snapshot() if action=='status' else control_all(action)))
        return
    while True:
        print('\n'+label('manager_title'))
        for name,state in snapshot().items():
            status='stopped' if not state['running'] else ('unresponsive' if state.get('responding') is False else 'running')
            print(label(name)+' - '+label(status))
        print(label('manager_menu'))
        try:choice=input('> ').strip()
        except (EOFError,KeyboardInterrupt):return
        if choice=='0':return
        try:
            if choice in ('1','2','3'):
                control_all({'1':'start','2':'stop','3':'restart'}[choice])
                time.sleep(1)
            elif choice=='5':
                import webbrowser
                local_services.control('video_panel','start')
                time.sleep(1);webbrowser.open('http://127.0.0.1:8892/')
        except Exception:print(label('manager_failed'))

if __name__=='__main__':main()
