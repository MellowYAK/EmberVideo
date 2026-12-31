"""Durable channel/series recipes plus read-only live continuation packets.

Chat transcripts are deliberately not stored here. Explicit editorial intent is
versioned independently of renderer revisions; live facts are rebuilt on read.
"""
import hashlib
import json
import time
import threading
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, ConfigDict, Field
from .config import HOME, ROOT, t
from . import projects, project_tracking, channel_history
from .voice_job_io import read_json

router = APIRouter(prefix='/recovery')
STORE = HOME / 'chat-recovery'
lock = threading.RLock()


class Save(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(ge=0)
    channel: str = Field(min_length=1, max_length=120)
    series: str = Field(default='', max_length=120)
    aliases: list[str] = Field(default_factory=list, max_length=20)
    recipe: str = Field(default='', max_length=12000)
    project_id: str = Field(default='', pattern=r'^(|[a-f0-9]{32})$')
    pending_request: str = Field(default='', max_length=4000)


def ident(channel, series):
    return hashlib.sha256(json.dumps([channel_history.normalize(channel), channel_history.normalize(series)], ensure_ascii=False).encode()).hexdigest()[:32]


def profiles():
    return [read_json(p) for p in sorted(STORE.glob('*.json'))]


@router.post('/profile')
def save(body: Save):
    if not body.channel.strip() or any(not isinstance(a, str) or not a.strip() or len(a)>120 for a in body.aliases):
        raise HTTPException(400, t('invalid'))
    project = projects.read(body.project_id) if body.project_id else None
    key = ident(body.channel, body.series)
    with lock:
        target = STORE / (key+'.json')
        old = read_json(target) if target.exists() else {'revision':0}
        if old['revision'] != body.revision:
            raise HTTPException(409, t('project_conflict'))
        data = dict(body.model_dump(), id=key, revision=body.revision+1, updated_at=time.time(),
                    project_revision_at_save=project['revision'] if project else None)
        projects.write_json(STORE / key / 'versions' / (str(data['revision'])+'.json'), data)
        projects.write_json(target, data)
    return dict(profile=data, guide=t('recovery_guide'))


def brief(profile):
    return {k:profile.get(k) for k in ('id','channel','series','aliases','revision','project_id','updated_at')}


def project_packet(pid, scene_offset=0, scene_limit=20):
    from . import activity
    p=projects.read(pid)
    tracking=project_tracking.read(pid)
    observed=activity.collect()
    rows=observed['jobs']
    lookup={r['key']:r for r in rows}
    tasks=[dict(task, **project_tracking.task_state(task,lookup,p)) for task in tracking['tasks']]
    refs={('audio',p.get('audio_job_id'))}
    images=set();clips=set()
    for s in p['scenes']:
        refs.add(('audio',s.get('audio_job_id')))
        if s.get('image_id'):images.add(s['image_id'])
        if s.get('clip_id'):clips.add(s['clip_id'])
        for shot in s.get('shots',[]):
            if shot.get('image_id'):images.add(shot['image_id'])
            if shot.get('clip_id'):clips.add(shot['clip_id'])
    refs.update((x.get('source'),x.get('ref_id')) for x in tasks)
    related=[r for r in rows if r.get('project_id')==pid or (r['source'],r['id']) in refs]
    active=[r for r in related if r['status'] in activity.ACTIVE]
    current=[r for r in related if r['source']=='video' and r.get('kind') in ('render','import_video') and r['status']=='ready' and r.get('result') and r.get('project_revision')==p['revision']]
    def job(r):return {k:r.get(k) for k in ('id','source','kind','status','project_revision','stage','updated_at','error_key')}
    # Preserve exact saved output settings while bounding potentially huge cue lists.
    output={k:v for k,v in p.get('output',{}).items() if k not in ('sound_effects','music_segments')}
    output['sound_effect_count']=len(p.get('output',{}).get('sound_effects',[]))
    output['music_segment_count']=len(p.get('output',{}).get('music_segments',[]))
    scene_keys=('id','title','duration','image_id','clip_id','audio_job_id','audio_start','audio_end','transition_kind','transition_in')
    selected=p['scenes'][scene_offset:scene_offset+scene_limit]
    return dict(project_id=pid,revision=p['revision'],title=p['title'],language=p.get('language'),
                editorial_notes=p.get('editorial_notes',''),output=output,
                counts=dict(scenes=len(p['scenes']),images=len(images),clips=len(clips)),
                scenes=[{k:s.get(k) for k in scene_keys} for s in selected],
                next_scene_offset=scene_offset+scene_limit if scene_offset+scene_limit<len(p['scenes']) else None,
                tracking_revision=tracking['revision'],tasks=tasks[:50],task_total=len(tasks),
                active_jobs=[job(r) for r in active[:20]],active_total=len(active),
                recent_jobs=[job(r) for r in related[:20]],current_ready_video_ids=[r['id'] for r in current[:10]],
                resume_state='wait_for_active_jobs' if active else 'current_render_available' if current else 'inspect_pending_work',
                unresolved_tasks=[x['id'] for x in tasks if x['status']!='ready'][:50],
                observed_at=observed['server_time'],unreadable_jobs=observed.get('unreadable',0),
                full_details_tool='get_media_project',tracking_tool='get_project_tracking')


@router.get('/context')
def context(channel:str=Query('',max_length=120),series:str=Query('',max_length=120),project_id:str=Query('',pattern=r'^(|[a-f0-9]{32})$'),offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=50)):
    query=channel_history.normalize(channel)
    found=[p for p in profiles() if (not query or query in {channel_history.normalize(x) for x in [p['channel'],*p.get('aliases',[])]}) and (not series or channel_history.normalize(series)==channel_history.normalize(p['series']))]
    result=dict(schema_version=1,guide=t('recovery_guide'),profiles=[brief(p) for p in found[offset:offset+limit]],
                total_profiles=len(found),next_offset=offset+limit if offset+limit<len(found) else None,
                transcript_available=False,requires_selection=len(found)>1)
    # Never silently choose the latest among different series or projects.
    if len(found)==1 and (channel or series):
        selected=found[0];result['profile']=selected
        if not project_id:project_id=selected.get('project_id','')
    if project_id:
        try:
            result['current']=project_packet(project_id,offset,limit)
            saved=result.get('profile',{})
            result['checkpoint_stale']=saved.get('project_id')==project_id and saved.get('project_revision_at_save')!=result['current']['revision']
        except HTTPException as exc:
            if exc.status_code!=404:raise
            result.update(project_unavailable=True,project_id=project_id)
    elif channel and not found:
        history=channel_history.listing(offset=0,limit=100)
        channels=[c for c in history['channels'] if query in (channel_history.normalize(c['name']),channel_history.normalize(c.get('channel_id','')))]
        result['channels']=channels[:20]
        if len(channels)==1 and channels[0].get('channel_id'):
            c=channels[0];page=channel_history.listing(channel_id=c['channel_id'],platform=c['platform'],offset=offset,limit=limit)
            result.update(project_candidates=[{k:p[k] for k in ('project_id','title','language','created_or_updated')} for p in page['items']],next_project_offset=page['next_offset'])
        result['requires_selection']=True
    return result


