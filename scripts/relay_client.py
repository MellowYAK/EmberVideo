"""Reconnect an outbound SSH tunnel; never accepts an unknown host key."""
import os,subprocess,time,shutil
from pathlib import Path
from local_host import ROOT,config
def command():
    v=config()
    return [((shutil.which('ssh') or str(Path(os.environ['WINDIR'])/'System32/OpenSSH/ssh.exe')) if os.name=='nt' else shutil.which('ssh') or 'ssh'),'-N','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(ROOT/'.tools/services/known_hosts'),'-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=20','-o','ServerAliveCountMax=3','-i',v['identity_file'],'-R',f"127.0.0.1:{v['relay_port']}:127.0.0.1:{v['port']}",v['relay_user']+'@'+v['relay_host']]
if __name__=='__main__':
    while True:
        subprocess.run(command(),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        time.sleep(10)
