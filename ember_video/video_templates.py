"""A finished video saved as a named style and used again for other videos.

A template keeps how the video looks and sounds: subtitles, format, movement, transitions, title design, music and voice.
It does not keep what the video says. Its preview is a copy, so it survives when the source project is archived."""
import difflib,json,shutil,subprocess,threading,time,uuid
from collections import Counter
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from . import media,projects
from .channel_history import normalize
from .config import HOME,t
from .voice_job_io import read_json,write_json

router=APIRouter(prefix='/video-templates')
STORE=HOME/'video-templates'
lock=threading.RLock()
CAPTIONS=('subtitles','position','font_size','margin','caption_style','caption_color','highlight_color','caption_font','caption_weight','caption_stroke_width','caption_stroke_color')
FORMAT=('orientation','preset','resolution')
MIX=('narration_gain','music_gain','music_loop','music_fade','ducking')
OVERRIDES={'style':'caption_style','color':'caption_color','font':'caption_font','font_size':'font_size','weight':'caption_weight','stroke_width':'caption_stroke_width','stroke_color':'caption_stroke_color'}
SCENE=('effect','transition_in','transition_kind','frame_fit','caption','subtitle_mode','clip_volume')
MOTION=('frame_zoom','frame_zoom_end')
TITLE=('font','font_size','color','stroke_color','stroke_width','motion','x','y','width','rotation','opacity','speed','intensity','end_scale','text_role','subtitle_policy','hide_subtitles')
CHOICES=('music','voice','overlays')
Policy=Literal['ask','keep','change']

class Ask(BaseModel):
    """What to do about each part without asking again."""
    model_config=ConfigDict(extra='forbid')
    music:Policy='ask'
    voice:Policy='ask'
    overlays:Policy='ask'

class Save(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=100)
    video_job_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    project_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    notes:str=Field(default='',max_length=4000)

class Edit(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1)
    name:str|None=Field(default=None,min_length=1,max_length=100)
    notes:str|None=Field(default=None,max_length=4000)
    ask:Ask|None=None
    archived:bool|None=None

class Use(BaseModel):
    model_config=ConfigDict(extra='forbid')
    project_id:str=Field(default='',pattern=r'^([a-f0-9]{32})?$')
    revision:int=Field(default=0,ge=0)
    title:str=Field(default='',max_length=200)
    language:Literal['he','ru','en']|None=None
    scene_count:int|None=Field(default=None,ge=1,le=100)
    keep_music:bool|None=None
    keep_voice:bool|None=None
    keep_overlays:bool|None=None

def folder(ident):
    import re
    if not re.fullmatch('[a-f0-9]{32}',ident):raise HTTPException(404,t('video_template_missing'))
    return STORE/ident

def read(ident):
    path=folder(ident)/'template.json'
    if not path.exists():raise HTTPException(404,t('video_template_missing'))
    return read_json(path)

def records(archived=False):
    rows=[read_json(p) for p in STORE.glob('*/template.json')]
    return sorted((r for r in rows if bool(r.get('archived'))==archived),key=lambda r:r['created_at'],reverse=True)

def music_name(ident):
    """The name of a track that can still be used, or nothing."""
    from .music import read_track
    if not ident:return ''
    try:name=read_track(ident)['name']
    except (HTTPException,OSError,ValueError):return ''
    return name if (media.item('music',ident)/'audio.wav').is_file() else ''

def voice_rows():
    try:
        from voice_engine import profiles
        from .i18n import translate
        return {v['id']:v.get('name') or translate(v.get('label_key') or v['id']) for v in profiles()}
    except Exception:return {}  # The list only supplies a name; the saved voice id remains usable.

def public(row,voices=None):
    """Add what can change after saving: whether the music and voice still exist."""
    row=dict(row,poster_url='/video-templates/'+row['id']+'/poster',sample_url='/video-templates/'+row['id']+'/sample' if (folder(row['id'])/'sample.mp4').exists() else '')
    style=dict(row['style']);tracks=[dict(id=i,name=music_name(i)) for i in style['music']]
    style['music']=[x for x in tracks if x['name']];style['music_missing']=sum(not x['name'] for x in tracks)
    if style['voice']:
        voices=voice_rows() if voices is None else voices
        style['voice']=dict(style['voice'],name=voices.get(style['voice']['voice_id'],style['voice']['voice_id']),available=not voices or style['voice']['voice_id'] in voices)
    overlays=[x for x in style['overlays'] if (media.item('assets',x['image_id'])/'image.png').is_file()]
    return dict(row,style=dict(style,overlays=overlays))

