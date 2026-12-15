"""Configure a user-provided SSH relay for this installation only."""
import argparse,json,os,shutil,subprocess,sys
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.tools/services'
def configure(source):
    source=Path(source).resolve()
    cfg=json.loads(source.read_text(encoding='utf-8-sig'))
    url=urlsplit(cfg['public_url'])
    if url.scheme!='https' or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ('','/','/mcp'):
        raise ValueError('A public HTTPS base URL or /mcp URL is required')
    host=str(cfg['relay_host'])
    user=str(cfg['relay_user'])
    import re
    if not re.fullmatch(r'[A-Za-z0-9.-]+',host) or not re.fullmatch(r'[A-Za-z0-9_.-]+',user):
        raise ValueError('Invalid SSH destination')
    port=int(cfg.get('video_relay_port',18893))
    if not 1024<=port<=65535:raise ValueError('Invalid relay port')
    def local_path(value):
        p=Path(value)
        return (p if p.is_absolute() else source.parent/p).resolve()
    key=local_path(cfg['identity_file'])
    known=local_path(cfg.get('known_hosts','known_hosts'))
    if not key.is_file() or not known.is_file() or not known.stat().st_size:
        raise FileNotFoundError('A dedicated private SSH key and pinned known_hosts are required')
    ssh=Path(os.environ.get('WINDIR','C:/Windows'))/'System32/OpenSSH/ssh.exe'
    if not ssh.is_file() and not shutil.which('ssh'):
        raise FileNotFoundError('Install Windows OpenSSH Client before configuring bridge')
    STATE.mkdir(parents=True,exist_ok=True)
    if known!=STATE/'known_hosts':shutil.copy2(known,STATE/'known_hosts')
    config={'relay_host':host,'relay_user':user,'identity_file':str(key),'port':8893,
            'relay_port':port,'video_relay_port':port,'public_url':url.scheme+'://'+url.netloc}
    path=STATE/'host.json'
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')
    os.replace(tmp,path)
    print('Secure bridge configured locally; public reachability is not yet verified.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('configuration');a=p.parse_args();configure(a.configuration)
