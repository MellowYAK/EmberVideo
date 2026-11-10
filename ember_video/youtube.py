"""Local YouTube OAuth and API adapter. Credentials never pass through the relay."""
from .windows_shell import powershell_executable
import base64
import hashlib
import json
import os
import secrets
import subprocess
import threading
import time
from urllib.parse import urlencode, urlparse

import httpx as requests
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from .config import HOME, t

router = APIRouter(prefix='/social/youtube')
SCOPE = 'https://www.googleapis.com/auth/youtube.force-ssl'
REDIRECT = 'http://127.0.0.1:8890/social/youtube/callback'
lock = threading.RLock()
pending = {}


def secret_file(name):
    return HOME / ('youtube-' + name + '.dpapi')


def read_secret(name):
    if os.name != 'nt':
        raise RuntimeError('windows_credentials_required')
    value = secret_file(name).read_text(encoding='utf-8-sig').strip()
    result = subprocess.run([powershell_executable(), '-NoProfile', '-Command',
        '$s=ConvertTo-SecureString ([Console]::In.ReadToEnd());$p=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($s);try{[Console]::Write([Runtime.InteropServices.Marshal]::PtrToStringBSTR($p))}finally{[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p)}'],
        input=value, text=True, capture_output=True, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(result.stdout)


def write_secret(name, value):
    if os.name != 'nt':
        raise RuntimeError('windows_credentials_required')
    result = subprocess.run([powershell_executable(), '-NoProfile', '-Command',
        '$v=[Console]::In.ReadToEnd();ConvertTo-SecureString $v -AsPlainText -Force | ConvertFrom-SecureString'],
        input=json.dumps(value, ensure_ascii=True), text=True, capture_output=True, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW)
    HOME.mkdir(parents=True, exist_ok=True)
    target = secret_file(name)
    temp = target.with_suffix('.tmp')
    temp.write_text(result.stdout.strip(), encoding='utf-8')
    temp.replace(target)


def legacy_channel():
    path = HOME / 'youtube-channel.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def channels():
    path = HOME / 'youtube-channels.json'
    rows = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
    old = legacy_channel()
    if old and not any(row['id'] == old['id'] for row in rows):
        rows.insert(0, old)
    return [row for row in rows if secret_file(token_name(row['id'])).exists()]


def token_name(channel_id=''):
    old = legacy_channel()
    if not channel_id or (old and old['id'] == channel_id):
        return 'token'
    import re
    if not re.fullmatch(r'UC[A-Za-z0-9_-]{22}', channel_id):
        raise HTTPException(400, t('invalid'))
    return 'token-' + channel_id


def select_channel(channel_id=''):
    info = status()
    rows = info.get('channels', [info['channel']] if info.get('channel') else [])
    if channel_id:
        for row in rows:
            if row['id'] == channel_id: return row
        raise HTTPException(409, t('youtube_reconnect'))
    if len(rows) == 1: return rows[0]
    raise HTTPException(409, t('youtube_choose_channel') if rows else t('social_not_connected'))


def token(channel_id='', rejected_token=None):
    with lock:
        name = token_name(channel_id)
        data = read_secret(name)
        if data.get('expires_at', 0) > time.time() + 60 and data.get('access_token')!=rejected_token:
            return data['access_token']
        client = read_secret('client')['installed']
        response = requests.post('https://oauth2.googleapis.com/token', data=dict(
            client_id=client['client_id'], client_secret=client['client_secret'],
            refresh_token=data['refresh_token'], grant_type='refresh_token'), timeout=30)
        if not response.is_success:
            try:reason=response.json().get('error')
            except ValueError:reason=None
            raise HTTPException(409 if reason=='invalid_grant' else 502,
                                t('youtube_reconnect') if reason=='invalid_grant' else t('youtube_refresh_failed'))
        data.update(response.json())
        data['expires_at'] = time.time() + data.get('expires_in', 3600)
        write_secret(name, data)
        return data['access_token']


def api(method, resource, *, params=None, data=None, channel_id=''):
    access=token(channel_id) if channel_id else token()
    def send(access):
        return requests.request(method, 'https://www.googleapis.com/youtube/v3/' + resource,
            headers={'Authorization':'Bearer '+access},params=params,json=data,timeout=60)
    response=send(access)
    # Retry only reads: never replay a publication or reply with an unknown result.
    if method.upper()=='GET' and response.status_code==401:
        response=send(token(channel_id,rejected_token=access))
    if not response.is_success:
        try:reasons={e.get('reason') for e in response.json().get('error',{}).get('errors',[])}
        except (ValueError,AttributeError,TypeError):reasons=set()
        if resource=='commentThreads':
            if 'commentsDisabled' in reasons:raise HTTPException(403,t('youtube_comments_disabled'))
            if 'videoNotFound' in reasons:raise HTTPException(404,t('youtube_comments_missing'))
        if reasons & {'quotaExceeded','dailyLimitExceeded'}:raise HTTPException(429,t('youtube_quota'))
        raise HTTPException(502, t('youtube_api_error'))
    return {} if response.status_code == 204 else response.json()


@router.get('/status')
def status():
    rows = channels()
    old = legacy_channel()
    default = next((row for row in rows if old and row['id'] == old['id']), rows[0] if len(rows) == 1 else None)
    return dict(configured=secret_file('client').exists(), connected=bool(rows), channel=default, channels=rows)


@router.post('/connect')
def connect(channel_id: str=''):
    if channel_id: token_name(channel_id)
    if not secret_file('client').exists():
        raise HTTPException(409, t('youtube_configure'))
    client = read_secret('client')['installed']
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(32)
    with lock:
        for key in list(pending):
            if pending[key][1] < time.time(): pending.pop(key)
        pending[state] = (verifier, time.time() + 600, channel_id)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    return dict(url='https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(dict(
        client_id=client['client_id'], redirect_uri=REDIRECT, response_type='code',
        scope=SCOPE, access_type='offline', prompt='consent', state=state,
        code_challenge=challenge, code_challenge_method='S256')))


