"""Read-only job monitoring with a bounded, durable observation journal."""
import json,math,re,sqlite3,threading,time
from pathlib import Path
from fastapi import APIRouter,Query
from fastapi.responses import FileResponse
from .config import ROOT,HOME
from .voice_job_io import read_json
from .library_paths import training_dir

router=APIRouter();lock=threading.RLock();cache={};last_snapshot=None;last_scan=0
ACTIVE={'queued','running','cancelling','preparing','training'}

def voice_home():
    import voice_engine
    return voice_engine.HOME

def sources():
    v=voice_home()
    return [('text_image',HOME/'media/text-image','status.json'),('image_video',HOME/'media/image-video','status.json'),('video',HOME/'media/jobs','status.json'),('audio',v/'jobs','status.json'),
            ('dubbing',HOME/'media/dubbing','project.json'),('download',HOME/'media/downloads','meta.json'),('design',v/'designs','status.json'),('training',training_dir(v),'session.json')]

def database():
    p=HOME/'activity';p.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(p/'observations.sqlite3',timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, fingerprint TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, observed_at REAL, data TEXT)')
    return db

def fraction(row):
    if row.get('status') in ('ready','trained'):return 1.0
    value=row.get('fraction',row.get('progress'))
    if not isinstance(value,(int,float)):
        value=None
        for done,total in [('frames','total_frames'),('completed','total')]:
            if isinstance(row.get(done),(int,float)) and isinstance(row.get(total),(int,float)) and row[total]>0:
                value=row[done]/row[total];break
    return max(0,min(.99,value)) if isinstance(value,(int,float)) and math.isfinite(value) else None

def inspect(source,path):
    # Do not reparse full storyboard specs on each polling tick.
    progress=path.parent/'progress.json';spec_path=path.parent/'spec.json'
    stamp=(path.stat().st_mtime_ns,progress.stat().st_mtime_ns if progress.exists() else 0,spec_path.stat().st_mtime_ns if spec_path.exists() else 0)
    key=source+':'+path.parent.name
    if key in cache and cache[key][0]==stamp:return dict(cache[key][1])
    raw=read_json(path);spec=read_json(spec_path) if spec_path.exists() else {}
    p=raw.get('project') or spec.get('project') or {}
    detail=read_json(progress) if source=='training' and progress.exists() else {}
    state={**raw,**detail,'status':raw.get('status','unknown')}
    updated=max(path.stat().st_mtime,progress.stat().st_mtime if source=='training' and progress.exists() else 0)
    title=p.get('title') or spec.get('name') or raw.get('name') or raw.get('title') or spec.get('text','')[:100]
    row=dict(key=key,id=path.parent.name,source=source,title=title[:180],project_id=raw.get('project_id') or p.get('id') or spec.get('project_id',''),
             project_revision=raw.get('project_revision') or p.get('revision'),
             kind=raw.get('kind') or spec.get('kind') or spec.get('mode') or source,status=state['status'],stage=state.get('stage',''),
             progress=fraction(state),updated_at=updated,created_at=raw.get('created_at') or (spec_path.stat().st_mtime if spec_path.exists() else path.stat().st_ctime),
             error_key=raw.get('error_key',''),duration=raw.get('duration'),result=None)
    if row['status']=='ready':
        if source=='dubbing' and raw.get('output_run'):row['result']=dict(type='video',url='/dubbing/'+row['id']+'/files/output')
        elif source=='video' and row['kind'] in ('render','import_video') and (path.parent/'output.mp4').exists():
            row['result']=dict(type='video',url='/media/jobs/'+row['id']+'/file/video')
        elif source=='image_video' and raw.get('clip_id'):row['result']=dict(type='video',url='/image-video/jobs/'+row['id']+'/video')
        elif source=='text_image' and raw.get('image_id'):row['result']=dict(type='image',url='/text-image/jobs/'+row['id']+'/image')
        elif source=='audio' and (path.parent/'output.wav').exists():row['result']=dict(type='audio',url='/jobs/'+row['id']+'/audio')
        elif source=='download':row['result']=dict(type='file',url='/tools/youtube/assets/'+row['id']+'/file')
    cache[key]=(stamp,row)
    return dict(row)