@router.get('',response_class=HTMLResponse)
def page(lang:str|None=Query(None,pattern='^(he|ru)$')):
    import html
    from .i18n import CATALOGS,language,selected
    lang=selected(lang or language.get())
    cat=CATALOGS[lang]
    def label(key):return html.escape(cat['ui.local_voice.recovery_'+key])
    fields=''.join(f'<label>{label(key)}<input id="{key}" maxlength="120"></label>' for key in ('channel','series'))
    fields+=f'<label>{label("recipe")}<textarea id="recipe" maxlength="12000"></textarea></label><label>{label("project")}<input id="project_id" maxlength="32"></label><label>{label("pending")}<textarea id="pending_request" maxlength="4000"></textarea></label>'
    labels={k:cat['ui.local_voice.recovery_'+k] for k in ('saved','failed','choose','prompt','new','status','revision','scenes','images','clips','active','remaining','ready','not_ready','stale','unavailable','none')}
    return f'<!doctype html><html lang="{lang}" dir="{"rtl" if lang=="he" else "ltr"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{label("title")}</title><link rel="stylesheet" href="/help/style.css"><style>form label{{display:block;margin:16px 0}}input,textarea,select{{display:block;width:100%;box-sizing:border-box;padding:10px;font:inherit}}textarea{{min-height:150px}}button{{padding:10px;margin:6px}}#summary{{margin:20px 0;padding:16px;border:1px solid #888;border-radius:12px}}</style></head><body><main><nav><a href="/">{label("home")}</a><a href="/recovery?lang={"ru" if lang=="he" else "he"}">{label("language")}</a></nav><h1>{label("title")}</h1><p>{label("intro")}</p><select id="profiles"><option value="">{label("new")}</option></select><form id="recovery-form">{fields}<button type="button" id="load">{label("load")}</button><button type="submit">{label("save")}</button><button type="button" id="copy">{label("copy")}</button></form><p id="status" role="status"></p><section id="summary" aria-live="polite"></section><details><summary>{label("details")}</summary><pre id="context" style="white-space:pre-wrap;overflow-wrap:anywhere"></pre></details><script type="application/json" id="labels">{json.dumps(labels,ensure_ascii=False).replace("<","&lt;")}</script><script src="/recovery/app.js"></script></main></body></html>'


@router.get('/app.js')
def script():return FileResponse(ROOT/'ember_video/chat_recovery.js')
