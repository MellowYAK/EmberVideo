"""Explicit, on-demand TikTok publication via the user's encrypted Buffer key."""
import json
import re
import httpx
from fastapi import HTTPException
from .config import HOME, PUBLIC, t
from .youtube import read_secret, secret_file

FIELDS = 'id channelId status schedulingType dueAt externalLink error { message }'


def request(query, variables=None):
    try:
        key = read_secret('buffer-client')['api_key']
        response = httpx.post('https://api.buffer.com', headers={'Authorization': 'Bearer ' + key},
                              json={'query': query, 'variables': variables or {}}, timeout=60)
        response.raise_for_status()
        data = response.json()
        if data.get('errors') or not isinstance(data.get('data'), dict):
            raise ValueError()
        return data['data']
    except (OSError, ValueError, KeyError, httpx.HTTPError):
        raise HTTPException(502, t('buffer_error')) from None


def channels(refresh=False):
    if not secret_file('buffer-client').exists(): return []
    path = HOME / 'buffer-channels.json'
    if not refresh:
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
    organizations = request('query { account { organizations { id } } }')['account']['organizations']
    rows = []
    for org in organizations:
        data = request('query($id: OrganizationId!) { channels(input:{organizationId:$id}) '
                       '{id name service isDisconnected isLocked} }', {'id': org['id']})
        for row in data['channels']:
            if row['service'] == 'tiktok' and not row['isDisconnected'] and not row['isLocked']:
                rows.append(dict(id='bf_'+row['id'], title=t('buffer_channel').replace('{name}',row['name']), handle='', provider='buffer'))
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8'); temp.replace(path)
    return rows


def select_channel(ident):
    if not re.fullmatch(r'bf_[a-f0-9]{24}', ident): raise HTTPException(400,t('invalid'))
    row = next((r for r in channels() if r['id'] == ident), None)
    if not row: raise HTTPException(409,t('buffer_error'))
    return row


def video_url(ident):
    # Publication-scoped stable URL: Buffer may fetch again after queue delays.
    from .media_signing import media_signature
    return PUBLIC+f'/buffer-media/{ident}/video.mp4?signature={media_signature(ident,"buffer",0)}'


def normalized(post, channel_id):
    if post.get('channelId') != channel_id.removeprefix('bf_'):
        raise HTTPException(409,t('buffer_error'))
    automatic = post.get('schedulingType') == 'automatic'
    status = 'uploaded'
    if post.get('status') == 'sent' and automatic and post.get('externalLink'):
        status = 'published'
    elif post.get('status') == 'error': status = 'failed'
    elif not automatic: status = 'awaiting_creator'
    elif post.get('status') == 'scheduled' and post.get('dueAt'): status = 'scheduled'
    return dict(status=status,remote_id=post['id'],url=post.get('externalLink') or '',
                buffer_due_at=post.get('dueAt'),
                buffer_status=post.get('status'),provider='buffer',
                provider_error=(post.get('error') or {}).get('message',''))


def preflight(url, path):
    """Check the actual public bytes, not just local health, before creating a post."""
    try:
        size=path.stat().st_size
        if size<1:raise ValueError()
        count=min(size,1024)
        with path.open('rb') as file:expected=file.read(count)
        with httpx.stream('GET',url,headers={'Range':f'bytes=0-{count-1}'},timeout=20) as response:
            if response.status_code!=206 or response.headers.get('content-range')!=f'bytes 0-{count-1}/{size}':raise ValueError()
            if response.headers.get('content-type','').split(';')[0]!='video/mp4':raise ValueError()
            data=b''
            for chunk in response.iter_bytes():
                data+=chunk
                if len(data)>count:raise ValueError()
            if data!=expected:raise ValueError()
    except (OSError,ValueError,httpx.HTTPError):
        raise HTTPException(503,t('buffer_media_unavailable')) from None


class BufferAdapter:
    def __init__(self, ident): self.ident = select_channel(ident)['id']

    def prepare(self, draft, video_path):
        if draft.get('privacy') != 'public':
            raise HTTPException(400,t('buffer_public_only'))
        # Verify the destination has not disconnected since discovery.
        if not any(c['id'] == self.ident for c in channels(refresh=True)):
            raise HTTPException(409,t('buffer_error'))
        text = draft['title'] + ('\n\n'+draft['description'] if draft.get('description') else '')
        if len(text.encode('utf-16-le'))//2 > 2200:
            raise HTTPException(400,t('buffer_caption_long'))
        from . import social
        with social.database() as db:
            row=social.load(db,draft['id']);row['provider']='buffer';social.save(db,row)
        body = dict(channelId=self.ident[3:],text=text,mode='shareNow',schedulingType='automatic',
                    needsApproval=False,assets=[{'video':{'url':video_url(draft['id'])}}])
        if draft.get('publish_at'):
            from .youtube import normalize_schedule
            body.update(mode='customScheduled',dueAt=normalize_schedule(draft['publish_at'],draft.get('timezone','Asia/Jerusalem')))
        if draft.get('contains_synthetic_media') is not None:
            body['metadata']={'tiktok':{'isAiGenerated':draft['contains_synthetic_media']}}
        preflight(body['assets'][0]['video']['url'],video_path)
        return body

    def publish(self, draft, video_path, subtitle_path):
        from . import social
        try:body=self.prepare(draft,video_path)
        except HTTPException as exc:
            raise social.NotSubmitted(exc.status_code,exc.detail) from None
        result = request('mutation($input:CreatePostInput!) { createPost(input:$input) '
                         '{ ... on PostActionSuccess { post { '+FIELDS+' } } ... on MutationError { message } } }',
                         {'input':body})['createPost']
        post = result.get('post')
        if not post:
            # Keep a provider rejection as evidence, without automatic retries.
            from . import social
            with social.database() as db:
                row=social.load(db,draft['id']); row['provider_error']=result.get('message','')
                social.save(db,row)
            if result.get('message'):
                raise social.NotSubmitted(502,t('buffer_rejected'))
            raise HTTPException(502,t('buffer_error'))
        from . import social
        with social.database() as db:
            row=social.load(db,draft['id']);row.update(buffer_post_id=post['id'],buffer_due_at=post.get('dueAt'),provider='buffer');social.save(db,row)
        return normalized(post,self.ident)


def upload_status(ident):
    from . import social
    with social.database() as db: row=social.load(db,ident)
    if row.get('provider') != 'buffer' or not row.get('buffer_post_id'):
        raise HTTPException(400,t('invalid'))
    post=request('query($id:PostId!) { post(input:{id:$id}) { '+FIELDS+' } }',{'id':row['buffer_post_id']})['post']
    result=normalized(post,row['channel_id'])
    with social.database() as db:
        row=social.load(db,ident);row.update(result);social.save(db,row)
        social.event(db,ident,'buffer_status',result)
    return row