def collect(force=False):
    global last_snapshot,last_scan
    with lock:
        now=time.time()
        if not force and last_snapshot is not None and now-last_scan<3:return last_snapshot
        rows=[];unreadable=0;seen=set()
        for source,root,name in sources():
            for path in root.glob('*/'+name):
                if not re.fullmatch('[a-f0-9]{24}([a-f0-9]{8})?',path.parent.name):continue
                try:
                    row=inspect(source,path);rows.append(row);seen.add(row['key'])
                except (OSError,ValueError,TypeError,KeyError):unreadable+=1
        for key in list(cache):
            if key not in seen:cache.pop(key)
        rows.sort(key=lambda r:(r['status'] in ACTIVE,r['updated_at']),reverse=True)
        with database() as db:
            previous=dict(db.execute('SELECT key,fingerprint FROM seen'))
            for row in reversed(rows):
                # Record state/stage transitions and 10% steps, not every frame.
                fingerprint=json.dumps([row['status'],row['stage'],int(row['progress']*10) if row['progress'] is not None else None,row['error_key']])
                if previous.get(row['key'])!=fingerprint:
                    event={k:row[k] for k in ('key','id','source','title','project_id','status','stage','progress','error_key')}
                    event['initial_observation']=row['key'] not in previous
                    db.execute('INSERT INTO events(observed_at,data) VALUES(?,?)',(now,json.dumps(event,ensure_ascii=False)))
                    db.execute('INSERT OR REPLACE INTO seen VALUES(?,?)',(row['key'],fingerprint))
            db.execute('DELETE FROM events WHERE seq NOT IN (SELECT seq FROM events ORDER BY seq DESC LIMIT 2000)')
        last_scan=now;last_snapshot=dict(server_time=now,jobs=rows,unreadable=unreadable,active_count=sum(r['status'] in ACTIVE for r in rows))
        return last_snapshot

@router.get('/activity/data')
def snapshot(offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),project_id:str='',state:str='',query:str=''):
    data=collect();rows=data['jobs'];now=time.time()
    from .project_tracking import summaries
    project_rows=summaries(rows)
    if project_id:
        selected=next((p for p in project_rows if p['id']==project_id),None)
        keys=set(selected['job_keys']) if selected else set()
        rows=[r for r in rows if r['key'] in keys]
    # Counts cover every page, so the state buttons can show real totals.
    groups=dict(active=ACTIVE,ready={'ready','trained'},failed={'failed','cancelled','interrupted'})
    wanted=query.strip().casefold()
    if wanted:rows=[r for r in rows if wanted in ' '.join(str(r.get(k) or '') for k in ('title','project_id','id')).casefold()]
    counts={'all':len(rows),**{name:sum(r['status'] in states for r in rows) for name,states in groups.items()}}
    if state in groups:rows=[r for r in rows if r['status'] in groups[state]]
    if state!='active':rows=sorted(rows,key=lambda r:r['status'] not in ACTIVE)
    with database() as db:
        events=[dict(json.loads(raw),observed_at=at) for at,raw in db.execute('SELECT observed_at,data FROM events ORDER BY seq DESC LIMIT 100')]
    if project_id:events=[e for e in events if e['key'] in keys]
    from .youtube import channels
    choices=[dict(platform='youtube',channel_id=c['id'],name=c.get('title') or c['id']) for c in channels()]
    return {**data,'channels':choices,'projects':project_rows,'jobs':[{**r,'quiet':r['status'] in ACTIVE and now-r['updated_at']>180} for r in rows[offset:offset+limit]],'total':len(rows),'counts':counts,'events':events,'server_time':now}

def watch():
    while True:
        try:collect(force=True)
        except Exception:pass  # Monitoring must never stop production workers.
        time.sleep(5)

@router.get('/activity')
def page():return FileResponse(ROOT/'ember_video/activity.html')
@router.get('/activity.js')
def script():return FileResponse(ROOT/'ember_video/activity.js')
@router.get('/activity.css')
def style():return FileResponse(ROOT/'ember_video/activity.css')
@router.get('/activity/catalog')
def labels(language:str='he'):
    language=language if language in ('he','ru') else 'he'
    values=read_json(ROOT/'app/locales'/(language+'.json'))
    return {k:v for k,v in values.items() if k.startswith(('ui.local_voice.','server.video.'))}