# --- Reading the style of a finished video -------------------------------------------------------

def scene_length(scene):
    if scene.get('duration_mode')!='audio':return scene.get('duration',5)
    import soundfile
    return (scene.get('audio_end') or soundfile.info(str(media.audio_path(scene.get('audio_job_id','')))).duration)-scene.get('audio_start',0)

def length_or(scene):
    try:return scene_length(scene)
    except (HTTPException,OSError,RuntimeError,ValueError):return scene.get('duration',5)

def title_style(layer):return {k:layer[k] for k in TITLE+('sound_mode','sound_id','sound_gain','sound_duration') if k in layer}

def repeated_images(scenes):
    """A picture laid over at least half of the scenes is a logo or frame, not content."""
    seen={};count=Counter()
    for scene in scenes:
        for image in {l['image_id'] for l in scene.get('layers',[]) if l.get('kind')=='image'}:count[image]+=1
        for layer in scene.get('layers',[]):
            if layer.get('kind')=='image':seen.setdefault(layer['image_id'],layer)
    return [seen[i] for i,n in count.items() if n>=2 and n*2>=len(scenes)]

def scene_style(scene):
    length=length_or(scene);offset=scene.get('region_offset',0)
    row={k:scene[k] for k in SCENE if k in scene}
    # A fixed enlargement follows the picture; only a moving one belongs to the style.
    if scene.get('frame_zoom_end') is not None:row.update({k:scene.get(k) for k in MOTION})
    row['titles']=[dict(style=title_style(l),start=max(0,l['start']-offset),end=max(.1,l['end']-offset)) for l in scene.get('layers',[]) if l.get('kind','text')=='text']
    row['effects']=[dict(l,start=max(0,l['start']-offset),end=max(.1,l['end']-offset)) for l in scene.get('layers',[]) if l.get('kind','text') not in ('text','image')]
    row.update(music_id=scene.get('music_id',''),music_gain=scene.get('music_gain',.15),seconds=round(length,2))
    return row

def common_caption(words):
    """A look given to nearly every word one by one is the look of the whole video."""
    found=Counter(json.dumps({k:v for k,v in (w.get('caption') or {}).items() if v is not None},sort_keys=True) for w in words)
    if not found:return {}
    value,count=found.most_common(1)[0]
    return {OVERRIDES[k]:v for k,v in json.loads(value).items() if k in OVERRIDES} if count*5>=len(words)*4 else {}

def used_music(options):
    length=Counter()
    for s in options.get('music_segments') or []:length[s['music_id']]+=s['end']-s['start']
    rows=[i for i,_ in length.most_common()]
    if not rows and options.get('music_id'):rows=[options['music_id']]
    gain=next((s['gain'] for s in options.get('music_segments') or [] if s['music_id']==rows[0]),None) if rows else None
    return rows,gain

def used_voice(project):
    found=Counter();specs={}
    for ident in [project.get('audio_job_id','')]+[s.get('audio_job_id','') for s in project.get('scenes',[])]:
        if not ident:continue
        try:spec=read_json(media.AUDIO_HOME/'jobs'/ident/'spec.json')
        except (OSError,ValueError):continue
        if spec.get('mode','tts')!='tts' or not spec.get('voice'):continue
        key=(spec['voice'],spec.get('model') or '',spec.get('language') or '');found[key]+=1;specs.setdefault(key,spec)
    if not found:return None
    key=found.most_common(1)[0][0];spec=specs[key]
    return dict(voice_id=key[0],model=key[1],language=key[2],**{k:spec[k] for k in ('quality','speed','expression') if k in spec})

