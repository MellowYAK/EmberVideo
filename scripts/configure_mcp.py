"""Install and configure standard HTTP MCP/OAuth independently of other products."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit


def current_url(root):
    root=Path(root)
    if os.environ.get('EMBER_VIDEO_URL'):return os.environ['EMBER_VIDEO_URL'].rstrip('/')
    for relative in ('.tools/services/mcp-endpoint.json','.tools/services/host.json','.tools/services/runtime.json'):
        try:
            data=json.loads((root/relative).read_text(encoding='utf-8-sig'))
            value=data.get('public_url')
            if isinstance(value,str) and value:return value.rstrip('/')
        except (OSError,ValueError):pass
    return 'http://127.0.0.1:8893'


def configuration(root):
    return {'url':current_url(root)+'/mcp','transport':'streamable-http','authentication':'oauth2'}


def configure(root):
    root=Path(root)
    folder=root/'.tools/services';folder.mkdir(parents=True,exist_ok=True)
    path=folder/'mcp-client.json'
    if path.is_symlink() or getattr(path,'is_junction',lambda:False)():raise ValueError('Invalid MCP settings path')
    pending=folder/'mcp-client.json.pending'
    with pending.open('w',encoding='utf-8') as output:
        json.dump(configuration(root),output,indent=2)
        output.write('\n')
    os.replace(pending,path)
    return configuration(root)


def status(root):
    root=Path(root)
    py=root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    from scripts import local_services
    services=local_services.status()
    url=current_url(root)
    return dict(installed=py.is_file() and (root/'ember_video/gateway.py').is_file()
                and (root/'ember_video/auth.py').is_file(),transport='streamable-http',
                configuration=configuration(root),url=url+'/mcp',
                public_origin=url if url.startswith('https://') else '',
                public_configured=url.startswith('https://'),
                running=services.get('video_gateway',{}).get('running',False),
                runtime_verified=False)


def save_origin(root,value):
    if not isinstance(value,str) or os.environ.get('EMBER_VIDEO_URL'):raise ValueError('Invalid or environment-controlled origin')
    value=value.strip()
    if value:
        part=urlsplit(value)
        if (part.scheme!='https' or not part.hostname or part.username or part.password
                or part.path not in ('','/') or part.query or part.fragment
                or (part.port is not None and not 1<=part.port<=65535)):
            raise ValueError('HTTPS origin required')
        value='https://'+part.netloc.lower()
    else:value='http://127.0.0.1:8893'
    from scripts import local_services
    if local_services.process('video_gateway') is not None:raise ValueError('Stop MCP before changing origin')
    root=Path(root)
    from ember_video import auth
    # Endpoint identity changes invalidate authorizations rather than silently rebinding them.
    if current_url(root)!=value:
        with auth.db() as c:c.execute('DELETE FROM records')
    folder=root/'.tools/services';folder.mkdir(parents=True,exist_ok=True)
    pending=folder/'mcp-endpoint.json.pending'
    with pending.open('w',encoding='utf-8') as output:json.dump({'public_url':value},output)
    os.replace(pending,folder/'mcp-endpoint.json')
    from ember_video import config
    config.PUBLIC=value
    auth.PUBLIC=value
    configure(root)
    return status(root)


if __name__=='__main__':
    import sys
    configure(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1])