@router.get('/callback', response_class=HTMLResponse)
def callback(state: str='', code: str='', error: str=''):
    with lock:
        flow = pending.pop(state, None)
    if not flow or flow[1] < time.time() or error or not code:
        raise HTTPException(400, t('youtube_oauth_failed'))
    client = read_secret('client')['installed']
    response = requests.post('https://oauth2.googleapis.com/token', data=dict(
        client_id=client['client_id'], client_secret=client['client_secret'], code=code,
        code_verifier=flow[0], redirect_uri=REDIRECT, grant_type='authorization_code'), timeout=30)
    if not response.is_success:
        raise HTTPException(400, t('youtube_oauth_failed'))
    data = response.json()
    if SCOPE not in data.get('scope', '').split() or not data.get('refresh_token'):
        raise HTTPException(400, t('youtube_oauth_failed'))
    # Verify the explicitly selected handle before persisting credentials.
    headers = {'Authorization': 'Bearer ' + data['access_token']}
    own = requests.get('https://www.googleapis.com/youtube/v3/channels',
        headers=headers, params={'part':'snippet', 'mine':'true'}, timeout=30)
    if not own.is_success:
        raise HTTPException(502, t('youtube_api_error'))
    matches = [row for row in own.json().get('items', []) if not flow[2] or row['id'] == flow[2]]
    if len(matches) != 1:
        raise HTTPException(409, t('youtube_wrong_channel'))
    row = matches[0]
    token_name(row['id'])
    channel = dict(id=row['id'], title=row['snippet']['title'], handle=row['snippet'].get('customUrl', ''), connected_at=time.time())
    data['expires_at'] = time.time() + data.get('expires_in', 3600)
    with lock:
        rows = channels()
        write_secret(token_name(channel['id']), data)
        rows = [entry for entry in rows if entry['id'] != channel['id']] + [channel]
        target = HOME / 'youtube-channels.json'
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        temp.replace(target)
    return '<!doctype html><meta charset="utf-8"><p>' + t('youtube_connected') + '</p>'


