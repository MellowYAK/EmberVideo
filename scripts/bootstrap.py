"""Idempotent core installer; never downloads inference models or modifies credentials."""
import argparse,json,os,subprocess,sys,venv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.runtime_platform import python_in

def text(key):
    lang=os.environ.get('EMBER_INSTALL_LANGUAGE','ru')
    if lang not in ('ru','he'):lang='ru'
    return json.loads((ROOT/f'app/locales/{lang}.json').read_text(encoding='utf-8'))['setup.'+key]

def provision(root):
    from scripts.configure_mcp import configure
    configure(root)
    # mkdir preserves existing junctions and all existing media.
    for relative in ('.tools/voice','.tools/ember-video','.tools/services'):
        (root/relative).mkdir(parents=True,exist_ok=True)
    settings=root/'.tools/services/runtime.json'
    if not settings.exists() and not (root/'.tools/services/host.json').exists():
        settings.write_text(json.dumps({'public_url':'http://127.0.0.1:8893'})+'\n',encoding='utf-8')

def main():
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=text('description'))
    parser.add_argument('--check',action='store_true',help=text('check_help'))
    parser.add_argument('--start',action='store_true',help=text('start_help'))
    args=parser.parse_args()
    if sys.version_info<(3,12):
        print(text('python_required'),file=sys.stderr);return 1
    target=python_in(ROOT/'.venv')
    if args.check:
        if not target.is_file():print(text('not_installed'),file=sys.stderr);return 1
    else:
        if not target.is_file():venv.EnvBuilder(with_pip=True).create(ROOT/'.venv')
        print(text('installing'))
        subprocess.run([str(target),'-m','pip','install','-r',str(ROOT/'requirements.txt')],check=True,cwd=ROOT)
        provision(ROOT)
    # Import-only verification with isolated temporary state, never the user's jobs.
    check="import os,tempfile,pathlib; p=pathlib.Path(tempfile.mkdtemp(prefix='ember-install-check-')); os.environ['EMBER_VIDEO_HOME']=str(p/'media'); os.environ['EMBER_VOICE_HOME']=str(p/'voice'); import ember_video.voice_server,ember_video.gateway,ember_video.panel; import shutil; shutil.rmtree(p)"
    subprocess.run([str(target),'-c',check],check=True,cwd=ROOT)
    if args.start:
        subprocess.run([str(target),str(ROOT/'ember_video/manage.py'),'start'],check=True,cwd=ROOT)
        # Run health verification in the installed environment, not system Python.
        wait="import time; from ember_video.manage import snapshot; deadline=time.monotonic()+60; ready=False\nwhile time.monotonic()<deadline:\n s=snapshot(); ready=all(s[n].get('running') and s[n].get('responding') for n in ('voice_service','video_gateway','video_panel'))\n if ready:break\n time.sleep(1)\nraise SystemExit(0 if ready else 1)"
        subprocess.run([str(target),'-c',wait],check=True,cwd=ROOT)
    print(text('ready'))
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,subprocess.CalledProcessError):
        print(text('failed'),file=sys.stderr);sys.exit(1)