def extract(project,options,words):
    scenes=project.get('scenes',[]);styles=[scene_style(s) for s in scenes]
    settings={k:options[k] for k in CAPTIONS+FORMAT+MIX if k in options}
    settings.update(common_caption(words));tracks,gain=used_music(options)
    if gain is not None:settings['music_gain']=gain
    for row in styles:
        if row['music_id'] and row['music_id'] not in tracks:tracks.append(row['music_id'])
    total=sum(r['seconds'] for r in styles);cuts=sum(max(1,len(s.get('shots',[]))) for s in scenes)
    prompts=lambda key:[s[key][:600] for s in scenes if s.get(key,'').strip()][:3]
    return dict(settings=settings,music=tracks,background_music=used_music(options)[0][:1],voice=used_voice(project),overlays=repeated_images(scenes),
                opening=styles[0],middle=(styles[1:-1] or styles)[:12],closing=styles[-1],
                scene_count=len(scenes),seconds=round(total,1),seconds_per_picture=round(total/max(1,cuts),1),language=project.get('language','he'),
                examples=dict(image_prompts=prompts('image_prompt'),video_prompts=prompts('video_prompt'),script=' '.join(s.get('script','') for s in scenes).strip()[:800]))

def first_caption(words,length,scenes=()):
    """A moment in which subtitles are on the screen. Ember hides them while a title is shown, so titles are passed over."""
    titles=[];start=0
    for scene in scenes:
        offset=scene.get('region_offset',0)
        titles+=[(start+l['start']-offset,start+l['end']-offset) for l in scene.get('layers',[]) if l.get('kind','text')=='text']
        start+=length_or(scene)
    moments=[(w['start']+w['end'])/2 for w in words if w['start']<length]
    clear=[m for m in moments if not any(a<=m<b for a,b in titles)] or moments
    return next((m for m in clear if m>=length*.2),clear[0] if clear else length*.3)

