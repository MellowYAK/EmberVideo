"""Desktop PKCE OAuth and inbox uploads. No Direct Post or implicit publication."""
import hashlib
import html
import json
import re
import secrets
import threading
import time
from urllib.parse import urlencode, urlparse
import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field, SecretStr
from .config import HOME, t
from . import youtube
from pathlib import Path

router = APIRouter(prefix='/social/tiktok')
REDIRECT = 'http://127.0.0.1:8890/social/tiktok/callback'
SCOPES = {'user.info.basic', 'video.upload'}
API = 'https://open.tiktokapis.com/v2/'
lock = threading.RLock()
pending = {}


@router.get('/setup', response_class=HTMLResponse)
def setup():
    def label(key): return html.escape(t(key))
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<link rel="stylesheet" href="/social/tiktok/setup.css"><main><h1>'+label('tiktok_setup')+'</h1><p>'+label('social_tiktok')+'</p>'
        '<form id="config"><label>'+label('tiktok_key')+'<input id="key" autocomplete="off" required></label>'
        '<label>'+label('tiktok_secret')+'<input id="secret" type="password" autocomplete="off" required></label>'
        '<button>'+label('tiktok_save')+'</button></form><button id="connect">'+label('tiktok_connect')+'</button>'
        '<p id="state" role="status"></p><a href="/#social">'+label('tiktok_back')+'</a></main>'
        '<script src="/social/tiktok/setup.js"></script>')


@router.get('/setup.js')
def setup_js(): return FileResponse(Path(__file__).with_name('tiktok-setup.js'),media_type='text/javascript')


@router.get('/setup.css')
def setup_css(): return FileResponse(Path(__file__).with_name('tiktok-setup.css'),media_type='text/css')


@router.get('/messages')
def messages(): return {k:t('tiktok_'+k) for k in ('saved','connected','configure','error')}


def read_secret(name):
    return youtube.read_secret('tiktok-' + name)


def write_secret(name, value):
    youtube.write_secret('tiktok-' + name, value)


def token_name(ident):
    if not re.fullmatch(r'tt_[a-f0-9]{32}', ident):
        raise HTTPException(400, t('invalid'))
    return 'token-' + ident


def channels():
    path = HOME / 'tiktok-channels.json'
    rows = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
    return [r for r in rows if youtube.secret_file('tiktok-' + token_name(r['id'])).exists()]


@router.get('/status')
def status():
    rows = channels()
    return dict(configured=youtube.secret_file('tiktok-client').exists(), connected=bool(rows),
                channels=rows, redirect_uri=REDIRECT, mode='inbox_upload')


class Client(BaseModel):
    client_key: str = Field(min_length=5, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')
    client_secret: SecretStr


@router.post('/configure')
def configure(body: Client):
    if not 5 <= len(body.client_secret.get_secret_value()) <= 500:
        raise HTTPException(400, t('invalid'))
    with lock:
        if channels():
            old = read_secret('client')
            if old['client_key'] != body.client_key:
                raise HTTPException(409, t('tiktok_client_locked'))
        write_secret('client', dict(client_key=body.client_key, client_secret=body.client_secret.get_secret_value()))
    return status()


@router.post('/connect')
def connect():
    if not status()['configured']:
        raise HTTPException(409, t('tiktok_configure'))
    client = read_secret('client')
    verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    with lock:
        for key in list(pending):
            if pending[key][1] < time.time(): pending.pop(key)
        pending[state] = (verifier, time.time() + 600)
    return dict(url='https://www.tiktok.com/v2/auth/authorize/?' + urlencode(dict(
        client_key=client['client_key'], scope=','.join(sorted(SCOPES)), response_type='code',
        redirect_uri=REDIRECT, state=state, code_challenge=hashlib.sha256(verifier.encode()).hexdigest(),
        code_challenge_method='S256')))


def token_request(data):
    try:
        r = httpx.post(API + 'oauth/token/', data=data, timeout=30)
        result = r.json()
        if not r.is_success or result.get('error') or not result.get('access_token'):
            raise ValueError()
        return result
    except (httpx.HTTPError, ValueError):
        raise HTTPException(409, t('tiktok_oauth_failed')) from None


@router.get('/callback', response_class=HTMLResponse)
def callback(state: str = '', code: str = '', error: str = ''):
    with lock:
        flow = pending.pop(state, None)
    if not flow or flow[1] < time.time() or error or not code:
        raise HTTPException(400, t('tiktok_oauth_failed'))
    client = read_secret('client')
    data = token_request(dict(client, code=code, code_verifier=flow[0], redirect_uri=REDIRECT,
                              grant_type='authorization_code'))
    if not SCOPES.issubset(set(data.get('scope', '').split(','))) or not data.get('refresh_token') or not data.get('open_id'):
        raise HTTPException(400, t('tiktok_oauth_failed'))
    try:
        response = httpx.get(API + 'user/info/', params={'fields':'open_id,display_name,avatar_url'},
                             headers={'Authorization':'Bearer ' + data['access_token']}, timeout=30)
        info = response.json()
        user = info.get('data', {}).get('user', {})
        if not response.is_success or info.get('error', {}).get('code') != 'ok' or user.get('open_id') != data['open_id']:
            raise ValueError()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, t('tiktok_api_error')) from None
    ident = 'tt_' + hashlib.sha256(data['open_id'].encode()).hexdigest()[:32]
    row = dict(id=ident, title=user.get('display_name', ident), handle='')
    data['expires_at'] = time.time() + data.get('expires_in', 0)
    with lock:
        rows = [r for r in channels() if r['id'] != ident] + [row]
        write_secret(token_name(ident), data)
        target = HOME / 'tiktok-channels.json'
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        temp.replace(target)
    return '<!doctype html><meta charset="utf-8"><p>' + html.escape(t('tiktok_connected')) + '</p><a href="/#social">' + html.escape(t('tiktok_back')) + '</a>'


