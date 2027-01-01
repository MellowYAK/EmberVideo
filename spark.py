"""Spark: control Ember Video from a terminal on this computer. No MCP connection, relay, account or model is needed.
Made for a person or for any AI assistant that can run a command.

spark.py status                       version, services, running jobs, and whether Windows has an internet connection
spark.py tools [WORDS]                the MCP tools, read from Ember itself: a new tool appears here by itself
spark.py routes [WORDS]               every action of the interface, read from Ember itself, including what MCP does not have
spark.py help NAME | help POST PATH   all fields of one tool or one interface action
spark.py TOOL key=value ...           run an MCP tool, for example: spark.py list_voices language=he
spark.py get|post|put|patch|delete PATH key=value ...   run an interface action, for example: spark.py get projects
spark.py wait ID [--timeout 90]       wait until a job of any kind ends (exit code 4: it is still running, call again)
spark.py save ID FILE [KIND]          copy the video, sound, picture or subtitles of a job to a file; never overwrites
spark.py prompt                       a text to paste into any AI chat, so it knows how to work with this Ember
spark.py guide                        the working instructions that Ember gives to an assistant over MCP
spark.py run PLAN.txt                 many steps in one call, one per line; "-" reads the steps from standard input
spark.py open [PAGE]                  open a page of Ember in the browser (hub is the control center)
spark.py shot PAGE FILE [--size 1366x900]   picture of a page as a person sees it, without touching the mouse
spark.py start | stop [SERVICE ...]   start or stop Ember's services (a busy service refuses to stop)
spark.py before [FILE]                what settings, voices and projects were before Spark changed them

Values   key=@FILE reads the value from a file (long text, JSON); for an upload it is the file itself. key=@@x is the text "@x".
         --json FILE gives all fields as one JSON object ("-" is standard input). Write paths without the first slash.
Plans    a = create_audio text="Hello" voice_id=general language=en
         wait $a.job_id
         save $a.job_id D:/out/hello.wav
         $a.job_id is a field of an earlier result, and $new.scene1 a new ID, the same one each time. Lines that start with # are notes. The first failed step stops the plan.
--yes    needed to delete, archive, publish, reply, share, connect an account or download. Ask the person first, then add it
         to that one command or plan line. Without it nothing is sent and Spark explains what would happen.
--local  refuse every step that is online by nature (also: EMBER_SPARK_LOCAL=1). The rest of Ember works without internet.
--out FILE   where to put a file that an action returns        --full   print long results whole
--root DIR   the Ember installation, when Spark is not inside it (also: EMBER_ROOT)
Exit codes: 0 done, 1 failed, 2 wrong command, 3 needs --yes or is blocked by --local, 4 still running.
"""
import asyncio
import collections
import contextlib
import difflib
import hashlib
import json
import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL_FILE = 'spark-file:'
SERVICES = ('voice_service',)  # the studio; Spark reads the MCP tools from the code, so no MCP server has to run
METHODS = ('get', 'post', 'put', 'patch', 'delete')
ACTIVE = {'queued', 'running', 'preparing', 'training', 'cancelling', 'downloading', 'sending', 'publishing', 'pending', 'processing', 'loading'}
FAILED = {'failed', 'cancelled', 'interrupted', 'error'}

# What leaves the computer. Reading lists and drafts that Ember already keeps is local.
ONLINE = [('*', r'/(stock/(search|import)|tools/youtube/(search|import)|social/youtube/(videos.*|connect)|social/tiktok/(connect|publications/.*))'),
          ('*', r'/(media/(assets|videos)/import|voice-designer/chat-file|update-(check|stage|install)|diagnostics|connection-diagnostics)'),
          ('*', r'/social/(inbox/(sync|reply)|publications/[^/]+/(publish|sync|reply))|/service/video_relay/start|/services/video_relay/start'),
          ('GET', r'/voice-packs'), ('POST', r'/voice-packs/(?!file$)[^/]+'),
          ('POST', r'/visual-engines/(download/[^/]+|connections/[^/]+/check)')]
# Online steps that only bring fresh text or stop something: no question first.
ONLINE_QUIET = {'sync', 'cancel', 'status', 'update-check'}
# Steps that remove, expose or overwrite something, wherever in Ember they are.
ASK_WORDS = ('delete', 'remove', 'archive', 'publish', 'reply', 'share', 'configure', 'connect', 'disconnect', 'purge', 'clear', 'reset',
             'uninstall', 'samples', 'restore-baseline', 'mcp-origin', 'oauth-decision')
ASK = re.compile(r'(' + '|'.join(ASK_WORDS) + r')([-_].*)?')
GENTLE_ACTIONS = {'list', 'status', 'get', 'save', 'apply', 'rename', 'move', 'edit', 'update', 'keep_private', 'tag', 'tags'}


class Stop(Exception):
    def __init__(self, text, code=1):
        super().__init__(text)
        self.code = code


def note(text):
    print(text, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- rules

def plain(path):
    """Git Bash turns /projects into C:/Program Files/Git/projects before Spark sees it."""
    return re.sub(r'^[A-Za-z]:[\\/](?:.*[\\/])?Git(?=[\\/])', '', path)


def clean(path):
    return '/' + plain(path).split('?')[0].strip('/')


def online(method, path):
    return any(m in ('*', method) and re.fullmatch(p, clean(path)) for m, p in ONLINE)


def links(data):
    """Addresses that Ember would fetch. Links kept only as text, such as evidence, are not fetched."""
    found = []
    for key, value in (data or {}).items():
        if re.search(r'urls?$', key) and not key.startswith('evidence'):
            found += [v for v in (value if isinstance(value, list) else [value]) if isinstance(v, str) and re.match(r'https?://', v)]
    return found


def question(method, path, data=None):
    """Why this request needs the person's word first, or None."""
    if method == 'GET':
        return None
    data = data if isinstance(data, dict) else {}
    parts = clean(path).strip('/').split('/')
    action = str(data.get('action') or '')
    if method == 'DELETE':
        return 'it deletes ' + clean(path)
    word = next((p for p in parts + [action] if ASK.fullmatch(p)), None)
    if word:
        return f'it does "{word}" on {clean(path)}'
    if parts[0] == 'approve':
        return 'it lets an outside program use Ember'
    if online(method, path) and parts[-1] not in ONLINE_QUIET:
        return 'it downloads, or sends something outside this computer: ' + clean(path)
    if links(data):
        return 'it downloads ' + ', '.join(links(data))
    return None


def connected():
    """What Windows itself believes. Nothing is sent."""
    if os.name != 'nt':
        return None
    import ctypes
    return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(ctypes.c_ulong()), 0))