def make_sample(video,target,start):
    import imageio_ffmpeg
    temporary=target.with_name('sample.part.mp4')
    args=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-loglevel','error','-y','-ss',f'{max(0,start):.2f}','-i',str(video),'-t','8',
          '-vf',"scale='if(gt(iw,ih),-2,min(480,iw))':'if(gt(iw,ih),min(480,ih),-2)'",'-c:v','libx264','-preset','veryfast','-crf','27','-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-movflags','+faststart',str(temporary)]
    try:
        subprocess.run(args,check=True,timeout=120,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        temporary.replace(target)
    except (OSError,subprocess.SubprocessError):temporary.unlink(missing_ok=True)  # The picture is enough for a preview.

def free_name(name,ident=''):
    name=' '.join(name.split())
    if not name:raise HTTPException(400,t('video_template_name_needed'))
    if any(r['id']!=ident and normalize(r['name'])==normalize(name) for r in records()):raise HTTPException(409,t('video_template_name_taken').replace('{name}',name))
    return name

@router.post('/save')
def save(body:Save):
    pid=body.project_id;jid=body.video_job_id
    if not jid:
        if not pid:raise HTTPException(400,t('video_template_source_needed'))
        from .video_library import project_row
        jid=project_row(projects.read(pid))['main_video_id']
        if not jid:raise HTTPException(409,t('video_template_source_needed'))
    state=media.state(jid);source=media.item('jobs',jid)
    if state.get('status')!='ready' or state.get('kind') not in ('render','import_video') or not (source/'output.mp4').is_file():raise HTTPException(409,t('media_not_ready'))
    spec=read_json(source/'spec.json');project=spec['project'];options=spec.get('options') or {}
    if pid and project.get('id')!=pid:raise HTTPException(409,t('project_conflict'))
    words=(spec.get('alignment') or {}).get('words',[])
    # A video file brought from elsewhere holds no settings to learn from.
    if spec['kind']=='import_video' or not project.get('scenes'):raise HTTPException(409,t('video_template_no_style'))
    with lock:
        name=free_name(body.name);ident=uuid.uuid4().hex;work=STORE/('new-'+ident);work.mkdir(parents=True)
        try:
            length=state.get('duration') or 10;moment=first_caption(words,length,project['scenes'])
            from .video_library import make_poster
            make_poster(source/'output.mp4',work/'poster.jpg',seconds=moment)
            make_sample(source/'output.mp4',work/'sample.mp4',min(moment-1,max(0,length-8)))
            row=dict(id=ident,name=name,notes=body.notes,revision=1,archived=False,created_at=time.time(),ask=Ask().model_dump(),
                     source=dict(project_id=project.get('id',''),video_job_id=jid,title=project.get('title','')),style=extract(project,{**project.get('output',{}),**options},words))
            write_json(work/'template.json',row);work.rename(STORE/ident)
        except Exception as error:
            shutil.rmtree(work,ignore_errors=True)
            if isinstance(error,HTTPException):raise
            raise HTTPException(500,t('video_template_failed')) from error
    return public(row)

# --- Finding and editing -------------------------------------------------------------------------

def words_match(wanted,said):
    """Names are spoken inside a sentence and often with a Hebrew prefix letter."""
    return wanted==said or len(wanted)>=3 and (said.endswith(wanted) and len(said)-len(wanted)<=2) or len(wanted)>=4 and difflib.SequenceMatcher(None,wanted,said).ratio()>=.8

def find(query):
    """Rank templates for a free sentence. The second value says whether the first one is clearly meant."""
    import re
    said=normalize(query);tokens=re.findall(r'\w+',said);rows=[]
    for row in records():
        name=re.findall(r'\w+',normalize(row['name']))
        if normalize(row['name'])==said:return [row],True
        hit=sum(any(words_match(w,s) for s in tokens) for w in name)/max(1,len(name))
        notes=normalize(row['notes'])
        rows.append((hit,len(name) if hit==1 else 0,sum(len(s)>=4 and s in notes for s in tokens),row))
    rows.sort(key=lambda r:r[:3],reverse=True)
    close=[r for r in rows if r[0]>0 or r[2]>0]
    certain=bool(close) and close[0][0]==1 and (len(close)==1 or close[1][:2]!=close[0][:2])
    return [r[3] for r in close],certain

@router.get('/data')
def listing(query:str='',archived:bool=False):
    rows=records(archived)
    if query.strip() and not archived:rows=find(query[:500])[0]
    voices=voice_rows() if rows else {}
    return dict(items=[public(r,voices) for r in rows],archived_count=len(records(True)))

@router.get('/find')
def resolve(query:str):
    rows,certain=find(query[:500])
    return dict(template=public(rows[0]) if certain else None,candidates=[dict(id=r['id'],name=r['name'],notes=r['notes']) for r in rows[:10] or records()[:10]])

@router.get('/{ident}')
def one(ident:str):return public(read(ident))

@router.post('/{ident}')
def edit(ident:str,body:Edit):
    with lock:
        row=read(ident)
        if row['revision']!=body.revision:raise HTTPException(409,t('project_conflict'))
        returning=body.archived is False and row['archived']
        if body.name is not None or returning:row['name']=free_name(body.name if body.name is not None else row['name'],ident)
        if body.notes is not None:row['notes']=body.notes
        if body.ask is not None:row['ask']=body.ask.model_dump()
        if body.archived is not None:row['archived']=body.archived
        row['revision']+=1;write_json(folder(ident)/'template.json',row)
        return public(row)

@router.get('/{ident}/poster')
def poster(ident:str):
    read(ident);return FileResponse(folder(ident)/'poster.jpg',media_type='image/jpeg')

@router.get('/{ident}/sample')
def sample(ident:str):
    read(ident);path=folder(ident)/'sample.mp4'
    if not path.exists():raise HTTPException(404,t('missing'))
    return FileResponse(path,media_type='video/mp4')

# --- Using a template ----------------------------------------------------------------------------

def parts(row):
    """Only what this template really has is worth a question."""
    style=row['style'];found={}
    if style['music']:found['music']=', '.join(x['name'] for x in style['music'])
    if style['voice'] and style['voice']['available']:found['voice']=style['voice']['name']
    if style['overlays']:found['overlays']=str(len(style['overlays']))
    return found

def choices(row,body):
    answers={};questions=[]
    for key,value in parts(row).items():
        said=getattr(body,'keep_'+key)
        if said is None and row['ask'][key]!='ask':said=row['ask'][key]=='keep'
        if said is None:questions.append(dict(id='keep_'+key,question=t('video_template_ask_'+key).replace('{name}',value)))
        answers[key]=said
    return answers,questions

def fit_time(layer,old,new,offset):
    start,end=layer['start'],layer['end']
    if start<=.1 and end>=old-.1:start,end=0,new
    elif start>=new:start,end=new*start/max(old,.1),new*end/max(old,.1)
    end=min(new,end)
    if end<=start:start=max(0,end-.1)
    return dict(layer,start=round(start+offset,3),end=round(max(end,start+.05)+offset,3))

def dress(scene,style,first,keep_music,overlays):
    """Give one scene the style. Its text, pictures, recording and length stay as they are."""
    scene.update({k:style[k] for k in SCENE+MOTION if k in style and style[k] is not None})
    if first:scene['transition_in']=0
    if keep_music and style['music_id'] and music_name(style['music_id']):scene.update(music_id=style['music_id'],music_gain=style['music_gain'])
    layers=scene.setdefault('layers',[]);length=length_or(scene);offset=scene.get('region_offset',0);number=0
    for layer in layers:
        if layer.get('kind','text')=='text' and style['titles']:
            layer.update(style['titles'][min(number,len(style['titles'])-1)]['style']);number+=1
    # Using the same template twice must not stack the same effect again.
    have={(l.get('kind'),l.get('sticker') if l.get('kind')=='sticker' else '') for l in layers}
    extra=[fit_time(l,style['seconds'],length,offset) for l in style['effects'] if (l['kind'],l.get('sticker') if l['kind']=='sticker' else '') not in have]
    images={l.get('image_id') for l in layers if l.get('kind')=='image'}
    extra+=[dict(l,start=offset,end=offset+length) for l in overlays if l['image_id'] not in images]
    layers.extend(extra[:max(0,16-len(layers))])

@router.post('/{ident}/use')
def use(ident:str,body:Use):
    row=public(read(ident))
    if row['archived']:raise HTTPException(404,t('video_template_missing'))
    answers,questions=choices(row,body)
    if questions:return dict(status='needs_answers',changed=False,template=dict(id=row['id'],name=row['name'],notes=row['notes']),questions=questions)
    style=row['style']
    with projects.lock:
        if body.project_id:
            project=projects.read(body.project_id)
            if body.revision!=project['revision']:raise HTTPException(409,t('project_conflict'))
        else:
            from .i18n import translate
            if not body.title.strip():raise HTTPException(400,t('video_template_title_needed'))
            count=body.scene_count or min(100,style['scene_count']);word=translate('ui.local_voice.media_default_scene')
            project=dict(title=body.title.strip(),revision=0,language=body.language or style['language'],
                         scenes=[projects.Scene(id=uuid.uuid4().hex,title=f'{word} {n+1}').model_dump() for n in range(count)])
            project['output']=projects.OutputSettings().model_dump()
        scenes=project['scenes'];last=len(scenes)-1;wanted=[]
        for n,scene in enumerate(scenes):
            look=style['opening'] if n==0 else style['closing'] if n==last else style['middle'][(n-1)%len(style['middle'])]
            dress(scene,look,n==0,bool(answers.get('music')),style['overlays'] if answers.get('overlays') else [])
            if look['titles'] and not any(l.get('kind','text')=='text' for l in scene['layers']):wanted.append(dict(scene_id=scene['id'],titles=look['titles']))
        output={**project.get('output',{}),**style['settings']};background=next((i for i in style['background_music'] if music_name(i)),'')
        if answers.get('music') and background:output.update(music_id=background,music_segments=[],music_offset=0)
        project['output']=output
        try:checked=projects.Project(**{k:v for k,v in project.items() if k in projects.Project.model_fields})
        except ValueError as error:raise HTTPException(400,t('invalid')) from error
        saved=projects.save(body.project_id or uuid.uuid4().hex,checked,creating=not body.project_id)
        receipt=dict(template_id=ident,name=row['name'],notes=row['notes'],revision=saved['revision'],used_at=time.time(),keep={k:v for k,v in answers.items()},
                     voice=style['voice'] if answers.get('voice') else None,seconds_per_picture=style['seconds_per_picture'],examples=style['examples'])
        projects.write_json(projects.folder(saved['id'])/'video-template.json',receipt)
    return dict(status='applied',changed=True,project_id=saved['id'],revision=saved['revision'],created=not body.project_id,template=receipt,
                title_suggestions=wanted,next_steps=t('video_template_next'))

def used_by(pid):
    path=projects.folder(pid)/'video-template.json'
    return read_json(path) if path.exists() else None

project_router=APIRouter()
@project_router.get('/projects/{pid}/video-template')
def project_template(pid:str):
    projects.read(pid);return used_by(pid) or {}