class YouTubeAdapter:
    def __init__(self, channel_id=''):
        self.channel_id = channel_id

    def api(self, *args, **kwargs):
        return api(*args, channel_id=self.channel_id, **kwargs)

    def token(self):
        return token(self.channel_id) if self.channel_id else token()

    def publish(self, draft, video_path, subtitle_path):
        from .social import NotSubmitted
        if len(draft['title']) > 100:
            raise NotSubmitted(400, t('youtube_upload_metadata'))
        meta = dict(snippet=dict(title=draft['title'], description=draft['description'],
            tags=draft['tags'], defaultLanguage=draft['language'], categoryId='22'),
            status=dict(privacyStatus=draft['privacy']))
        if draft.get('contains_synthetic_media') is not None:
            meta['status']['containsSyntheticMedia']=draft['contains_synthetic_media']
        if draft.get('publish_at'):
            meta['status'].update(privacyStatus='private', publishAt=normalize_schedule(draft['publish_at'], draft.get('timezone','Asia/Jerusalem')))
        try:
            access_token = self.token()
        except HTTPException as exc:
            raise NotSubmitted(exc.status_code, exc.detail) from exc
        headers = {'Authorization':'Bearer ' + access_token, 'X-Upload-Content-Type':'video/mp4',
            'X-Upload-Content-Length':str(video_path.stat().st_size)}
        response = requests.post('https://www.googleapis.com/upload/youtube/v3/videos',
            params={'uploadType':'resumable','part':'snippet,status'}, headers=headers, json=meta, timeout=60)
        # A rejected initiation has sent no media bytes and cannot have created
        # a completed upload. Preserve the actionable cause, not "unknown".
        if not response.is_success and 400 <= response.status_code < 500:
            try:
                reasons = {e.get('reason') for e in response.json().get('error', {}).get('errors', [])}
            except (ValueError, AttributeError, TypeError):
                reasons = set()
            key = 'youtube_upload_rejected'
            code = response.status_code
            if 'uploadLimitExceeded' in reasons:
                key, code = 'youtube_upload_limit', 429
            elif reasons & {'quotaExceeded', 'dailyLimitExceeded', 'rateLimitExceeded'}:
                key, code = 'youtube_quota', 429
            elif response.status_code == 401:
                key = 'youtube_reconnect'
            elif reasons & {'invalidTitle', 'invalidDescription', 'invalidTags', 'invalidPublishAt', 'invalidVideoMetadata'}:
                key = 'youtube_upload_metadata'
            raise NotSubmitted(code, t(key))
        response.raise_for_status()
        location = response.headers['Location']
        parsed = urlparse(location)
        if parsed.scheme != 'https' or parsed.hostname != 'www.googleapis.com':
            raise ValueError('invalid_upload_location')
        with video_path.open('rb') as source:
            result = requests.put(location, headers={'Authorization':'Bearer '+self.token(),
                'Content-Type':'video/mp4','Content-Length':str(video_path.stat().st_size)}, content=source, timeout=600)
        result.raise_for_status()
        ident = result.json()['id']
        # A caption failure must not turn a successful upload into a duplicate retry.
        caption_status = 'not_requested'
        if subtitle_path and subtitle_path.is_file():
            caption_status = 'failed'
            try:
                metadata = {'snippet':{'videoId':ident,'language':draft['language'],'name':draft['title'][:100],'isDraft':False}}
                boundary = secrets.token_hex(16)
                body = ('--'+boundary+'\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'+json.dumps(metadata)+'\r\n--'+boundary+'\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+subtitle_path.read_bytes()+('\r\n--'+boundary+'--\r\n').encode()
                cap = requests.post('https://www.googleapis.com/upload/youtube/v3/captions', params={'uploadType':'multipart','part':'snippet'}, headers={'Authorization':'Bearer '+self.token(),'Content-Type':'multipart/related; boundary='+boundary},content=body,timeout=60)
                caption_status = 'uploaded' if cap.is_success else 'failed'
            except Exception:
                pass
        return dict(remote_id=ident,url='https://www.youtube.com/watch?v='+ident,caption_status=caption_status)

    def comments(self, remote_id, cursor=None):
        params = dict(part='snippet',videoId=remote_id,maxResults=100,textFormat='plainText',order='time')
        if cursor: params['pageToken'] = cursor
        data = self.api('GET','commentThreads',params=params)
        rows = []
        for thread in data.get('items',[]):
            comment = thread['snippet']['topLevelComment']
            info = comment['snippet']
            rows.append(dict(id=comment['id'],text=info['textDisplay'],author=info['authorDisplayName'],published_at=info['publishedAt']))
        return dict(comments=rows,cursor=data.get('nextPageToken'))

    def reply(self, comment_id, text):
        return self.api('POST','comments',params={'part':'snippet'},data={'snippet':{'parentId':comment_id,'textOriginal':text}})

    def edit(self, remote_id, metadata):
        current = self.api('GET','videos',params={'part':'snippet','id':remote_id})['items'][0]
        snippet = current['snippet']
        snippet.update({k:v for k,v in metadata.items() if k in ('title','description','tags')})
        return self.api('PUT','videos',params={'part':'snippet'},data={'id':remote_id,'snippet':snippet})


def adapter(channel_id=''):
    return YouTubeAdapter(select_channel(channel_id)['id']) if status()['connected'] else None



# Channel-bound management also supports videos uploaded outside Ember.
from datetime import datetime, timezone as utc_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


def normalize_schedule(value, zone='Asia/Jerusalem'):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        tz = ZoneInfo(zone)
        if dt.tzinfo is None:
            a, b = dt.replace(tzinfo=tz, fold=0), dt.replace(tzinfo=tz, fold=1)
            if a.utcoffset() != b.utcoffset():
                raise ValueError()
            dt = a
        dt = dt.astimezone(utc_timezone.utc)
        if dt <= datetime.now(utc_timezone.utc):
            raise ValueError()
        return dt.isoformat().replace('+00:00', 'Z')
    except (ValueError, TypeError, ZoneInfoNotFoundError):
        raise HTTPException(400, t('youtube_schedule_invalid'))


def owned_video(video_id, channel_id=''):
    channel_id = select_channel(channel_id)['id']
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id):
        raise HTTPException(400, t('invalid'))
    rows = api('GET','videos',channel_id=channel_id, params={'part':'snippet,status', 'id':video_id}).get('items', [])
    channel = select_channel(channel_id)
    if not rows or rows[0]['snippet']['channelId'] != channel.get('id'):
        raise HTTPException(404, t('youtube_owned_missing'))
    return rows[0]