def offline_note(is_online):
    if not is_online:
        return ''
    return '\nThis step is online by nature.' + (' Windows reports no internet connection now.' if connected() is False else '')


# ---------------------------------------------------------------- values

def types(schema, defs):
    """(kinds, is an uploaded file, allowed values) of a JSON schema field."""
    if '$ref' in schema:
        schema = defs.get(schema['$ref'].split('/')[-1], {})
    kinds, upload, allowed = set(), False, list(schema.get('enum', []))
    if 'download_url' in schema.get('properties', {}) and 'file_id' in schema['properties']:
        upload = True
    if schema.get('format') == 'binary' or schema.get('contentMediaType') == 'application/octet-stream':
        upload = True
    if schema.get('type') == 'array' and types(schema.get('items', {}), defs)[1]:
        upload = True
    if 'type' in schema:
        kinds.add(schema['type'])
    for option in schema.get('anyOf', []):
        k, u, a = types(option, defs)
        kinds |= k
        upload |= u
        allowed += a
    return kinds, upload, allowed


def value_of(raw, schema, defs, key=''):
    kinds, upload, _ = types(schema, defs)
    if upload:
        path = Path(raw.lstrip('@')).expanduser().resolve()
        if not path.is_file():
            raise Stop(f'{key}: no such file: {path}', 2)
        return path
    if raw.startswith('@@'):
        raw = raw[1:]
    elif raw.startswith('@'):
        path = Path(raw[1:])
        if not path.is_file():
            raise Stop(f'{key}: no such file: {path} (write @@ for a text that starts with @)', 2)
        raw = path.read_text(encoding='utf-8-sig')
    if kinds and kinds <= {'string', 'null'}:
        return raw
    try:
        return json.loads(raw)
    except ValueError:
        if 'array' in kinds and 'string' not in kinds and not raw.lstrip().startswith('['):
            return [raw]
        if kinds and 'string' not in kinds:
            raise Stop(f'{key}: expected {" or ".join(sorted(kinds))}, got: {raw[:80]}', 2) from None
        return raw


def fields_of(words, given, schema, defs, who):
    """key=value words and the --json object as one checked dictionary."""
    known, result = schema.get('properties', {}), dict(given or {})
    for word in words:
        key, mark, raw = word.partition('=')
        if not mark:
            raise Stop(f'{who}: write fields as key=value, got: {word}', 2)
        result[key] = (key, raw)
    for key, value in result.items():
        if known and key not in known:
            close = difflib.get_close_matches(key, known, 3)
            raise Stop(f'{who}: no field "{key}". ' + ('Did you mean ' + ', '.join(close) + '?' if close else 'Fields: ' + ', '.join(known)), 2)
        if isinstance(value, tuple):
            result[key] = value_of(value[1], known.get(key, {}), defs, key)
        elif isinstance(value, str) and types(known.get(key, {}), defs)[1]:
            result[key] = value_of(value, known[key], defs, key)
    missing = [k for k in schema.get('required', []) if k not in result]
    if 'request_id' in missing:
        result['request_id'] = 'spark-' + uuid.uuid4().hex[:20]
        missing.remove('request_id')
    if missing:
        raise Stop(f'{who}: missing ' + ', '.join(missing), 2)
    return result


def describe(schema, defs, indent='  '):
    lines = []
    for key, field in schema.get('properties', {}).items():
        kinds, upload, allowed = types(field, defs)
        text = 'a local file' if upload else '|'.join(map(str, allowed)) or ' or '.join(sorted(kinds)) or 'object'
        if key in schema.get('required', []):
            text += ', required' + (' (made by Spark when left out)' if key == 'request_id' else '')
        elif 'default' in field:
            text += ', default ' + json.dumps(field['default'], ensure_ascii=False)
        lines.append(f'{indent}{key}: {text}')
        inner = field.get('items', field)
        inner = defs.get(inner.get('$ref', '').split('/')[-1], {})
        if inner.get('properties') and not upload and len(indent) < 6:
            lines += describe(inner, defs, indent + '  ')
    return lines


# ---------------------------------------------------------------- Ember

def python_of(root):
    return root / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def installed(root):
    return (root / 'ember_video/gateway.py').is_file() and python_of(root).is_file()


def find_root(chosen):
    for place in (chosen, os.environ.get('EMBER_ROOT')):
        if place:
            if not installed(Path(place)):
                raise Stop(f'No installed Ember in {place}', 2)
            return Path(place).resolve()
    if installed(HERE):
        return HERE
    if os.name == 'nt':  # Spark outside an installation: use the Ember that runs now
        script = "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\").CommandLine"
        seen = subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], capture_output=True, text=True, errors='replace').stdout
        for line in seen.splitlines():
            hit = re.search(r'([A-Za-z]:[^"]*?)[\\/]ember_video[\\/](run_audio|gateway|panel)\.py', line)
            place = hit and Path(hit[1][hit[1].rfind(':') - 1:])
            if place and installed(place):
                return place
    raise Stop('Ember was not found. Put Spark in the Ember folder, or give --root DIR.', 2)


def installing():
    """A running setup replaces files that the services would hold open."""
    import psutil
    for process in psutil.process_iter(['name', 'cmdline']):
        words = process.info['cmdline'] or []
        if (process.info['name'] or '').startswith('EmberVideo-Setup') or any(re.search(r'(^|[\\/])online_setup\.py$', w) for w in words):
            return True
    return False


