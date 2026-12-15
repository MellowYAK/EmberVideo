"""Channel history derived from the publishing ledger, never inferred from titles."""
import unicodedata
from fastapi import APIRouter,Query
from . import projects,social,youtube,tiktok,buffer_social

router=APIRouter(prefix='/channel-history')
CONFIRMED={'published','scheduled'}

def index():
    names={c['id']:c.get('title') or c['id'] for c in youtube.channels()+tiktok.channels()+buffer_social.channels()}
    result={}
    for p in social.publications():
        cid=p.get('channel_id','')
        row={k:p.get(k,'') for k in ('id','project_id','video_job_id','platform','channel_id','title','language','status','remote_id','url','privacy','publish_at','created_at')}
        row['channel_name']=names.get(cid,cid or p['platform'])
        row['upload_confirmed']=p['status'] in CONFIRMED and bool(p.get('remote_id'))
        result.setdefault(p['project_id'],[]).append(row)
    return result

def labels(manual,publications):
    result=[dict(x) for x in manual]
    for p in publications:
        if not p['upload_confirmed']:continue
        if not any(x['platform']==p['platform'] and x.get('channel_id')==p['channel_id'] for x in result):
            result.append(dict(platform=p['platform'],channel_id=p['channel_id'],name=p['channel_name']))
    return result

def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

@router.get('')
def listing(channel_id:str='',platform:str='',query:str='',language:str='',offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
    from .project_tracking import read
    ledger=index();rows=[];channels={}
    for p in projects.listing():
        pubs=ledger.get(p['id'],[]);assigned=labels(read(p['id'])['labels'],pubs)
        associations=assigned+[dict(platform=x['platform'],channel_id=x['channel_id'],name=x['channel_name']) for x in pubs]
        for label in associations:
            key=(label['platform'],label.get('channel_id',''),label['name'])
            channels[key]=label
        if (channel_id or platform) and not any((not channel_id or x.get('channel_id')==channel_id) and (not platform or x['platform']==platform) for x in associations):continue
        if language and p.get('language')!=language:continue
        script='\n'.join(s.get('script','') for s in p.get('scenes',[]))
        searchable=normalize(' '.join([p['title'],script]+[x['title'] for x in pubs]))
        if not all(word in searchable for word in normalize(query).split()):continue
        versions=[]
        for path in (projects.folder(p['id'])/'video-versions').glob('*.json'):
            from .voice_job_io import read_json
            version=read_json(path)
            from .media import item
            if (item('jobs',version['video_job_id'])/'output.mp4').is_file():versions.append(version['video_job_id'])
        rows.append(dict(project_id=p['id'],title=p['title'],language=p.get('language'),script_excerpt=script[:5000],labels=assigned,publications=pubs,ready_video_ids=versions,created_or_updated=projects.path(p['id']).stat().st_mtime))
    rows.sort(key=lambda x:x['created_or_updated'],reverse=True)
    return dict(items=rows[offset:offset+limit],total=len(rows),offset=offset,next_offset=offset+limit if offset+limit<len(rows) else None,channels=list(channels.values()),source='local_publication_ledger',external_uploads_included=False)
