"""Separate outbound tunnel; independent of the game process and tunnel."""
import sys,subprocess,time,json,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from relay_client import command
from local_host import config

def healthy(url):
    try:
        with urllib.request.urlopen(url,timeout=5) as response:
            row=json.loads(response.read(4096))
            return response.status==200 and row.get('status')=='ok' and row.get('product')=='ember_video'
    except (OSError,ValueError):return False

def restart_needed(local_ok,public_ok,failures):
    failures=failures+1 if local_ok and not public_ok else 0
    return failures,failures>=3

def recover_gateway(local_ok,failures):
    failures=0 if local_ok else failures+1
    if failures>=3:
        from local_services import process,control
        # Recover a missing process only; never kill live requests or generation.
        if process('video_gateway') is None:
            control('video_gateway','start')
            return 0
    return failures

def run():
    from ember_video.config import PUBLIC
    while True:
        cfg=config()
        cmd=command();cmd[cmd.index('-R')+1]=f"127.0.0.1:{int(cfg.get('video_relay_port',18893))}:127.0.0.1:8893"
        cmd[1:1]=['-o','ConnectTimeout=10','-o','ConnectionAttempts=1']
        process=subprocess.Popen(cmd,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        failures=0;local_failures=0
        try:
            while process.poll() is None:
                time.sleep(15)
                if process.poll() is not None:break
                local_ok=healthy('http://127.0.0.1:8893/health')
                local_failures=recover_gateway(local_ok,local_failures)
                public_ok=healthy(PUBLIC+'/health') if local_ok else False
                failures,restart=restart_needed(local_ok,public_ok,failures)
                if restart:break
        finally:
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=8)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        time.sleep(10)

if __name__=='__main__':run()