class Ember:
    studio = None  # tests put the studio here instead of a running service

    def __init__(self, root, local):
        self.root, self.local, self.allowed = root, local, False
        self._gateway = self._spec = self._panel = None
        self.ready = False
        sys.path[:0] = [str(root), str(root / 'scripts')]
        os.environ['EMBER_MCP_TRANSPORT'] = 'stdio'  # the rights of the person at this computer; no OAuth
        with contextlib.redirect_stdout(sys.stderr):
            from ember_video import config, i18n, audio_client
            i18n.language.set('en')
            config.PUBLIC = 'http://127.0.0.1:8893'
        self.audio, self.data = config.AUDIO, config.HOME
        base = os.environ.get('LOCALAPPDATA')
        self.folder = Path(os.environ.get('EMBER_SPARK_HOME') or (Path(base) / 'EmberVideo/Spark' if base else config.HOME / 'spark'))
        self._send = audio_client.request
        audio_client.request = self.tool_request

    # -- services
    def answers(self):
        import httpx
        try:
            with httpx.Client(timeout=5, trust_env=False) as client:
                return client.get(self.audio + '/models').status_code == 200
        except httpx.HTTPError:
            return False

    def start(self, names=SERVICES):
        """Start outside this process tree, so the services stay when the terminal or the assistant that ran Spark ends."""
        if installing():
            raise Stop('Ember is being installed or updated now. Nothing was started. Try again when setup has ended and its window is closed.')
        if os.name == 'nt':
            quoted = subprocess.list2cmdline([str(python_of(self.root)), '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--root', str(self.root), '_start', *names])
            script = ("$s=New-CimInstance -ClientOnly -ClassName Win32_ProcessStartup -Property @{ShowWindow=[uint16]0};"
                      "$r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments "
                      "@{CommandLine=$env:SPARK_COMMAND;CurrentDirectory=$env:SPARK_ROOT;ProcessStartupInformation=$s};exit $r.ReturnValue")
            run = subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], capture_output=True, text=True, errors='replace',
                                 env={**os.environ, 'SPARK_COMMAND': quoted, 'SPARK_ROOT': str(self.root)})
            if run.returncode:
                raise Stop('Windows did not start the services: ' + run.stderr.strip()[:300])
        else:
            self.start_here(names)
        end = time.monotonic() + 90
        while time.monotonic() < end:
            states = self.services()
            if all(states.get(n, {}).get('running') for n in names) and ('voice_service' not in names or self.answers()):
                return {n: 'running' for n in names}
            time.sleep(.5)
        raise Stop('The services did not become ready in 90 seconds. See .tools/services/*.log in the Ember folder.')

    def start_here(self, names):
        from ember_video import manage
        return manage.start_selected(list(names))

    def services(self):
        import local_services
        return local_services.status()

    def ensure(self):
        if self.ready:
            return
        if not self.answers():
            if 'EMBER_AUDIO_URL' in os.environ:
                raise Stop('Nothing answers at ' + self.audio)
            note('Ember is not running; starting its local services ...')
            self.start()
        elif 'EMBER_AUDIO_URL' not in os.environ:
            import local_services
            if local_services.process('voice_service') is None:
                note('Note: the service that answers was not started by this installation: ' + str(self.root))
        self.ready = True

    # -- rules applied to every request, also inside MCP tools
    def check(self, method, path, data=None):
        if self.local and (online(method, path) or links(data if isinstance(data, dict) else {})):
            raise Stop(f'Blocked by --local: {clean(path)} needs the internet.', 3)
        why = None if self.allowed else question(method, path, data)
        if why:
            raise Stop(f'Not done: {why}. Ask the person, then run it again with --yes.', 3)

    def remember(self, method, path):
        """Keep the former state of whatever is about to change, so a mistake can be put back."""
        parts = clean(path).strip('/').split('/')
        if method == 'GET' or {'jobs', 'cancel', 'sync', 'sessions', 'retry', 'preview', 'frame', 'actions'} & set(parts):
            return
        ids = [p for p in parts[1:]]
        for length in range(len(parts), 0, -1):
            place = '/' + '/'.join(parts[:length])
            found = self.match('GET', place)
            if not found or online('GET', place):
                continue
            reply = self.http('GET', place, where=found[2])
            if reply.status_code != 200 or 'json' not in reply.headers.get('content-type', ''):
                continue
            state = reply.json()
            if isinstance(state, list):
                state = next((row for row in state if isinstance(row, dict) and row.get('id') in ids), None)
            if isinstance(state, dict):
                folder = self.folder / 'before'
                folder.mkdir(parents=True, exist_ok=True)
                name = time.strftime('%Y%m%d-%H%M%S-') + re.sub(r'[^A-Za-z0-9]+', '-', '-'.join(parts))[:80] + '-' + uuid.uuid4().hex[:4] + '.json'
                (folder / name).write_text(json.dumps(dict(request=f'{method} {clean(path)}', read_from=place, before=state), ensure_ascii=False, indent=1), encoding='utf-8')
            return

    def tool_request(self, path, data=None, **options):
        """Ember's own HTTP helper, with the rules above and with local files where a chat would send an address."""
        method = 'GET' if data is None else 'POST'
        address = next((data[k] for k in ('download_url', 'url') if isinstance(data, dict) and str(data.get(k, '')).startswith(LOCAL_FILE)), None)
        if address:
            return self.local_upload(path, data, Path(address[len(LOCAL_FILE):]))
        self.check(method, path, data)
        self.remember(method, path)
        return self._send(path, data, **options)

    def local_upload(self, path, data, file):
        """The interface's upload for the same thing. Nothing leaves the computer."""
        rest = {k: v for k, v in data.items() if k not in ('download_url', 'url')}
        if path == '/media/assets/import':
            target, form = '/media/assets', {}
        elif path == '/voice-designer/chat-file':
            target, form = '/voices', dict(rest, mode='extended')
        elif path == '/dubbing':
            # Unlike an address, every upload makes a new dubbing project.
            target, form = '/dubbing/upload', dict(spec=json.dumps({k: v for k, v in rest.items() if k != 'request_id'}, ensure_ascii=False))
        else:
            raise RuntimeError(f'{path} takes only an address. For a local file use the interface action: spark.py routes upload')
        with file.open('rb') as stream:
            reply = self.http('POST', target, data=form, files={'file': (file.name, stream)})
        if reply.status_code >= 400:
            raise RuntimeError(self.reason(reply))
        return reply.json()

    # -- interface actions
    def http(self, method, path, *, where='studio', **options):
        import httpx
        headers = {'X-Ember-Request': '1', 'X-Ember-Language': 'en'}
        app = self.panel()[1] if where == 'hub' else self.studio
        if app:  # the control center runs inside Spark, so it works while its page is closed
            async def ask():
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app, raise_app_exceptions=False), base_url='http://testserver', timeout=900) as client:
                    return await client.request(method, path, headers=headers, **options)
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(1) as pool:  # a tool that asks for this is already inside an event loop
                return pool.submit(asyncio.run, ask()).result()
        with httpx.Client(timeout=httpx.Timeout(900, connect=10), trust_env=False) as client:
            return client.request(method, self.audio + path, headers=headers, **options)

    def panel(self):
        if self._panel is None:
            with contextlib.redirect_stdout(sys.stderr):
                from ember_video.panel import app
            self._panel = (app.openapi(), app)
        return self._panel

    def spec(self):
        """{'studio': OpenAPI, 'hub': OpenAPI}, straight from the running code."""
        if self._spec is None:
            self.ensure()
            reply = self.http('GET', '/openapi.json')
            if reply.status_code != 200:
                raise Stop('The studio did not describe its actions (openapi.json).')
            self._spec = {'studio': reply.json(), 'hub': self.panel()[0]}
        return self._spec

    def routes(self):
        for where, spec in self.spec().items():
            for path, methods in spec['paths'].items():
                if re.search(r'\.(js|css)$', path):
                    continue
                for method, action in methods.items():
                    yield method.upper(), path, where, action

    def match(self, method, path):
        """(template, action, where, values in the path) for a real or a template path."""
        path, best = clean(path), None
        for m, template, where, action in self.routes():
            if m != method:
                continue
            if template == path:
                return template, action, where, {}
            pattern = re.sub(r'\\{(\w+)\\}', r'(?P<\1>[^/]+)', re.escape(template))
            hit = re.fullmatch(pattern, path)
            if hit and '{' not in path and (best is None or template.count('{') < best[0].count('{')):
                best = (template, action, where, hit.groupdict())
        return best

    def body_schema(self, action, where):
        content = (action.get('requestBody') or {}).get('content') or {}
        kind = next(iter(content), '')
        defs = self.spec()[where].get('components', {}).get('schemas', {})
        schema = content.get(kind, {}).get('schema', {})
        if '$ref' in schema:
            schema = defs.get(schema['$ref'].split('/')[-1], {})
        return kind, schema, defs

    @staticmethod
    def reason(reply):
        try:
            detail = reply.json().get('detail')
        except (ValueError, AttributeError):
            detail = None
        if isinstance(detail, list):
            detail = '; '.join('.'.join(map(str, d.get('loc', []))) + ': ' + str(d.get('msg')) for d in detail if isinstance(d, dict))
        return f'{detail or "the request failed"} (HTTP {reply.status_code})'

    def action(self, method, path, words, given, out):
        path, _, query = path.partition('?')
        found = self.match(method, path)
        if not found:
            close = difflib.get_close_matches(clean(path), {p for _, p, _, _ in self.routes()}, 4, .5)
            raise Stop(f'No interface action {method} {clean(path)}.' + (' Close: ' + ', '.join(close) if close else ' See: spark.py routes'), 2)
        template, action, where, _ = found
        kind, body, defs = self.body_schema(action, where)
        places = {p['name']: p for p in action.get('parameters', []) if p['in'] in ('path', 'query')}
        filled = '{' not in path
        places = {k: p for k, p in places.items() if p['in'] == 'query' or not filled}
        schema = dict(properties={**body.get('properties', {}), **{k: p['schema'] for k, p in places.items()}},
                      required=[*body.get('required', []), *(k for k, p in places.items() if p.get('required'))])
        if body and not body.get('properties'):  # a free-form body, as in some control center actions
            schema = dict(required=schema['required'])
        fields = fields_of(words, given, schema, defs, f'{method} {template}')
        real, params = clean(path), dict(p.split('=', 1) for p in query.split('&') if '=' in p)
        for key, place in places.items():
            if key in fields:
                value = fields.pop(key)
                if place['in'] == 'path':
                    from urllib.parse import quote
                    real = real.replace('{' + key + '}', quote(str(value), safe=''))
                elif value is not None:
                    params[key] = str(value).lower() if isinstance(value, bool) else value
        self.check(method, real, fields)
        if where == 'hub' and method == 'POST' and (real == '/start-selected' or re.fullmatch(r'/service/\w+/start', real)):
            names = fields.get('services') or [real.split('/')[2]]
            if real != '/start-selected' and names[0] in ('image_video_service',):
                pass  # only a switch in a file
            else:
                if 'video_relay' in names:
                    self.check('POST', '/service/video_relay/start')
                return self.start(names)
        self.remember(method, real)
        options = dict(params=params) if params else {}
        opened = []
        try:
            if 'multipart' in kind or 'urlencoded' in kind:
                files, data = [], {}
                for key, value in fields.items():
                    if isinstance(value, Path):
                        opened.append(value.open('rb'))
                        files.append((key, (value.name, opened[-1], mimetypes.guess_type(value.name)[0] or 'application/octet-stream')))
                    else:
                        data[key] = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
                options.update(data=data)
                if files:
                    options.update(files=files)
            elif method != 'GET':
                options.update(json=fields)
            reply = self.http(method, real, where=where, **options)
        finally:
            for stream in opened:
                stream.close()
        if reply.status_code >= 400:
            raise Stop(self.reason(reply) + offline_note(online(method, real)))
        return self.content(reply, out, clean(real).strip('/').replace('/', '-') or 'page')

    def content(self, reply, out, name):
        kind = reply.headers.get('content-type', '').split(';')[0]
        if kind.endswith('json') and not out:
            return reply.json() if reply.content else {}
        return self.keep(reply.content, out, name, kind)

    def keep(self, data, out, name, kind):
        suffix = {'audio/wav': '.wav', 'audio/x-wav': '.wav', 'image/jpeg': '.jpg', 'application/x-subrip': '.srt', 'text/html': '.html'}.get(kind) or mimetypes.guess_extension(kind) or '.bin'
        path = Path(out) if out else self.folder / 'files' / (re.sub(r'[^\w.-]+', '-', name)[-90:] + '-' + uuid.uuid4().hex[:6] + suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open('xb') as stream:
                stream.write(data)
        except FileExistsError:
            raise Stop(f'{path} already exists; nothing was written. Choose another name.', 2) from None
        return dict(file=str(path.resolve()), bytes=len(data), type=kind)

    # -- MCP tools
    def gateway(self):
        if self._gateway is None:
            with contextlib.redirect_stdout(sys.stderr):
                from ember_video import gateway, media_download
            remote = media_download.download

            def download(url, *, destination=None, limit=20 * 1024 * 1024):
                if not str(url).startswith(LOCAL_FILE):
                    return remote(url, destination=destination, limit=limit)
                data = Path(url[len(LOCAL_FILE):]).read_bytes()
                if len(data) > limit:
                    raise ValueError(f'The file is larger than {limit // 1024 // 1024} MB')
                if destination is None:
                    return data
                destination.write_bytes(data)
                return len(data)
            media_download.download = download
            self._gateway = gateway
            import logging
            logging.getLogger('httpx').setLevel(logging.WARNING)
        return self._gateway

    def tools(self):
        return {tool.name: tool for tool in asyncio.run(self.gateway().mcp.list_tools())}

    def tool_online(self, tool):
        if tool.annotations and tool.annotations.openWorldHint:
            return True
        import inspect
        try:
            source = inspect.getsource(self.gateway().mcp._tool_manager.get_tool(tool.name).fn)
        except (OSError, TypeError, AttributeError):
            return False
        paths = re.findall(r"request\(f?['\"](/[^'\"?{]*)", source)
        return any(online(m, p + tail) for p in paths for m in ('GET', 'POST') for tail in (('x',) if p.endswith('/') else ('', '/x'))) or bool(re.search(r'youtube_url|download_url:str', source))

    @staticmethod
    def tool_asks(tool, fields):
        """The tool's own description of itself decides first; its requests are checked again one by one."""
        marks = tool.annotations
        if not marks or marks.readOnlyHint:
            return None
        if marks.destructiveHint:
            action = fields.get('action', (tool.inputSchema['properties'].get('action') or {}).get('default'))
            if action is None or str(action) not in GENTLE_ACTIONS:
                return 'Ember marks this tool as one that can remove things'
        if marks.openWorldHint and not any(isinstance(v, Path) for v in fields.values()):
            return 'it downloads, or sends something outside this computer'
        return None

    def tool(self, name, words, given):
        tools = self.tools()
        if name not in tools:
            close = difflib.get_close_matches(name, [*tools, *COMMANDS], 4, .5)
            raise Stop(f'No command or tool "{name}".' + (' Close: ' + ', '.join(close) if close else ' See: spark.py tools'), 2)
        tool = tools[name]
        defs = tool.inputSchema.get('$defs', {})
        fields = fields_of(words, given, tool.inputSchema, defs, name)
        why = self.tool_asks(tool, fields)
        remote = bool(tool.annotations and tool.annotations.openWorldHint and not any(isinstance(v, Path) for v in fields.values()))
        if self.local and (remote or links(fields)):
            raise Stop(f'Blocked by --local: {name} needs the internet.', 3)
        if not why and links(fields):
            why = 'it downloads ' + ', '.join(links(fields))
        if why and not self.allowed:
            raise Stop(f'Not done: {name}: {why}. Ask the person, then run it again with --yes.', 3)
        for key, value in fields.items():
            if isinstance(value, Path):  # the same file counts as the same upload, as in a chat
                with value.open('rb') as stream:
                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                fields[key] = dict(download_url=LOCAL_FILE + str(value), file_id='local-' + digest, file_name=value.name,
                                   mime_type=mimetypes.guess_type(value.name)[0] or '')
        self.ensure()
        try:
            result = asyncio.run(self.gateway().mcp.call_tool(name, fields))
        except Exception as error:
            cause = error
            while cause is not None and not isinstance(cause, Stop):
                cause = cause.__cause__ or cause.__context__
            if cause:
                raise cause from None
            text = re.sub(r'^Error executing tool \w+: ', '', str(error))
            raise Stop((text or type(error).__name__) + offline_note(remote or self.tool_online(tool) and not tool.annotations.openWorldHint)) from None
        return self.tool_result(result, name)

    def tool_result(self, result, name):
        content = getattr(result, 'content', result)
        if isinstance(content, tuple):
            content, structured = content
            if isinstance(structured, dict):
                return structured['result'] if set(structured) == {'result'} else structured
        if isinstance(content, dict):
            return content
        import base64
        seen = []
        for part in content:
            if getattr(part, 'type', '') == 'text':
                try:
                    seen.append(json.loads(part.text))
                except ValueError:
                    seen.append(part.text)
            elif hasattr(part, 'data'):
                seen.append(self.keep(base64.b64decode(part.data), None, name, part.mimeType))
        return seen[0] if len(seen) == 1 else seen

    # -- jobs of every kind
    def peek(self, path):
        """The JSON at this path, or None; a large file behind it is not read."""
        import httpx
        if self.studio:
            reply = self.http('GET', path)
            return reply.json() if reply.status_code == 200 and 'json' in reply.headers.get('content-type', '') else None
        with httpx.Client(timeout=30, trust_env=False) as client, client.stream('GET', self.audio + path, headers={'X-Ember-Language': 'en'}) as reply:
            if reply.status_code == 200 and 'json' in reply.headers.get('content-type', ''):
                reply.read()
                return reply.json()

    def job(self, ident):
        """(path, state) of the job with this id, whichever part of Ember owns it."""
        self.ensure()
        ident = job_id(ident)
        if not re.fullmatch(r'[\w-]{8,80}', ident):
            raise Stop('This is not a job id: ' + ident[:80], 2)
        seen = []
        for method, template, where, _ in self.routes():
            if method == 'GET' and where == 'studio' and re.fullmatch(r'[^{]+/\{\w+\}', template) and not online('GET', template.replace('{', '').replace('}', '')):
                seen.append(re.sub(r'\{\w+\}', ident, template))
        for path in sorted(seen, key=lambda p: 'jobs' not in p):
            state = self.peek(path)
            if isinstance(state, dict) and isinstance(state.get('status'), str):
                return path, state
        raise Stop('No job with this id: ' + ident)

    def wait(self, ident, timeout):
        path, state = self.job(ident)
        end, last = time.monotonic() + timeout, None
        while state['status'] in ACTIVE:
            now = ' '.join(str(state[k]) for k in ('status', 'stage', 'phase', 'progress') if state.get(k) not in (None, ''))
            if now != last:
                note(now)
                last = now
            if time.monotonic() > end:
                raise Stop(f'Still {state["status"]} after {timeout:g} seconds; run wait again. Nothing was stopped.', 4)
            time.sleep(1.5)
            reply = self.http('GET', path)
            if reply.status_code != 200:
                raise Stop(self.reason(reply))
            state = reply.json()
        if state['status'] in FAILED:
            raise Stop(f'The job ended as {state["status"]}. {state.get("error") or ""}'.strip())
        return state

    def save(self, ident, out, kind):
        path, state = self.job(ident)
        offered = {}
        for method, template, where, action in self.routes():
            if method != 'GET' or where != 'studio':
                continue
            own, parts = path.split('/'), template.split('/')
            tail = parts[len(own):]
            if not 1 <= len(tail) <= 2 or any(a != b and not b.startswith('{') for a, b in zip(own, parts)):
                continue
            if tail[-1].startswith('{'):
                name = tail[-1].strip('{}')
                allowed = next((types(p['schema'], {})[2] for p in action.get('parameters', []) if p['name'] == name), [])
                for choice in allowed:
                    offered[choice] = '/'.join([path, *tail[:-1], choice])
            elif not any('{' in part for part in tail):
                offered[tail[-1]] = path + '/' + '/'.join(tail)
        picked = kind or next((k for k in ('video', 'output', 'audio', 'image', 'file') if k in offered), None)
        if picked not in offered:
            raise Stop('This job offers: ' + (', '.join(offered) or 'no files'), 2)
        tries = [picked] if kind else [picked, *(k for k in ('output', 'audio', 'image') if k in offered and k != picked)]
        for name in tries:
            reply = self.http('GET', offered[name])
            if reply.status_code == 200:
                return self.keep(reply.content, out, '', reply.headers.get('content-type', '').split(';')[0])
        raise Stop(f'{self.reason(reply)}. The job is {state["status"]}; it can offer: ' + ', '.join(offered))


def job_id(value):
    """An id, or a whole earlier result that holds one."""
    try:
        row = json.loads(value)
    except ValueError:
        return value
    if isinstance(row, dict):
        return str(next((row[k] for k in ('job_id', 'video_job_id', 'id') if row.get(k)), ''))
    return value


# ---------------------------------------------------------------- commands

def split_flags(words):
    flags, rest = {}, []
    words = list(words)
    while words:
        word = words.pop(0)
        if word in ('--yes', '--local', '--full'):
            flags[word[2:]] = True
        elif word in ('--json', '--out', '--root', '--timeout', '--size'):
            if not words:
                raise Stop(word + ' needs a value', 2)
            flags[word[2:]] = words.pop(0)
        elif word.startswith('--'):
            raise Stop('Unknown option ' + word, 2)
        else:
            rest.append(word)
    return flags, rest


def shown(words, *texts):
    text = ' '.join(texts).casefold()
    return all(w.casefold() in text for w in words)


def c_status(e, words, flags):
    up = e.answers()
    result = dict(version=(e.root / 'VERSION').read_text(encoding='utf-8').strip(), folder=str(e.root), data=str(e.data),
                  studio_answers=up, services={k: 'running' if v.get('running') else 'stopped' if v.get('installed') else 'not installed' for k, v in e.services().items()},
                  windows_internet=connected(), local_only=e.local)
    if up:
        reply = e.http('GET', '/activity/data', params=dict(limit=50))
        if reply.status_code == 200:
            result['running_jobs'] = [{k: j.get(k) for k in ('id', 'source', 'name', 'status', 'progress') if j.get(k) is not None}
                                      for j in reply.json().get('jobs', []) if j.get('status') in ACTIVE]
    return result


def c_tools(e, words, flags):
    lines = []
    for name, tool in e.tools().items():
        if not shown(words, name, tool.description or ''):
            continue
        marks = tool.annotations
        kind = 'reads' if marks and marks.readOnlyHint else 'asks' if marks and (marks.destructiveHint or marks.openWorldHint) else 'changes'
        need = tool.inputSchema.get('required', [])
        fields = ' '.join(k if k in need else f'[{k}]' for k in tool.inputSchema.get('properties', {}))
        if any(types(f, tool.inputSchema.get('$defs', {}))[1] for f in tool.inputSchema.get('properties', {}).values()):
            kind, far = 'changes, from a local file', False
        else:
            far = e.tool_online(tool)
        lines.append(f'{name} ({kind}{", internet" if far else ""}) {fields}'.rstrip())
    return '\n'.join(lines + [f'{len(lines)} tools. Fields in [ ] are optional. Details: spark.py help NAME']) if lines else 'No tool matches. Try: spark.py routes ' + ' '.join(words)


def c_routes(e, words, flags):
    lines = []
    for method, path, where, action in e.routes():
        kind, schema, defs = e.body_schema(action, where)
        fields = [p['name'] for p in action.get('parameters', []) if p['in'] == 'query'] + list(schema.get('properties', {}))
        if shown(words, method, path, action.get('summary', ''), *fields):
            marks = [m for m, on in (('asks', question(method, path)), ('internet', online(method, re.sub(r'[{}]', '', path)))) if on]
            lines.append(f'{method} {path.strip("/") or "/"}{" (" + ", ".join(marks) + ")" if marks else ""} {" ".join(fields)}'.rstrip())
    return '\n'.join(lines + [f'{len(lines)} interface actions. Details: spark.py help METHOD PATH'])


def c_help(e, words, flags):
    if not words:
        return __doc__.strip()
    if words[0].lower() in METHODS and len(words) > 1:
        method = words[0].upper()
        found = e.match(method, words[1])
        if not found:
            raise Stop(f'No interface action {method} {clean(words[1])}', 2)
        template, action, where, _ = found
        kind, schema, defs = e.body_schema(action, where)
        lines = [f'{method} {template}  ({action.get("summary", "")}; {"control center" if where == "hub" else "studio"})']
        lines += [f'  {p["name"]}: in the {p["in"]}' + (', required' if p.get('required') else '') for p in action.get('parameters', []) if p['in'] != 'header']
        return '\n'.join(lines + describe(schema, defs) + (['  any fields, as JSON'] if kind and not schema.get('properties') else []))
    tools = e.tools()
    if words[0] not in tools:
        close = difflib.get_close_matches(words[0], tools, 4, .5)
        raise Stop(f'No tool "{words[0]}".' + (' Close: ' + ', '.join(close) if close else ''), 2)
    tool = tools[words[0]]
    return '\n'.join([tool.name, tool.description or '', *describe(tool.inputSchema, tool.inputSchema.get('$defs', {}))])


PROMPT = """You can control Ember Video, a video, narration and dubbing studio on my Windows computer, through a local command called Spark. It can do everything Ember's MCP server can do and everything I can do in Ember's interface. It is not MCP and there is nothing to connect.

HOW TO RUN IT (PowerShell)
{command} status
The examples below write this as: spark status

WHICH CASE ARE YOU?
A. You can run commands on this computer: run them yourself and read the output.
B. You cannot: give me one PowerShell block at a time, complete and ready to paste, and ask me to paste back what it printed. In the first block define a short name for the window:
function spark {{ {command} @args }}
Never say that something was done, and never invent an ID or a result, before you have seen the output.

HOW TO WORK
- spark status: is Ember running, and what is it doing. Spark starts Ember's local services when they are needed.
- spark tools WORDS finds a tool, and spark help NAME shows its fields. Look at help before you use a tool for the first time.
- spark routes WORDS finds actions of the interface that have no tool, and spark help POST PATH shows their fields.
- spark guide prints Ember's own instructions for making videos. Read it before you make or change a video.
- Run a tool as: spark NAME key=value key="value with spaces". IDs come from earlier output. Leave out request_id; Spark makes one.
- Put long text, and text with quotation marks, in a UTF-8 file and write text=@C:/path/text.txt. For many fields use --json C:/path/fields.json.
- Making audio, video, pictures or a dub starts a job and returns its ID. Then: spark wait ID --timeout 90 (exit code 4 means still working, so run it again), and spark save ID C:/path/result.mp4 to get the file.
- A local file is given as a path, for example file=C:/path/voice.wav.
- spark run PLAN.txt does many steps in one call. spark help explains plans and the rest.

RULES
- Ask me before anything that deletes, archives, publishes, replies, shares, connects an account or downloads. Spark refuses these with exit code 3 until --yes is added. Add --yes only after I agreed to that exact step.
- Do not change my settings or voices unless I asked. Read the present values first.
- Everything works without internet except what is marked internet below. With --local Spark refuses those steps.
- If a command fails, show me the error and do not repeat it blindly: a job may already be running.
- Answer me in the language I write in.

TOOLS OF THIS EMBER, VERSION {version} (required fields first, optional ones in [ ])
{tools}

Start with: spark status. Then ask me what I want to make.
"""


def c_prompt(e, words, flags):
    """Made from this installation, so it always names the tools that Ember really has. Needs no running service."""
    command = f'& "{python_of(e.root)}" -B "{HERE / "spark.py"}"'
    return PROMPT.format(command=command, version=(e.root / 'VERSION').read_text(encoding='utf-8').strip(), tools=c_tools(e, [], flags).rsplit('\n', 1)[0])


def c_guide(e, words, flags):
    return e.gateway().mcp.instructions or 'This version of Ember has no instructions.'


def c_wait(e, words, flags):
    need(words, 1, 'wait ID [--timeout SECONDS]')
    try:
        seconds = float(flags.get('timeout', 3600))
    except ValueError:
        raise Stop('--timeout needs a number of seconds', 2) from None
    return e.wait(words[0], seconds)


def c_save(e, words, flags):
    need(words, 2, 'save ID FILE [KIND]')
    return e.save(words[0], words[1], words[2] if len(words) > 2 else None)


def page(e, name):
    name = plain(name)
    if re.match(r'https?://', name):
        return name
    if name in ('hub', 'panel'):
        return 'http://127.0.0.1:8892/'
    return e.audio + '/' + name.lstrip('/')


def c_open(e, words, flags):
    address = page(e, words[0] if words else '')
    outside = not re.match(r'http://127\.0\.0\.1[:/]', address)
    if outside and e.local:
        raise Stop('Blocked by --local: ' + address, 3)
    if ':8892' in address and not e.services()['video_panel']['running']:
        e.start(['video_panel'])
    elif not outside:
        e.ensure()
    import webbrowser
    webbrowser.open(address)
    return dict(opened=address)


def c_shot(e, words, flags):
    need(words, 2, 'shot PAGE FILE [--size 1366x900]')
    address, out = page(e, words[0]), Path(words[1]).resolve()
    size = re.fullmatch(r'(\d{3,4})x(\d{3,4})', flags.get('size', '1366x900'))
    if not size or not re.match(r'http://127\.0\.0\.1[:/]', address):
        raise Stop('shot takes a page of Ember and a size such as 1366x900', 2)
    if int(size[1]) < 500:  # a browser window is not narrower; the page would be cut, not rearranged
        raise Stop('shot needs a width of 500 or more', 2)
    if out.exists():
        raise Stop(f'{out} already exists; nothing was written.', 2)
    if ':8892' not in address:
        e.ensure()
    places = [Path(os.environ.get(k, '')) / tail for k in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA')
              for tail in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe') if os.environ.get(k)]
    browser = next((p for p in places if p.is_file()), None)
    if not browser:
        raise Stop('shot needs Microsoft Edge or Google Chrome')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        try:
            subprocess.run([str(browser), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--disable-background-networking',
                            '--disable-component-update', '--disable-sync', '--virtual-time-budget=6000', f'--window-size={size[1]},{size[2]}',
                            f'--user-data-dir={profile}', f'--screenshot={out}', address], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        except subprocess.TimeoutExpired:
            pass
    if not out.is_file():
        raise Stop('The browser made no picture of ' + address)
    return dict(file=str(out), page=address)


def c_start(e, words, flags):
    if 'video_relay' in words:
        e.check('POST', '/service/video_relay/start')
    return e.start(words or SERVICES)


def c_stop(e, words, flags):
    from ember_video import manage
    result = {}
    for name in words or ('video_gateway', 'voice_service'):
        try:
            manage.control_one(name, 'stop')
            result[name] = 'stopped'
        except ValueError as error:
            raise Stop(f'{name}: {str(error).replace("_", " ")}. ' + (f'Already stopped: {", ".join(result)}' if result else 'Nothing was stopped.')) from None
    e.ready = False
    return result


def c_before(e, words, flags):
    folder = e.folder / 'before'
    if words:
        path = folder / Path(words[0]).name
        if not path.is_file():
            raise Stop('No such record: ' + words[0], 2)
        return json.loads(path.read_text(encoding='utf-8'))
    rows = sorted(folder.glob('*.json'), reverse=True)[:30]
    return dict(folder=str(folder), newest_first=[p.name for p in rows])


def need(words, count, usage):
    if len(words) < count:
        raise Stop('Usage: spark.py ' + usage, 2)


COMMANDS = dict(prompt=c_prompt, guide=c_guide, status=c_status, tools=c_tools, routes=c_routes, help=c_help, wait=c_wait, save=c_save, open=c_open, shot=c_shot,
                start=c_start, stop=c_stop, before=c_before)


def read_json(place):
    try:
        data = json.loads(sys.stdin.read() if place == '-' else Path(place).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as error:
        raise Stop(f'--json: {error}', 2) from None
    if not isinstance(data, dict):
        raise Stop('--json needs one JSON object', 2)
    return data


def one(e, words, flags):
    """Run one command. --yes counts for this command only."""
    e.allowed = bool(flags.get('yes'))
    before, e.local = e.local, e.local or bool(flags.get('local'))
    try:
        name, rest = words[0], words[1:]
        given = read_json(flags['json']) if 'json' in flags else None
        if name in COMMANDS:
            return COMMANDS[name](e, rest, flags)
        if name.lower() in METHODS:
            need(rest, 1, 'get|post|put|patch|delete PATH key=value ...')
            return e.action(name.upper(), rest[0], rest[1:], given, flags.get('out'))
        result = e.tool(name, rest, given)
        if flags.get('out'):
            return e.keep(json.dumps(result, ensure_ascii=False, indent=1).encode(), flags['out'], '', 'application/json')
        return result
    finally:
        e.allowed, e.local = False, before


def text_of(result):
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=None, default=str)


def emit(e, result, full, limit=8000):
    text = text_of(result)
    if full or len(text) <= limit:
        print(text, flush=True)
        return
    folder = e.folder / 'files'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:4] + ('.txt' if isinstance(result, str) else '.json'))
    path.write_text(text, encoding='utf-8')
    print(text[:limit // 2] + f'\n... {len(text)} characters; whole: {path} (or add --full)', flush=True)


def fill(word, results):
    """$name and $name.field.0 from earlier steps."""
    def put(hit):
        name, *keys = hit[1].split('.')
        if name not in results:
            raise Stop(f'No earlier step is called "{name}" ({hit[0]}); write $$ for a dollar sign', 2)
        value = results[name]
        for key in keys:
            try:
                value = value[int(key)] if isinstance(value, list) else value[key]
            except (KeyError, IndexError, ValueError, TypeError):
                raise Stop(f'{hit[0]}: the result of "{name}" has no "{key}"', 2) from None
        if not isinstance(value, str):
            return json.dumps(value, ensure_ascii=False)
        return json.dumps(value, ensure_ascii=False)[1:-1] if inside else value
    inside = re.match(r'\w+=[\[{]', word)  # a text put inside JSON keeps the JSON valid
    parts = word.split('$$')
    return '$'.join(re.sub(r'\$([A-Za-z_]\w*(?:\.\w+)*)', put, p) for p in parts)


def words_of(line):
    """Words of a plan line. "..." keeps spaces; after key= a JSON list or object is taken whole, with its own quotes."""
    words, at = [], 0
    while at < len(line):
        if line[at].isspace():
            at += 1
            continue
        word = ''
        while at < len(line) and not line[at].isspace():
            if line[at] in '[{' and re.fullmatch(r'\w+=', word):
                begun, depth, text = at, 0, False
                while at < len(line):
                    c = line[at]
                    if text and c == '\\':
                        at += 1
                    elif c == '"':
                        text = not text
                    elif not text:
                        depth += (c in '[{') - (c in ']}')
                    at += 1
                    if not depth:
                        break
                if depth:
                    raise Stop('A bracket is not closed: ' + line[begun:begun + 100], 2)
                word += line[begun:at]
            elif line[at] == '"':
                end = line.find('"', at + 1)
                if end < 0:
                    raise Stop('A quotation mark is not closed: ' + line[at:at + 100], 2)
                word += line[at + 1:end]
                at = end + 1
            else:
                word += line[at]
                at += 1
        words.append(word)
    return words


def run_plan(e, place, flags):
    if flags.get('yes'):
        raise Stop('Put --yes on the plan line that needs it, not on the whole plan.', 2)
    text = sys.stdin.read() if place == '-' else Path(place).read_text(encoding='utf-8-sig')
    steps = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if line.strip() and not line.strip().startswith('#')]
    results, begun = dict(new=collections.defaultdict(lambda: uuid.uuid4().hex)), time.time()
    for done, (number, line) in enumerate(steps):
        named = re.match(r'([A-Za-z_]\w*)\s+=\s+(.*)', line)
        name, line = (named[1], named[2]) if named else ('', line)
        try:
            own, words = split_flags(fill(w, results) for w in words_of(line))
            if not words or words[0] == 'run':
                raise Stop('a step is one command or tool', 2)
            result = one(e, words, {**own, 'local': own.get('local') or flags.get('local')})
        except Stop as error:
            raise Stop(f'Line {number} stopped the plan after {done} of {len(steps)} steps: {line[:120]}\n{error}', error.code) from None
        if name:
            results[name] = result
        print(f'[{number}] ', end='')
        emit(e, result, flags.get('full') or own.get('full'), 1500)
    return f'{len(steps)} steps done in {time.time() - begun:.0f}s'


def main(argv):
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        stream.reconfigure(encoding='utf-8')
    try:
        flags, words = split_flags(argv)
        if not words or words == ['help'] or words[0] in ('-h', '/?'):
            print(__doc__.strip())
            return 0
        root = find_root(flags.get('root'))
        if Path(sys.prefix).resolve() != (root / '.venv').resolve():  # Ember's own Python has what Ember needs
            return subprocess.call([str(python_of(root)), '-B', '-X', 'utf8', str(Path(__file__).resolve()), *argv], env={**os.environ, 'EMBER_ROOT': str(root)})
        e = Ember(root, bool(flags.get('local')) or os.environ.get('EMBER_SPARK_LOCAL', '') not in ('', '0'))
        if words[0] == '_start':
            e.start_here(words[1:])
            return 0
        if words[0] == 'run':
            need(words, 2, 'run PLAN.txt')
            print(run_plan(e, words[1], flags))
        else:
            emit(e, one(e, words, flags), flags.get('full') or words[0] in ('prompt', 'guide', 'help'))
        return 0
    except Stop as error:
        note(str(error))
        return error.code
    except OSError as error:
        note(f'{type(error).__name__}: {error}')
        return 1
    except KeyboardInterrupt:
        note('Stopped. Jobs that were already started go on in Ember.')
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