@router.get('/videos')
def list_channel_videos(cursor: str='', channel_id: str=''):
    channel_id = select_channel(channel_id)['id']
    channel = select_channel(channel_id)
    if not channel.get('id'):
        raise HTTPException(409, t('social_not_connected'))
    rows = api('GET','channels',channel_id=channel_id,params={'part':'contentDetails','id':channel['id']}).get('items', [])
    if not rows: raise HTTPException(404,t('missing'))
    params = {'part':'contentDetails','playlistId':rows[0]['contentDetails']['relatedPlaylists']['uploads'],'maxResults':50}
    if cursor: params['pageToken']=cursor
    result=api('GET','playlistItems',channel_id=channel_id,params=params)
    ids=','.join(x['contentDetails']['videoId'] for x in result.get('items', []))
    videos=api('GET','videos',channel_id=channel_id,params={'part':'snippet,status','id':ids}).get('items', []) if ids else []
    return dict(videos=videos,cursor=result.get('nextPageToken'))


@router.get('/videos/{video_id}')
def get_channel_video(video_id: str, channel_id: str=''):
    return owned_video(video_id, channel_id)


class VideoEdit(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title: str|None=Field(default=None,min_length=1,max_length=100)
    description: str|None=Field(default=None,max_length=5000)
    tags: list[str]|None=Field(default=None,max_length=50)
    privacy: Literal['private','unlisted','public']|None=None
    publish_at: str|None=None
    timezone: str='Asia/Jerusalem'
    cancel_schedule: bool=False
    contains_synthetic_media: bool|None=None


@router.post('/videos/{video_id}/edit')
def edit_channel_video(video_id: str, body: VideoEdit, channel_id: str=''):
    channel_id = select_channel(channel_id)['id']
    current=owned_video(video_id, channel_id)
    payload={'id':video_id}
    fields=body.model_dump(exclude_none=True)
    if body.publish_at and (body.cancel_schedule or body.privacy not in (None,'private')):
        raise HTTPException(400,t('invalid'))
    if any(k in fields for k in ('title','description','tags')):
        snippet={k:v for k,v in current['snippet'].items() if k in ('title','description','tags','categoryId','defaultLanguage','defaultAudioLanguage')}
        snippet.update({k:fields[k] for k in ('title','description','tags') if k in fields})
        if sum(len(x)+2 for x in snippet.get('tags',[]))>500:raise HTTPException(400,t('invalid'))
        payload['snippet']=snippet
    if body.privacy or body.publish_at or body.cancel_schedule or body.contains_synthetic_media is not None:
        state={k:v for k,v in current['status'].items() if k in ('privacyStatus','license','embeddable','publicStatsViewable','publishAt','selfDeclaredMadeForKids','containsSyntheticMedia')}
        if body.contains_synthetic_media is not None:state['containsSyntheticMedia']=body.contains_synthetic_media
        if body.privacy:state['privacyStatus']=body.privacy
        if body.cancel_schedule or body.privacy in ('public','unlisted'):state.pop('publishAt',None)
        if body.publish_at:
            if current['status']['privacyStatus']!='private':raise HTTPException(409,t('youtube_schedule_private'))
            state.update(privacyStatus='private',publishAt=normalize_schedule(body.publish_at,body.timezone))
        payload['status']=state
    if len(payload)==1:raise HTTPException(400,t('invalid'))
    api('PUT','videos',channel_id=channel_id,params={'part':','.join(k for k in payload if k!='id')},data=payload)
    result=owned_video(video_id, channel_id)
    from .social import database,event,save
    with database() as db:
        for row in db.execute('SELECT data FROM publications').fetchall():
            data=json.loads(row['data'])
            if data.get('remote_id')==video_id:
                data['remote_snapshot']=result
                data['status']='scheduled' if result['status'].get('publishAt') else 'published'
                data['contains_synthetic_media']=result['status'].get('containsSyntheticMedia')
                data['privacy']=result['status']['privacyStatus']
                data['publish_at']=result['status'].get('publishAt')
                for key in ('title','description','tags'):
                    if key in result['snippet']:data[key]=result['snippet'][key]
                save(db,data);event(db,data['id'],'remote_updated',fields)
    return result


class DeleteVideo(BaseModel):
    confirm_video_id: str


@router.post('/videos/{video_id}/delete')
def delete_channel_video(video_id: str, body: DeleteVideo, channel_id: str=''):
    channel_id = select_channel(channel_id)['id']
    if body.confirm_video_id!=video_id:raise HTTPException(400,t('invalid'))
    owned_video(video_id, channel_id)
    api('DELETE','videos',channel_id=channel_id,params={'id':video_id})
    from .social import database,event,save
    with database() as db:
        for row in db.execute('SELECT data FROM publications').fetchall():
            data=json.loads(row['data'])
            if data.get('remote_id')==video_id:
                data['status']='deleted';save(db,data);event(db,data['id'],'remote_deleted',{})
    return dict(video_id=video_id,status='deleted')


@router.get('/videos/{video_id}/source')
def video_source(video_id: str, channel_id: str=''):
    channel_id = select_channel(channel_id)['id']
    owned_video(video_id, channel_id)
    from .social import publications
    from .media import item
    for row in publications():
        if row.get('remote_id')==video_id and (item('jobs',row['video_job_id'])/'output.mp4').is_file():
            return dict(video_job_id=row['video_job_id'],project_id=row['project_id'])
    raise HTTPException(404,t('youtube_source_missing'))