def select_channel(ident=''):
    rows = channels()
    if ident:
        for row in rows:
            if row['id'] == ident: return row
    elif len(rows) == 1: return rows[0]
    raise HTTPException(409, t('tiktok_choose_channel'))


def token(ident):
    with lock:
        data = read_secret(token_name(ident))
        if data.get('expires_at', 0) > time.time() + 60: return data['access_token']
        fresh = token_request(dict(read_secret('client'), grant_type='refresh_token', refresh_token=data['refresh_token']))
        if fresh.get('open_id') != data['open_id'] or not SCOPES.issubset(set(fresh.get('scope', '').split(','))):
            raise HTTPException(409, t('tiktok_oauth_failed'))
        data.update(fresh, expires_at=time.time() + fresh.get('expires_in', 0))
        write_secret(token_name(ident), data)
        return data['access_token']


def api(ident, path, data):
    try:
        r = httpx.post(API + path, headers={'Authorization':'Bearer ' + token(ident)}, json=data, timeout=60)
        result = r.json()
        if not r.is_success or result.get('error', {}).get('code') != 'ok': raise ValueError()
        return result['data']
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(502, t('tiktok_api_error')) from None


def chunk_plan(size):
    if not 0 < size <= 4 * 1024**3: raise HTTPException(400, t('invalid'))
    chunk = min(size, 10 * 1024**2)
    # A single-chunk request must declare the full byte count, including its tail.
    if size < 2 * chunk: chunk = size
    return chunk, max(1, size // chunk)


class TikTokAdapter:
    def __init__(self, ident): self.ident = select_channel(ident)['id']

    def publish(self, draft, video_path, subtitle_path):
        size = video_path.stat().st_size
        chunk, count = chunk_plan(size)
        data = api(self.ident, 'post/publish/inbox/video/init/', dict(source_info=dict(
            source='FILE_UPLOAD', video_size=size, chunk_size=chunk, total_chunk_count=count)))
        url = data['upload_url']; parsed = urlparse(url)
        if parsed.scheme != 'https' or not (parsed.hostname or '').endswith('.tiktokapis.com') or parsed.username or parsed.password or parsed.port not in (None,443):
            raise HTTPException(502, t('tiktok_api_error'))
        # Persist the receipt before sending bytes so interruptions can be reconciled, never replayed.
        from . import social
        with social.database() as db:
            row = social.load(db, draft['id']); row['upload_id'] = data['publish_id']; social.save(db, row)
        with video_path.open('rb') as source:
            offset = 0
            for i in range(count):
                block = source.read(size-offset if i == count-1 else chunk)
                r = httpx.put(url, content=block, headers={'Content-Type':'video/mp4',
                    'Content-Length':str(len(block)), 'Content-Range':f'bytes {offset}-{offset+len(block)-1}/{size}'}, timeout=180)
                if r.status_code not in (201,206): raise HTTPException(502, t('tiktok_api_error'))
                offset += len(block)
        return dict(remote_id=data['publish_id'], status='uploaded', url='')


@router.post('/publications/{ident}/status')
def upload_status(ident: str):
    from . import social
    with social.database() as db: row = social.load(db, ident)
    if row.get('provider') == 'buffer':
        from .buffer_social import upload_status as check_buffer
        return check_buffer(ident)
    if row['platform'] != 'tiktok' or not row.get('upload_id'):
        raise HTTPException(400, t('invalid'))
    result = api(row['channel_id'], 'post/publish/status/fetch/', {'publish_id':row['upload_id']})
    value = result.get('status')
    state = {'SEND_TO_USER_INBOX':'awaiting_creator', 'PUBLISH_COMPLETE':'published', 'FAILED':'failed'}.get(value, 'uploaded')
    with social.database() as db:
        row = social.load(db, ident)
        row.update(status=state, tiktok_status=value, remote_id=row['upload_id'])
        row['post_ids'] = result.get('publicaly_available_post_id', [])
        social.save(db,row); social.event(db, ident, 'tiktok_status', {'status':value})
    return row
