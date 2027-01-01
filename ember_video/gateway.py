"""Media MCP surface. Never exposes game, filesystem or service controls."""
import os,sys,json,time,secrets,hmac,hashlib,html
from pathlib import Path
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ember_video.config import HOME,PUBLIC,t
from ember_video.i18n import CATALOGS
from ember_video import auth,audio_client
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import HTMLResponse,RedirectResponse,Response,JSONResponse
from mcp.server.fastmcp import FastMCP
from ember_video.mcp_diagnostics import ObservedFastMCP
from mcp.server.auth.settings import AuthSettings,ClientRegistrationOptions,RevocationOptions
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

# stdio inherits the local user's permissions; HTTP retains OAuth protection.
STDIO = os.environ.get("EMBER_MCP_TRANSPORT") == "stdio"
READ=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False)
WRITE=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False)
EXTERNAL_WRITE=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=True)
# What an assistant reads is English and written for any AI client, whatever the interface language is.
def english(key):return CATALOGS['en']['server.video.'+key]
GUIDE=('instructions','project_video_workflow','scene_image_workflow','video_template_guide','upload_state_guide','avoid_guide','stock_guide','download_guide','social_guide','activity_tool','recovery_guide')
mcp=ObservedFastMCP('Ember Video',instructions='\n\n'.join(map(english,GUIDE)),stateless_http=True,json_response=True,
    auth_server_provider=None if STDIO else auth.provider,
    auth=None if STDIO else AuthSettings(issuer_url=PUBLIC,resource_server_url=PUBLIC+'/mcp',validate_token_resource=True,required_scopes=['audio'],client_registration_options=ClientRegistrationOptions(enabled=True,valid_scopes=['audio'],default_scopes=['audio']),revocation_options=RevocationOptions(enabled=True)),
    transport_security=TransportSecuritySettings(allowed_hosts=[urlsplit(PUBLIC).netloc,'127.0.0.1:8893','testserver'],allowed_origins=[PUBLIC]))

def receipt(jid):
    import re
    if not re.fullmatch('[a-f0-9]{24}',jid):raise ValueError(t('missing'))
    path=HOME/'jobs'/f'{jid}.json'
    if not path.is_file():raise ValueError(t('missing'))
    return json.loads(path.read_text(encoding='utf-8'))
def signing_key():
    from ember_video.media_signing import signing_key as shared_key
    return shared_key(HOME)
def signature(jid,expires):return hmac.new(signing_key(),f'{jid}:{expires}'.encode(),hashlib.sha256).hexdigest()

@mcp.tool(description=english('capabilities'),annotations=READ)
def get_media_capabilities()->dict:
    from scripts.speech_director import STYLES
    guide=dict(supported_tags=list(STYLES),pause_seconds=dict(min=0,max=2),syntax=t('delivery'),writing=t('writing'),pronunciation=t('pronunciation'),limitations=t('acting_limits'),examples={lang:t('example_'+lang) for lang in ('he','ru','en')})
    guide['transcription']=t('transcribe_tool')
    guide['dubbing']=dict(capabilities=audio_client.request('/dubbing/capabilities'),workflow=t('dub_create_tool'),editing=t('dub_edit_tool'),export=t('dub_action_tool'))
    return dict(scene_transitions=['dissolve','page_turn'],scene_transitions_guide=t('page_turn_guide'),audio_batch_guide=t('audio_batch_tool'),voice_engine_control=audio_client.request('/engines/control'),voice_engine_control_guide=t('engine_control_tool'),dubbing=guide['dubbing'],tiktok_downloads=True,source_platforms=['youtube','tiktok'],image_to_video=audio_client.request("/image-video/capabilities"),music_timeline=True,music_timeline_guide=t('music_timeline_tool'),animation_guide=t('animation_guide'),youtube_downloads=True,youtube_download_guide=english('download_guide'),stock_videos=True,stock_visual_review=True,stock_video_guide=english('stock_guide'),scene_image_workflow=english('scene_image_workflow'),project_video_workflow=english('project_video_workflow'),audio=True,images=True,image_generation=audio_client.request("/text-image/capabilities"),video=True,music=True,sound_effects=True,sound_effects_guide=t("sfx_guide"),youtube=any(row.get("connected") and row.get("platform")=="youtube" for row in audio_client.request("/social/connections")),social=audio_client.request('/social/connections'),formats=audio_client.request('/media/formats'),music_guide=t('music_guide'),social_guide=english('social_guide'),media_guide=english('media_guide'),languages=['he','ru','en'],models=audio_client.request('/models'),model_guidance=t('model_guidance'),voice_script_guide=t('voice_script_guide'),dialogue_guide=t('dialogue_guide'),instructions=english('instructions'),delivery=t('delivery'),speech_guide=guide,processing=audio_client.request('/processing'))

@mcp.tool(description=english('engine_control_tool'),annotations=WRITE)
def control_voice_engine(action:Literal['status','load','select','release','configure']='status',model:Literal['chatterbox','espeech_ru','cosyvoice3','qwen3_1_7b']|None=None,keep_warm:bool|None=None,voice_id:str|None=None,language:Literal['he','ru','en']='he',allow_multiple:bool|None=None)->dict:
    if action=='status':return audio_client.request('/engines/control')
    if voice_id:voice_id=selection_id(voice_id,language,model)
    return audio_client.request('/engines/control',dict(action=action,model=model,keep_warm=keep_warm,allow_multiple=allow_multiple,voice_id=voice_id,language=language))

def selection_id(value,language=None,model=None):
    from ember_video.voice_selection import select_voice
    try:
        return select_voice(value,audio_client.request('/voices'),language,model)
    except ValueError as error:
        raise ValueError(t('missing')) from error

@mcp.tool(description=english('voices')+'\n'+english('voices_kind_tool'),annotations=READ)
def list_voices(language:Literal['all','he','ru','en']='all',gender:Literal['all','male','female','unknown']='all',model:Literal['chatterbox','qwen3_1_7b','espeech_ru','cosyvoice3']|None=None,kind:Literal['all','fine_tuned','sample','engine']='all',query:str='')->dict:
    from ember_video.voice_packs import search
    catalog=audio_client.request('/voice-catalog');rows=search(catalog['voices'],query[:200],language,gender,kind,model)
    counts={k:sum(row['kind']==k for row in rows) for k in ('fine_tuned','sample','engine')}
    return {**catalog,'counts':counts,'voices':rows}

@mcp.tool(description=english('voice_profiles_tool'),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=True,openWorldHint=False))
def manage_voice_profiles(action:Literal['list','save','apply','rename','share','keep_private','delete']='list',voice_id:str='',profile_id:str='',name:str='',note:str='',settings:dict|None=None)->dict:
    import re
    if action in ('list','save') and voice_id and voice_id not in {v['id'] for v in audio_client.request('/voices')}:raise ValueError(t('missing'))
    if action=='list':
        data=audio_client.request('/voice-profiles')
        return dict(profiles=[p for p in data['profiles'] if not voice_id or p['voice_id']==voice_id])
    if action=='save':return audio_client.request('/voice-profiles',dict(voice_id=voice_id,name=name,note=note,settings=settings))
    if not re.fullmatch(r'profile_[a-f0-9]{16}',profile_id):raise ValueError(t('invalid'))
    return audio_client.request('/voice-profiles/'+profile_id,dict(action=action,name=name))

@mcp.tool(description=english('voice_repository_tool'),annotations=READ)
def find_downloadable_voices(query:str='',language:Literal['all','he','ru','en']='all',gender:Literal['all','male','female','unknown']='all',kind:Literal['all','fine_tuned','sample']='all',model:Literal['chatterbox','qwen3_1_7b','espeech_ru','cosyvoice3']|None=None)->dict:
    from ember_video.voice_packs import search
    data=audio_client.request('/voice-packs')
    return dict(online=data['online'],total=len(data['voices']),voices=search(data['voices'],query[:200],language,gender,kind,model))

@mcp.tool(description=english('voice_repository_download_tool'),annotations=EXTERNAL_WRITE)
def download_voice(voice_id:str)->dict:
    row=next((v for v in audio_client.request('/voice-packs')['voices'] if v['id']==voice_id),None)
    if not row:raise ValueError(t('missing'))
    if row['installed']:return dict(voice_id=voice_id,status='installed')
    return dict(audio_client.request('/voice-packs/'+voice_id,{}),voice_id=voice_id)

@mcp.tool(description=english('voice_share_tool'),annotations=WRITE)
def prepare_voice_for_sharing(voice_id:str,owner_permission_confirmed:bool)->dict:
    if voice_id not in {v['id'] for v in audio_client.request('/voices')}:raise ValueError(t('missing'))
    return audio_client.request('/voice-packs/share/'+voice_id,dict(permission=owner_permission_confirmed))

@mcp.tool(description=english('voice_share_many_tool'),annotations=WRITE)
def prepare_voices_for_sharing(voice_ids:list[str],owner_permission_confirmed:bool)->dict:
    if not 1<=len(voice_ids)<=100:raise ValueError(t('invalid'))
    return audio_client.request('/voice-packs/share-many',dict(permission=owner_permission_confirmed,voices=voice_ids))

@mcp.tool(description=english('create')+' '+english('hebrew_profile_tool'),annotations=WRITE)
def create_audio(request_id:str,text:str,voice_id:str,language:Literal['he','ru','en'],use_saved:bool=True,quality:Literal['quality','fast','super_fast','ultra_fast']='quality',speed:float|None=None,expression:float=.5,pronunciations:dict[str,str]|None=None,delivery_settings:dict|None=None,model:Literal['chatterbox','qwen3_1_7b','espeech_ru','cosyvoice3']|None=None,letter_rules:dict[str,str]|None=None,voice_script:str|None=None,cleanup:Literal['off','resemble']|None=None,project_id:str='',hebrew_profile:Literal['A','B']|None=None)->dict:
    import re
    if not re.fullmatch('[a-zA-Z0-9_-]{8,100}',request_id) or not 1<=len(text)<=20000 or (speed is not None and not .7<=speed<=1.5) or not 0<=expression<=1:raise ValueError(t('invalid'))
    voice_id=selection_id(voice_id,language,model)
    spec=dict(mode='tts',text=text,voice=voice_id,language=language,use_saved=use_saved,quality=quality,speed=1 if speed is None else speed,expression=expression,pronunciations=pronunciations or {},letter_rules=letter_rules or {})
    if speed is not None:spec['speed_override']=speed
    if cleanup is not None:spec['cleanup_override']=cleanup
    if hebrew_profile is not None and language=='he':spec['hebrew_profile']=hebrew_profile
    if delivery_settings is not None or model is not None or voice_script is not None:
        from ember_video.voice_processing import Processing
        delivery_settings=delivery_settings or {}
        allowed={'expression','sentence_pause','comma_pause','auto_pause_scale','paragraph_pause','question_pause','phrasing'}
        if not set(delivery_settings)<=allowed:raise ValueError(t('invalid'))
        saved=audio_client.request('/processing') if use_saved else {}
        base={**saved.get('global',{}),**saved.get('voices',{}).get(voice_id,{})} if use_saved else {k:spec[k] for k in ('quality','speed','expression')}
        settings=Processing(**{**base,**delivery_settings,**({'model':model} if model is not None else {})}).model_dump()
        spec.update(settings,use_saved=False)
        if language=='he' and settings['model']=='chatterbox':
            # Leave out what was not chosen, so that the studio fills in the Hebrew profile.
            factory=Processing().model_dump();own=voice_id in saved.get('voices',{})
            for key in ('hebrew_frontend','phrasing')+(('quality',) if use_saved else ()):
                if key not in delivery_settings and (hebrew_profile or not own and settings[key]==factory[key]):spec.pop(key,None)
        spec['pronunciations']={**settings['pronunciations'],**(pronunciations or {})}
        spec['letter_rules']={**settings['letter_rules'],**(letter_rules or {})}
        if voice_script is not None:
            from ember_video.voice_script import parse
            parse(voice_script)
            spec['voice_script']=voice_script
    if project_id:audio_client.request('/projects/'+media_id(project_id))
    fingerprint=hashlib.sha256(json.dumps(dict(spec,**({'project_id':project_id} if project_id else {})),sort_keys=True).encode()).hexdigest()
    # Serialize deduplication before submission, including simultaneous retries.
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE');old=auth.get(c,'job_request',request_id)
        if old:
            if old['fingerprint']!=fingerprint:raise ValueError(t('conflict'))
            if project_id:attach_project_media(project_id,'audio',old['job_id'])
            return dict(job_id=old['job_id'],reused=True,project_id=project_id,monitor_url=activity_link(project_id))
        job=audio_client.request('/jobs',spec,form=True);jid=job['id']
        folder=HOME/'jobs';folder.mkdir(parents=True,exist_ok=True)
        (folder/f'{jid}.json').write_text(json.dumps(dict(job_id=jid,created_at=time.time())),encoding='utf-8')
        auth.put(c,'job_request',request_id,dict(job_id=jid,fingerprint=fingerprint))
    if project_id:attach_project_media(project_id,'audio',jid)
    return dict(job_id=jid,status='queued',project_id=project_id,monitor_url=activity_link(project_id))

@mcp.tool(description=english('audio_batch_tool')+' '+english('hebrew_profile_tool'),annotations=WRITE)
def create_audio_batch(request_id:str,items:list[dict])->dict:
    result=audio_client.request('/jobs/batch',dict(request_id=request_id,items=items))
    for item in result['items']:
        folder=HOME/'jobs';folder.mkdir(parents=True,exist_ok=True)
        (folder/(item['id']+'.json')).write_text(json.dumps(dict(job_id=item['id'],created_at=time.time())),encoding='utf-8')
    return dict(items=result['items'],monitor_url=activity_link())

@mcp.tool(description=english('job'),annotations=READ)
def get_audio_job(job_id:str)->dict:
    receipt(job_id);state=audio_client.request('/jobs/'+job_id)
    if state['status']=='ready':
        expires=int(time.time())+3600
        state['audio_url']=PUBLIC+f'/audio/{job_id}?expires={expires}&signature={signature(job_id,expires)}'
        if state.get('original_audio'):state['original_audio_url']=PUBLIC+f'/audio/{job_id}?original=true&expires={expires}&signature={signature(job_id+"-original",expires)}'
    state['monitor_url']=activity_link()
    return state

@mcp.tool(description=english('settings'),annotations=READ)
def get_voice_settings()->dict:return audio_client.request('/processing')

@mcp.tool(description=english('save_settings')+' '+english('hebrew_profile_tool'),annotations=WRITE)
def save_voice_settings(voice_id:str,settings:dict)->dict:
    if voice_id not in {v['id'] for v in audio_client.request('/voices')}:raise ValueError(t('missing'))
    return audio_client.request('/processing',dict(scope=voice_id,settings=settings))

@mcp.tool(description=english('voice_favorite_tool'),annotations=WRITE)
def set_voice_favorite(voice_id:str,favorite:bool)->dict:
    if voice_id not in {v['id'] for v in audio_client.request('/voices')}:raise ValueError(t('missing'))
    return audio_client.request('/voice-designer/favorites/'+voice_id,dict(favorite=favorite))

@mcp.tool(description=english('voice_details_tool')+' '+english('voice_describe_tool'),annotations=WRITE)
def edit_voice_details(voice_id:str,name:str|None=None,category:str|None=None,language:Literal['he','ru','en']|None=None,gender:Literal['male','female','unknown']|None=None,tags:list[str]|None=None,add_tags:list[str]|None=None,remove_tags:list[str]|None=None,uses:list[Literal['story','podcast','ads','character','dialogue','learning','news','calm']]|None=None,tagline:dict[str,str]|None=None,description:dict[str,str]|None=None,folder:str|None=None,variation:str|None=None)->dict:
    voice=next((v for v in audio_client.request('/voices') if v['id']==voice_id),None)
    if not voice:raise ValueError(t('missing'))
    changes={k:v for k,v in dict(name=name,category=category,language=language,gender=gender,tags=tags,uses=uses,tagline=tagline,description=description,group=folder,variation=variation).items() if v is not None}
    if add_tags or remove_tags:
        drop={' '.join(x.split()).casefold() for x in remove_tags or []}
        changes['tags']=[x for x in (changes.get('tags',voice.get('tags')) or []) if x.casefold() not in drop]+list(add_tags or [])
    if not changes:raise ValueError(t('invalid'))
    return audio_client.request('/voices/'+voice_id+'/details',changes)

@mcp.tool(description=english('voice_folder_tool'),annotations=WRITE)
def put_voices_in_folder(folder:str,voice_ids:list[str],variations:dict[str,str]|None=None,rename_to:str='')->dict:
    from .voice_groups import clean,inside
    folder=clean('group',folder);rows=audio_client.request('/voices');chosen=list(dict.fromkeys(voice_ids))
    if rename_to:
        old=next((v['group'] for v in rows if v.get('group') and inside(v['group'].casefold(),folder.casefold())),'')
        if not old or not folder:raise ValueError(t('missing'))
        old='/'.join(old.split('/')[:folder.count('/')+1]);chosen=list(dict.fromkeys([v['id'] for v in rows if v.get('group')==old]+chosen))
        # A plain new name keeps the folder where it is.
        folder=rename_to if '/' in rename_to else '/'.join([*old.split('/')[:-1],rename_to])
    elif not chosen:raise ValueError(t('invalid'))
    return audio_client.request('/voice-folders',dict(name=folder,previous=old if rename_to else '',voices=[dict(id=i,variation=(variations or {}).get(i)) for i in chosen]))

@mcp.tool(description=english('move_folder_tool'),annotations=WRITE)
def move_voice_folder(folder:str='',into:str='',contents_only:bool=False,undo:str='')->dict:
    if undo:return audio_client.request('/voice-folders/undo',dict(undo=undo))
    return audio_client.request('/voice-folders/move',dict(source=folder,target=into,contents=contents_only))

def activity_link(project_id=''):
    expires=int(time.time())+3600
    return PUBLIC+f'/activity?expires={expires}&signature={signature("activity",expires)}'+('&view=projects&project_id='+media_id(project_id) if project_id else '')

@mcp.tool(description=english('activity_tool'),annotations=READ)
def get_activity_monitor(limit:int=20,project_id:str='')->dict:
    if not 1<=limit<=50:raise ValueError(t('invalid'))
    expires=int(time.time())+3600
    sig=signature('activity',expires)
    result=audio_client.request(f'/activity/data?offset=0&limit={limit}'+('&project_id='+media_id(project_id) if project_id else ''))
    result['events']=result['events'][:20]
    if 'projects' in result:
        result['projects']=[p for p in result['projects'] if p['id']==project_id] if project_id else result['projects'][:limit]
    for row in result['jobs']:
        if row.get('result'):
            if row['source']=='dubbing':row['result']['url']=dubbing_links({'id':row['id'],'output_run':True})['video_url']
            else:row['result']['url']=PUBLIC+f'/activity-file/{row["source"]}/{row["id"]}?expires={expires}&signature={sig}'
    sign_project_results(result,expires,sig)
    return dict(result,monitor_url=activity_link(project_id),expires_at=expires,guide=english('activity_tool'))

def sign_project_results(result,expires,sig):
    for project in result.get('projects',[]):
        for row in project.get('videos',[])+project.get('active',[]):
            if row.get('result'):row['result']['url']=PUBLIC+f'/activity-file/{row["source"]}/{row["id"]}?expires={expires}&signature={sig}'

@mcp.tool(description=english('tracking_guide'),annotations=READ)
def get_project_tracking(project_id:str)->dict:
    return dict(audio_client.request('/projects/'+media_id(project_id)+'/tracking'),monitor_url=activity_link(project_id))

@mcp.tool(description=english('avoid_guide'),annotations=READ)
def get_word_avoidance()->dict:
    return audio_client.request('/word-avoidance/policy')

@mcp.tool(description=english('avoid_save_tool'),annotations=WRITE)
def save_word_avoidance(revision:int,rules:list[dict],enabled:bool=True)->dict:
    from ember_video.word_avoidance import Policy
    body=Policy(revision=revision,rules=rules,enabled=enabled)
    return audio_client.request('/word-avoidance/policy',body.model_dump())

@mcp.tool(description=english('avoid_preview_tool'),annotations=READ)
def preview_word_avoidance(text:str,language:Literal['ru','he','en','ar']='ru')->dict:
    return audio_client.request('/word-avoidance/preview',dict(text=text,language=language))

@mcp.tool(description=english('recovery_guide'),annotations=READ)
def get_chat_recovery(channel:str='',series:str='',project_id:str='',offset:int=0,limit:int=20)->dict:
    from urllib.parse import urlencode
    if offset<0 or not 1<=limit<=50 or len(channel)>120 or len(series)>120:raise ValueError(t('invalid'))
    if project_id:media_id(project_id)
    result=audio_client.request('/recovery/context?'+urlencode(dict(channel=channel,series=series,project_id=project_id,offset=offset,limit=limit)))
    pid=result.get('current',{}).get('project_id')
    if pid:result['monitor_url']=activity_link(pid)
    return result

@mcp.tool(description=english('recovery_save_guide'),annotations=WRITE)
def save_chat_recovery(channel:str,revision:int,series:str='',aliases:list[str]|None=None,recipe:str='',project_id:str='',pending_request:str='')->dict:
    from ember_video.chat_recovery import Save
    body=Save(channel=channel,revision=revision,series=series,aliases=aliases or [],recipe=recipe,project_id=project_id,pending_request=pending_request)
    return audio_client.request('/recovery/profile',body.model_dump())

@mcp.tool(description=english('tracking_guide'),annotations=WRITE)
def set_project_tracking(project_id:str,revision:int,tasks:list[dict]|None=None,labels:list[dict]|None=None)->dict:
    from ember_video.project_tracking import Update
    body=Update(revision=revision,tasks=tasks,labels=labels)
    return dict(audio_client.request('/projects/'+media_id(project_id)+'/tracking',body.model_dump()),monitor_url=activity_link(project_id))

@mcp.tool(description=english('training_guide'),annotations=READ)
def get_voice_training(session_id:str='',offset:int=0,limit:int=50)->dict:
    if session_id:validate_training_id(session_id)
    if offset<0 or not 1<=limit<=100:raise ValueError(t('invalid'))
    data=audio_client.request('/voice-training/sessions'+('/'+session_id+f'?offset={offset}&limit={limit}' if session_id else ''))
    if session_id:
        expires=int(time.time())+3600
        for clip in data.get('clips',[]):
            cid=clip['id'];sig=media_signature(session_id,'training-'+cid,expires)
            clip['audio_url']=PUBLIC+f'/training-clip/{session_id}/{cid}?expires={expires}&signature={sig}'
    return dict(data=data,guide=t('training_guide'))

@mcp.tool(description=english('training_guide'),annotations=WRITE)
def create_voice_training(request_id:str,name:str,language:Literal['he','ru'],voice_id:str='',accent:str='',engine:Literal['auto','chatterbox','espeech_ru','cosyvoice3']='auto')->dict:
    from ember_video.voice_training import Create
    body=Create(name=name,language=language,voice_id=voice_id,accent=accent,engine=engine)
    return media_request(request_id,'/voice-training/sessions',body.model_dump())

@mcp.tool(description=english('training_guide'),annotations=WRITE)
def review_voice_training(session_id:str,revision:int,clips:list[dict],partial:bool=True)->dict:
    from ember_video.voice_training import Review
    validate_training_id(session_id);body=Review(revision=revision,clips=clips,partial=partial)
    return audio_client.request('/voice-training/sessions/'+session_id+'/review',body.model_dump())

@mcp.tool(description=english('training_guide'),annotations=WRITE)
def control_voice_training(session_id:str,action:Literal['prepare','train','cancel','retry','register'],revision:int=0,steps:int=500,max_minutes:int=60)->dict:
    from ember_video.voice_training import Train
    validate_training_id(session_id)
    body=Train(revision=revision,steps=steps,max_minutes=max_minutes).model_dump() if action=='train' else {}
    return dict(audio_client.request('/voice-training/sessions/'+session_id+'/'+action,body,timeout=60),monitor_url=activity_link())

def validate_training_id(value):
    import re
    if not re.fullmatch('[a-f0-9]{24}',value):raise ValueError(t('missing'))

@mcp.tool(description=english('voice_design_tool'),annotations=WRITE)
def create_blended_voice(request_id:str,name:str,sources:list[dict],language:Literal['ru','en']='ru',gender:Literal['male','female','unknown']='male',bass:float=0,mid:float=0,treble:float=0)->dict:
    from ember_video.voice_designer import Design
    body=Design(name=name,sources=sources,language=language,gender=gender,bass=bass,mid=mid,treble=treble)
    return media_request(request_id,'/voice-designer/jobs',body.model_dump())

@mcp.tool(description=english('voice_upload_tool'),annotations=WRITE)
def prepare_voice_upload(name:str,language:Literal['he','ru','en']='ru',gender:Literal['male','female','unknown']='unknown')->dict:
    if not 1<=len(name.strip())<=100:raise ValueError(t('invalid'))
    token=secrets.token_urlsafe(32);expires=int(time.time())+900
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute("DELETE FROM records WHERE kind='voice_upload' AND expires<?",(time.time(),))
        if c.execute("SELECT count(*) FROM records WHERE kind='voice_upload'").fetchone()[0]>=100:raise ValueError(t('media_busy'))
        auth.put(c,'voice_upload',auth.digest(token),dict(name=name,language=language,gender=gender),expires)
    return dict(upload_url=PUBLIC+'/voice-upload/'+token,method='PUT',expires_at=expires,max_bytes=20*1024*1024,instructions=t('voice_upload_instructions'))

@mcp.tool(description=english('voice_design_status_tool'),annotations=READ)
def get_voice_design(job_id:str)->dict:
    import re
    if not re.fullmatch('[a-f0-9]{24}',job_id):raise ValueError(t('missing'))
    return audio_client.request('/voice-designer/jobs/'+job_id)

@mcp.tool(description=english('voice_download_tool'),annotations=WRITE)
def create_voice_from_download(download_id:str,name:str,language:Literal['he','ru','en']='ru',gender:Literal['male','female','unknown']='unknown')->dict:
    return audio_client.request('/voice-designer/downloads/'+media_id(download_id),dict(name=name,language=language,gender=gender))

@mcp.tool(description=english('variant_create'),annotations=WRITE)
def create_voice_variant(source_voice_id:str,name:str,settings:dict|None=None,project_id:str='')->dict:
    if source_voice_id not in {v['id'] for v in audio_client.request('/voices')}:raise ValueError(t('missing'))
    return audio_client.request('/voices/'+source_voice_id+'/variant',dict(name=name,settings=settings))

@mcp.tool(description=english('media_list'),annotations=READ)
def list_media_workspace(offset:int=0,limit:int=20,query:str='')->dict:
    from ember_video.mcp_workspace import compact_workspace
    if offset<0 or not 1<=limit<=50:raise ValueError(t('invalid'))
    return compact_workspace(dict(workflow=english('project_video_workflow'),projects=audio_client.request('/projects'),images=audio_client.request('/media/assets'),audio=audio_client.request('/jobs'),videos=audio_client.request('/media/renders')),offset,limit,query)

@mcp.tool(description=english('project_workspace_tool'),annotations=READ)
def get_media_project(project_id:str,history_offset:int=0,history_limit:int=20,version_revision:int|None=None)->dict:
    from ember_video.mcp_workspace import compact_project
    if history_offset<0 or not 1<=history_limit<=50:raise ValueError(t('invalid'))
    result=audio_client.request('/projects/'+media_id(project_id)+'/workspace')
    result=compact_project(result,history_offset,history_limit,version_revision)
    return dict(result,tracking=audio_client.request('/projects/'+project_id+'/tracking'),monitor_url=activity_link(project_id))

@mcp.tool(description=english('my_videos_tool'),annotations=READ)
def list_my_videos(state:Literal['','uploaded','not_uploaded','no_video','earlier']='',platform:Literal['','youtube','tiktok','instagram','facebook','brand','other']='',query:str='',offset:int=0,limit:int=20)->dict:
    from urllib.parse import urlencode
    if offset<0 or not 1<=limit<=50 or len(query)>200:raise ValueError(t('invalid'))
    return dict(audio_client.request('/my-videos/data?'+urlencode(dict(state=state,platform=platform,query=query,offset=offset,limit=limit))),guide=english('upload_state_guide'))

@mcp.tool(description=english('destinations_tool'),annotations=WRITE)
def set_project_destinations(project_id:str,destinations:list[dict])->dict:
    from ember_video.video_library import Destinations
    return audio_client.request('/projects/'+media_id(project_id)+'/destinations',Destinations(destinations=destinations).model_dump())

@mcp.tool(description=english('upload_mark_tool'),annotations=WRITE)
def mark_video_uploaded(project_id:str,platform:Literal['youtube','tiktok','instagram','facebook','brand','other'],uploaded:bool=True,url:str='',video_job_id:str='',name:str='',channel_id:str='')->dict:
    from ember_video.video_library import Mark
    body=Mark(platform=platform,uploaded=uploaded,url=url,video_job_id=video_job_id,name=name,channel_id=channel_id)
    return audio_client.request('/projects/'+media_id(project_id)+'/upload-mark',body.model_dump())

@mcp.tool(description=english('video_template_list_tool'),annotations=READ)
def list_video_templates(query:str='',archived:bool=False)->dict:
    from urllib.parse import urlencode
    return dict(audio_client.request('/video-templates/data?'+urlencode(dict(query=query[:500],archived=str(archived).lower()))),guide=english('video_template_guide'))

@mcp.tool(description=english('video_template_save_tool'),annotations=WRITE)
def save_video_template(name:str,project_id:str='',video_job_id:str='',notes:str='')->dict:
    from ember_video.video_templates import Save
    return audio_client.request('/video-templates/save',Save(name=name,project_id=project_id,video_job_id=video_job_id,notes=notes).model_dump(),timeout=180)

@mcp.tool(description=english('video_template_edit_tool'),annotations=WRITE)
def edit_video_template(template_id:str,revision:int,name:str|None=None,notes:str|None=None,ask:dict|None=None,archived:bool|None=None)->dict:
    from ember_video.video_templates import Edit
    return audio_client.request('/video-templates/'+media_id(template_id),Edit(revision=revision,name=name,notes=notes,ask=ask,archived=archived).model_dump())

@mcp.tool(description=english('video_template_preview_tool'),annotations=READ)
def preview_video_template(template_id:str):
    import base64
    from mcp.types import CallToolResult,TextContent,ImageContent
    row=audio_client.request('/video-templates/'+media_id(template_id))
    image=audio_client.request('/video-templates/'+template_id+'/poster',binary=True)
    return CallToolResult(content=[TextContent(type='text',text=json.dumps(row,ensure_ascii=False)),ImageContent(type='image',mimeType='image/jpeg',data=base64.b64encode(image).decode())])

@mcp.tool(description=english('video_template_use_tool'),annotations=WRITE)
def use_video_template(template:str,project_id:str='',revision:int=0,title:str='',language:Literal['he','ru','en']|None=None,scene_count:int|None=None,keep_music:bool|None=None,keep_voice:bool|None=None,keep_overlays:bool|None=None)->dict:
    import re
    from urllib.parse import urlencode
    from ember_video.video_templates import Use
    body=Use(project_id=project_id,revision=revision,title=title,language=language,scene_count=scene_count,keep_music=keep_music,keep_voice=keep_voice,keep_overlays=keep_overlays)
    ident=template.strip()
    if not re.fullmatch('[a-f0-9]{32}',ident):
        found=audio_client.request('/video-templates/find?'+urlencode(dict(query=ident[:500])))
        if not found['template']:return dict(status='choose_template',changed=False,candidates=found['candidates'])
        ident=found['template']['id']
    result=audio_client.request('/video-templates/'+ident+'/use',body.model_dump())
    return dict(result,monitor_url=activity_link(result['project_id'])) if result.get('project_id') else result

@mcp.tool(description=english('editor_templates_tool'),annotations=READ)
def list_video_effect_templates()->list:
    return audio_client.request('/scene-builder/templates')

@mcp.tool(description=english('project_archive_tool'),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=True,openWorldHint=False))
def archive_media_projects(revisions:dict[str,int])->dict:
    if not 1<=len(revisions)<=100 or any(type(v) is not int or v<1 for v in revisions.values()):
        raise ValueError(t('invalid'))
    for pid in revisions:media_id(pid)
    return audio_client.request('/projects/archive/selected',dict(revisions=revisions))

@mcp.tool(description=english('editor_apply_tool'),annotations=WRITE)
def apply_video_effect_template(project_id:str,revision:int,scene_id:str,template_id:str,text:str='',image_id:str='',start:float=0,duration:float=3)->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/apply-template',dict(revision=revision,scene_id=scene_id,template_id=template_id,text=text,image_id=image_id,start=start,duration=duration))

@mcp.tool(description=english('editor_patch_tool'),annotations=WRITE)
def edit_video_scene(project_id:str,revision:int,scene_id:str,changes:dict,layer_index:int|None=None,shot_index:int|None=None)->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/edit-scene',dict(revision=revision,scene_id=scene_id,changes=changes,layer_index=layer_index,shot_index=shot_index))

@mcp.tool(description=english('framing_preview_tool'),annotations=READ)
def preview_video_scene(project_id:str,scene_id:str,seconds:float=0):
    import base64,math
    from mcp.types import CallToolResult,TextContent,ImageContent
    if not math.isfinite(seconds) or not 0<=seconds<=600:raise ValueError(t('invalid'))
    workspace=audio_client.request('/scene-builder/project/'+media_id(project_id))
    project=workspace['project']
    scene=next((dict(s) for s in project['scenes'] if s['id']==media_id(scene_id)),None)
    if scene is None:raise ValueError(t('missing'))
    scene['duration']=workspace.get('durations',{}).get(scene_id,scene['duration'])
    seconds=min(seconds,max(0,scene['duration']-1/240))
    frame=audio_client.request('/scene-builder/frame',dict(scene=scene,seconds=seconds,orientation=project['output']['orientation']),binary=True,timeout=180)
    return CallToolResult(content=[TextContent(type='text',text=json.dumps(dict(project_id=project_id,revision=project['revision'],scene_id=scene_id,seconds=seconds))),ImageContent(type='image',mimeType='image/jpeg',data=base64.b64encode(frame).decode())])

@mcp.tool(description=english('region_split_tool'),annotations=WRITE)
def split_video_edit_region(project_id:str,revision:int,scene_id:str,seconds:float)->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/split-region',dict(revision=revision,scene_id=media_id(scene_id),seconds=seconds))

@mcp.tool(description=english('stock_search_tool'),annotations=READ)
def search_stock_videos(query:str,orientation:Literal['all','portrait','landscape','square']='all',page:int=1)->dict:
    from urllib.parse import urlencode
    return audio_client.request('/stock/search?'+urlencode(dict(query=query,orientation=orientation,page=page)))

@mcp.tool(description=english('stock_import_tool'),annotations=EXTERNAL_WRITE)
def import_stock_video(provider_id:int,project_id:str='')->dict:
    return audio_client.request('/stock/import',dict(provider_id=provider_id,project_id=project_id),timeout=180)

@mcp.tool(description=english('stock_inspect_tool'),annotations=READ)
def inspect_stock_video(clip_id:str,start:float=0,end:float|None=None):
    import base64
    from urllib.parse import urlencode
    from mcp.types import CallToolResult,TextContent,ImageContent
    params={'start':start}
    if end is not None:params['end']=end
    image=audio_client.request('/stock-review/'+media_id(clip_id)+'/sheet?'+urlencode(params),binary=True,timeout=180)
    return CallToolResult(content=[TextContent(type='text',text=t('stock_review_guide')),ImageContent(type='image',mimeType='image/jpeg',data=base64.b64encode(image).decode())])

@mcp.tool(description=english('stock_feedback_tool'),annotations=WRITE)
def record_stock_video_review(clip_id:str,expected:str,observed:str,decision:Literal['accepted','rejected','uncertain'],start:float=0,end:float|None=None,context_status:Literal['unverified','corroborated','illustrative','contradicted']='unverified',context_note:str='',evidence_urls:list[str]|None=None)->dict:
    return audio_client.request('/stock-review/'+media_id(clip_id)+'/feedback',dict(expected=expected,observed=observed,decision=decision,start=start,end=end,context_status=context_status,context_note=context_note,evidence_urls=evidence_urls or []),timeout=180)

@mcp.tool(description=english('footage_place_tool'),annotations=WRITE)
def place_reviewed_video(clip_id:str,project_id:str,revision:int,scene_id:str,start:float,end:float,speed:float=1,volume:float=0,preset:Literal['keep','youtube','youtube_shorts']='keep')->dict:
    return audio_client.request('/stock-review/'+media_id(clip_id)+'/place',dict(project_id=project_id,revision=revision,scene_id=scene_id,start=start,end=end,speed=speed,volume=volume,preset=preset))

@mcp.tool(description=english('project_approve_video_tool'),annotations=WRITE)
def approve_project_video(project_id:str,video_job_id:str)->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/approve-video',dict(video_job_id=media_id(video_job_id)))

@mcp.tool(description=english('project_restore_tool'),annotations=WRITE)
def restore_media_project(project_id:str,version:int,current_revision:int)->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/restore',dict(version=version,revision=current_revision))

@mcp.tool(description=english('project_attach_tool'),annotations=WRITE)
def attach_project_media(project_id:str,kind:Literal['image','audio','clip','download','music'],asset_id:str)->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/assets',dict(kind=kind,asset_id=asset_id))

@mcp.tool(description=english('media_import'),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=True))
def import_storyboard_image(download_url:str,name:str,project_id:str='')->dict:
    if project_id:audio_client.request('/projects/'+media_id(project_id))
    result=audio_client.request('/media/assets/import',dict(url=download_url,name=name))
    if project_id:attach_project_media(project_id,'image',result['id'])
    return result

@mcp.tool(description=english('image_upload_tool'),annotations=WRITE)
def prepare_image_upload(project_id:str,name:str)->dict:
    audio_client.request('/projects/'+media_id(project_id))
    token=secrets.token_urlsafe(32)
    expires=int(time.time())+900
    with auth.db() as connection:
        connection.execute('BEGIN IMMEDIATE')
        connection.execute("DELETE FROM records WHERE kind='image_upload' AND expires<?",(time.time(),))
        if connection.execute("SELECT count(*) FROM records WHERE kind='image_upload'").fetchone()[0]>=100:
            raise ValueError(t('media_busy'))
        auth.put(connection,'image_upload',auth.digest(token),dict(project_id=project_id,name=name[:200]),expires)
    return dict(upload_url=PUBLIC+'/image-upload/'+token,method='PUT',expires_at=expires,max_bytes=20*1024*1024,instructions=t('image_upload_instructions'))

class ChatImageFile(BaseModel):
    model_config = ConfigDict(extra='forbid')
    download_url: str = Field(min_length=1,max_length=8000)
    file_id: str = Field(min_length=1,max_length=500)
    mime_type: str = ''
    file_name: str = ''

def send_chat_audio(file,path,data=None):
    import tempfile,httpx
    from ember_video.config import AUDIO
    from ember_video.media_download import download
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp)/'audio'
        download(file.download_url,destination=source,limit=256*1024*1024)
        with source.open('rb') as stream:
            result=httpx.post(AUDIO+path,data=data,files={'file':(file.file_name or 'audio',stream)},headers={'X-Ember-Request':'1'},timeout=120)
        if result.is_error:raise ValueError(t('request_failed'))
        return result.json()

@mcp.tool(description=english('enhance_chat_recording'),annotations=EXTERNAL_WRITE,meta={'openai/fileParams':['file']})
def enhance_chat_recording(file:ChatImageFile,method:Literal['denoise','enhance']='denoise',strength:float=.65,denoise:float=.5,steps:Literal[32,64,128]=64,gain:float=1)->dict:
    from ember_video.enhance_options import EnhanceOptions
    settings=EnhanceOptions(enhance_method=method,enhance_strength=strength,enhance_denoise=denoise,enhance_steps=steps,enhance_gain=gain).model_dump()
    key=hashlib.sha256(json.dumps([file.file_id,settings],sort_keys=True).encode()).hexdigest()
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=auth.get(c,'recording_enhancement',key)
        if old:return old
        job=send_chat_audio(file,'/jobs',{'spec':json.dumps(dict(mode='enhance',use_saved=False,**settings))})
        jid=job['id']
        folder=HOME/'jobs';folder.mkdir(parents=True,exist_ok=True)
        (folder/f'{jid}.json').write_text(json.dumps(dict(job_id=jid,created_at=time.time())),encoding='utf8')
        result=dict(job_id=jid,monitor_url=activity_link())
        auth.put(c,'recording_enhancement',key,result)
        return result

@mcp.tool(description=english('enhance_cancel'),annotations=WRITE)
def cancel_recording_enhancement(job_id:str)->dict:
    receipt(job_id)
    return audio_client.request('/jobs/'+job_id+'/cancel',{})

@mcp.tool(description=english('enhance_adjust'),annotations=WRITE)
def adjust_recording_enhancement(job_id:str,request_id:str,method:Literal['denoise','enhance']='denoise',strength:float=.65,denoise:float=.5,steps:Literal[32,64,128]=64,gain:float=1)->dict:
    receipt(job_id)
    if not 8<=len(request_id)<=100:raise ValueError(t('invalid'))
    from ember_video.enhance_options import EnhanceOptions
    settings=EnhanceOptions(enhance_method=method,enhance_strength=strength,enhance_denoise=denoise,enhance_steps=steps,enhance_gain=gain).model_dump()
    key=hashlib.sha256(json.dumps([job_id,request_id,settings],sort_keys=True).encode()).hexdigest()
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=auth.get(c,'enhancement_adjust',key)
        if old:return old
        job=audio_client.request('/enhance/reprocess',dict(job_id=job_id,**settings))
        jid=job['id']
        (HOME/'jobs'/f'{jid}.json').write_text(json.dumps(dict(job_id=jid,created_at=time.time())),encoding='utf8')
        result=dict(job_id=jid,monitor_url=activity_link())
        auth.put(c,'enhancement_adjust',key,result)
        return result

@mcp.tool(description=english('convert_chat_performance'),annotations=EXTERNAL_WRITE,meta={'openai/fileParams':['file']})
def convert_chat_performance(file:ChatImageFile,voice_id:str,steps:int=32)->dict:
    if not 1<=steps<=128:raise ValueError(t('invalid'))
    key=hashlib.sha256(json.dumps([file.file_id,voice_id,steps]).encode()).hexdigest()
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=auth.get(c,'performance_conversion',key)
        if old:return old
        spec=dict(mode='convert',voice=voice_id,use_saved=False,conversion_steps=steps)
        job=send_chat_audio(file,'/jobs',{'spec':json.dumps(spec)})
        jid=job['id']
        folder=HOME/'jobs';folder.mkdir(parents=True,exist_ok=True)
        (folder/f'{jid}.json').write_text(json.dumps(dict(job_id=jid,created_at=time.time())),encoding='utf8')
        result=dict(job_id=jid,monitor_url=activity_link())
        auth.put(c,'performance_conversion',key,result)
        return result

@mcp.tool(description=english('training_chat_source'),annotations=EXTERNAL_WRITE,meta={'openai/fileParams':['file']})
def add_chat_training_recording(session_id:str,file:ChatImageFile)->dict:
    validate_training_id(session_id)
    key=hashlib.sha256(json.dumps([session_id,file.file_id]).encode()).hexdigest()
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=auth.get(c,'training_chat_source',key)
        if old:return old
        row=send_chat_audio(file,'/voice-training/sessions/'+session_id+'/sources')
        result=dict(session_id=session_id,revision=row['revision'])
        auth.put(c,'training_chat_source',key,result)
        return result

@mcp.tool(description=english('manage_chat_voice'),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=True,openWorldHint=False))
def manage_chat_voice(action:Literal['rename','archive','restore','list_deleted'],voice_id:str='',name:str='')->dict:
    if action=='list_deleted':return dict(voices=[{k:v.get(k) for k in ('id','name','language','category')} for v in audio_client.request('/deleted-voices')])
    if action=='restore':
        if voice_id not in {v['id'] for v in audio_client.request('/deleted-voices')}:raise ValueError(t('missing'))
        return audio_client.request('/voices/'+voice_id+'/restore',{})
    voice=next((v for v in audio_client.request('/voices') if v['id']==voice_id and voice_id!='general'),None)
    if not voice:raise ValueError(t('missing'))
    path='/voices/'+voice_id
    if action=='archive':return audio_client.request(path+'/archive',{})
    if not name.strip():raise ValueError(t('invalid'))
    fields={k:voice[k] for k in ('category','language','gender') if voice.get(k)}
    audio_client.request(path,dict(fields,name=name.strip()))
    return dict(id=voice_id,name=name.strip())

def dubbing_links(row):
    expires=int(time.time())+3600;ident=media_id(row['id']);token=signature('dubbing:'+ident,expires)
    row['monitor_url']=activity_link()
    row['tracking_url']=row['monitor_url']
    row['editor_url']='http://127.0.0.1:8890/dubbing-studio?id='+ident
    row['source_url']=PUBLIC+f'/dubbing-file/{ident}/source?expires={expires}&signature={token}'
    row['expires_at']=expires
    row['delivery_instruction']=t('dub_deliver')
    row['continuation_instruction']=t('dub_continue_tool')
    row['auto_correct']=row.get('auto_correct',True)
    row['next_action']='deliver' if row.get('status')=='ready' else 'poll' if row.get('status') in ('queued','running') else 'review_correct_render' if row.get('auto_correct') else 'assign_render'
    if row.get('output_run') and row.get('status','ready')=='ready':
        row['video_url']=PUBLIC+f'/dubbing-file/{ident}/output?expires={expires}&signature={token}'
        row['download_url']=row['video_url']
        row['result']=dict(type='video',url=row['video_url'],download_url=row['video_url'])
        row['subtitles_url']=PUBLIC+f'/dubbing-file/{ident}/subtitles?expires={expires}&signature={token}'
    return row

@mcp.tool(description=english('dub_create_tool'),annotations=WRITE)
def create_dubbing_project(request_id:str,name:str,target_language:Literal['he','ru','en'],youtube_url:str='',clip_id:str='',source_language:Literal['auto','he','ru','en','ar']='auto',speaker_count:int=0,min_speed_percent:float=105,auto_correct:bool=True,source_languages:list[Literal['he','ru','en','ar']]|None=None,language_hint:str='')->dict:
    row=audio_client.request('/dubbing',dict(request_id=request_id,name=name,target_language=target_language,youtube_url=youtube_url,clip_id=clip_id,source_language=source_language,speaker_count=speaker_count,min_speed_percent=min_speed_percent,auto_correct=auto_correct,source_languages=source_languages or [],language_hint=language_hint))
    return dubbing_links(row)

@mcp.tool(description=english('dub_upload_tool'),annotations=WRITE,meta={'openai/fileParams':['file']})
def import_chat_dubbing_video(request_id:str,file:ChatImageFile,name:str,target_language:Literal['he','ru','en'],source_language:Literal['auto','he','ru','en','ar']='auto',speaker_count:int=0,min_speed_percent:float=105,auto_correct:bool=True,source_languages:list[Literal['he','ru','en','ar']]|None=None,language_hint:str='')->dict:
    row=audio_client.request('/dubbing',dict(request_id=request_id,name=name,target_language=target_language,download_url=file.download_url,source_language=source_language,speaker_count=speaker_count,min_speed_percent=min_speed_percent,auto_correct=auto_correct,source_languages=source_languages or [],language_hint=language_hint))
    return dubbing_links(row)

@mcp.tool(description=english('dub_read_tool'),annotations=READ)
def get_dubbing_project(project_id:str='',offset:int=0,limit:int=40)->dict:
    if not project_id:return {'projects':[dubbing_links(row) for row in audio_client.request('/dubbing')]}
    if offset<0 or not 1<=limit<=100:raise ValueError(t('invalid'))
    row=audio_client.request('/dubbing/'+media_id(project_id));segments=row.pop('segments');row.update(segments=segments[offset:offset+limit],total_segments=len(segments),next_offset=offset+limit if offset+limit<len(segments) else None)
    row['caption_evidence']={sid:items for sid,items in row.get('caption_evidence',{}).items() if sid in {s['id'] for s in row['segments']}}
    row['caption_evidence_instruction']=t('dub_caption_guide')
    return dubbing_links(row)

@mcp.tool(description=english('dub_edit_tool'),annotations=WRITE)
def edit_dubbing_project(project_id:str,revision:int,segments:list[dict]|None=None,speakers:list[dict]|None=None,settings:dict|None=None)->dict:
    from ember_video.dubbing import Patch
    body=Patch(revision=revision,segments=segments or [],speakers=speakers,settings=settings or {})
    import urllib.request
    from ember_video.config import AUDIO
    req=urllib.request.Request(AUDIO+'/dubbing/'+media_id(project_id),data=body.model_dump_json().encode(),method='PATCH',headers={'Content-Type':'application/json','X-Ember-Request':'1'})
    with urllib.request.urlopen(req,timeout=30) as response:row=json.load(response)
    return dict(id=row['id'],revision=row['revision'],status=row['status'],monitor_url=activity_link())

@mcp.tool(description=english('dub_action_tool'),annotations=WRITE)
def run_dubbing_project(project_id:str,revision:int,action:Literal['analyze','translate','render','subtitles'],segment_ids:list[str]|None=None)->dict:
    row=audio_client.request('/dubbing/'+media_id(project_id)+'/actions',dict(revision=revision,action=action,segment_ids=segment_ids or []))
    row['total_segments']=len(row.pop('segments',[]));return dubbing_links(row)

@mcp.tool(description=english('dub_cancel_tool'),annotations=WRITE)
def cancel_dubbing_project(project_id:str)->dict:
    return audio_client.request('/dubbing/'+media_id(project_id)+'/cancel',{})

@mcp.tool(description=english('voice_chat_tool'),annotations=EXTERNAL_WRITE,meta={'openai/fileParams':['file']})
def import_chat_voice(file:ChatImageFile,name:str,language:Literal['he','ru','en']='ru',gender:Literal['male','female','unknown']='unknown')->dict:
    key=hashlib.sha256(json.dumps([file.file_id,name,language,gender]).encode()).hexdigest()
    with auth.db() as c:
        c.execute('BEGIN IMMEDIATE');old=auth.get(c,'chat_voice_import',key)
        if old:return dict(old,reused=True)
        result=audio_client.request('/voice-designer/chat-file',dict(download_url=file.download_url,name=name,language=language,gender=gender),timeout=120)
        auth.put(c,'chat_voice_import',key,result);return result

@mcp.tool(description=english('chat_image_import_tool'),annotations=EXTERNAL_WRITE,meta={'openai/fileParams':['file']})
def import_chat_image(project_id:str,file:ChatImageFile)->dict:
    project_id=media_id(project_id)
    audio_client.request('/projects/'+project_id)
    key=hashlib.sha256((project_id+'\n'+file.file_id).encode()).hexdigest()
    # File IDs are stable while signed URLs rotate. Keep the URL out of receipts.
    with auth.db() as connection:
        connection.execute('BEGIN IMMEDIATE')
        existing=auth.get(connection,'chat_image_import',key)
        if existing:return dict(existing,reused=True)
        result=import_storyboard_image(file.download_url,file.file_name or file.file_id,project_id)
        result=dict(result,project_id=project_id)
        auth.put(connection,'chat_image_import',key,result)
    return result

@mcp.tool(description=english('media_save'),annotations=WRITE)
def save_storyboard(project:dict,project_id:str|None=None)->dict:
    from ember_video.projects import SavedProject
    import re
    saved=SavedProject(**project)
    if project_id and saved.id and saved.id!=project_id:raise ValueError(english('project_id_mismatch').format(inner=saved.id,outer=project_id))
    project_id=project_id or saved.id
    if project_id and not re.fullmatch('[a-f0-9]{32}',project_id):raise ValueError(t('invalid'))
    result=audio_client.request('/projects'+('/'+project_id if project_id else ''),saved.content().model_dump())
    return dict(result,monitor_url=activity_link(result['id']))

def media_request(request_id,path,body):
    import re
    if not re.fullmatch('[a-zA-Z0-9_-]{8,100}',request_id):raise ValueError(t('invalid'))
    fingerprint=hashlib.sha256(json.dumps([path,body],sort_keys=True).encode()).hexdigest()
    with auth.db() as connection:
        connection.execute('BEGIN IMMEDIATE')
        old=auth.get(connection,'media_request',request_id)
        if old:
            if old['fingerprint']!=fingerprint:raise ValueError(t('conflict'))
            return dict(old.get('receipt',{'id':old['id']}),reused=True,monitor_url=activity_link(body.get('project_id','')))
        result=audio_client.request(path,body)
        auth.put(connection,'media_request',request_id,dict(id=result['id'],fingerprint=fingerprint,receipt=result))
        return dict(result,monitor_url=activity_link(body.get('project_id','')))

@mcp.tool(description=english('visual_list_tool'),annotations=READ)
def list_visual_models()->dict:
    return audio_client.request('/visual-engines/models')

@mcp.tool(description=english('visual_defaults_tool'),annotations=WRITE)
def set_visual_defaults(image_model:str|None=None,video_model:str|None=None,model:str='',card:str|None=None)->dict:
    return audio_client.request('/visual-engines/defaults',dict(image=image_model,video=video_model,model=model,card=card))

@mcp.tool(description=english('visual_profiles_tool'),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=True,openWorldHint=False))
def manage_visual_profiles(action:Literal['list','save','update','rename','copy','default','delete'],model:str,profile:str='',name:str='',settings:dict|None=None,confirm:bool=False)->dict:
    import re
    if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,80}',model):raise ValueError(t('visual_unknown_model'))
    if action=='list':return audio_client.request('/visual-profiles/'+model)
    if action=='save':return audio_client.request('/visual-profiles',dict(model=model,name=name,settings=settings or {},based_on=profile))
    if action=='delete' and not confirm:return dict(deleted=False,question=t('visual_profile_delete_ask').replace('{name}',profile))
    return audio_client.request('/visual-profiles/change',dict(model=model,profile=profile,action=action,name=name,settings=settings or {}))

@mcp.tool(description=english('t2i_guide'),annotations=WRITE)
def create_text_image(request_id:str,name:str,prompt:str,orientation:Literal['','portrait','landscape','square']='',quality:Literal['','fast','quality']='',seed:int|None=None,project_id:str='',model:str='',profile:str='',settings:dict|None=None)->dict:
    from ember_video.text_image import Generate
    body=Generate(request_id=request_id,name=name,prompt=prompt,orientation=orientation,quality=quality,seed=seed,project_id=project_id,model=model,profile=profile,settings=settings or {})
    return media_request(request_id,'/text-image/jobs',body.model_dump())

@mcp.tool(description=english('t2i_status_tool'),annotations=READ)
def get_text_image_job(job_id:str)->dict:
    result=audio_client.request('/text-image/jobs/'+media_id(job_id))
    result['monitor_url']=activity_link(result.get('project_id',''))
    if result.get('status')=='ready':result['image_url']=activity_link().replace('/activity?', '/activity-file/text_image/'+job_id+'?')
    return result

@mcp.tool(description=english('t2i_cancel_tool'),annotations=WRITE)
def cancel_text_image_job(job_id:str)->dict:
    return audio_client.request('/text-image/jobs/'+media_id(job_id)+'/cancel',{})

@mcp.tool(description=english('i2v_guide'),annotations=WRITE)
def create_image_video(request_id:str,image_id:str,name:str,prompt:str,orientation:Literal['','landscape','portrait','square']='',frames:int=0,seed:int|None=None,project_id:str='',quality:Literal['','standard','hd_fast','hd']='',model:str='',profile:str='',settings:dict|None=None)->dict:
    from ember_video.image_video import Generate
    body=Generate(image_id=image_id,name=name,prompt=prompt,orientation=orientation,frames=frames,seed=seed,project_id=project_id,quality=quality,model=model,profile=profile,settings=settings or {})
    return media_request(request_id,'/image-video/jobs',body.model_dump())

@mcp.tool(description=english('i2v_continue_guide'),annotations=WRITE)
def continue_image_video(request_id:str,source_kind:Literal['clip','video'],source_id:str,name:str,prompt:str,orientation:Literal['','landscape','portrait','square']='',frames:int=0,seed:int|None=None,project_id:str='',quality:Literal['','standard','hd_fast','hd']='',model:str='',profile:str='',settings:dict|None=None)->dict:
    from ember_video.image_video import Generate
    body=Generate(source_kind=source_kind,source_id=source_id,name=name,prompt=prompt,orientation=orientation,frames=frames,seed=seed,project_id=project_id,quality=quality,model=model,profile=profile,settings=settings or {})
    return media_request(request_id,'/image-video/jobs',body.model_dump())

@mcp.tool(description=english('i2v_append_guide'),annotations=WRITE)
def append_video_clip(request_id:str,clip_id:str,project_id:str='',revision:int=0)->dict:
    from ember_video.image_video import Append
    body=Append(clip_id=clip_id,project_id=project_id,revision=revision)
    return media_request(request_id,'/image-video/append',body.model_dump())

@mcp.tool(description=english('i2v_status_tool'),annotations=READ)
def get_image_video_job(job_id:str)->dict:
    result=audio_client.request('/image-video/jobs/'+media_id(job_id))
    result['monitor_url']=activity_link()
    if result.get('status')=='ready':
        result['video_url']=result['monitor_url'].replace('/activity?', '/activity-file/image_video/'+job_id+'?')
    return result

@mcp.tool(description=english('i2v_cancel_tool'),annotations=WRITE)
def cancel_image_video_job(job_id:str)->dict:
    return audio_client.request('/image-video/jobs/'+media_id(job_id)+'/cancel',{})

@mcp.tool(description=english('media_align'),annotations=WRITE)
def align_storyboard_audio(request_id:str,project_id:str,revision:int)->dict:
    return media_request(request_id,'/media/align',dict(project_id=project_id,revision=revision))

@mcp.tool(description=english('review_tool'),annotations=READ)
def review_storyboard(project_id:str,revision:int)->dict:
    return audio_client.request('/media/review',dict(project_id=media_id(project_id),revision=revision))

@mcp.tool(description=english('approve_tool'),annotations=WRITE)
def approve_storyboard(project_id:str,revision:int)->dict:
    return audio_client.request('/media/approve',dict(project_id=media_id(project_id),revision=revision))

@mcp.tool(description=english('media_words'),annotations=READ)
def get_subtitle_words(alignment_id:str)->dict:
    return audio_client.request('/media/jobs/'+media_id(alignment_id)+'/words')

@mcp.tool(description=english('transcribe_tool'),annotations=WRITE)
def transcribe_media(request_id:str,asset_id:str,source_kind:Literal['download','audio','music','clip']='download',language:Literal['he','ru','en']='he')->dict:
    return media_request(request_id,'/media/transcribe',dict(asset_id=asset_id,source_kind=source_kind,language=language))

@mcp.tool(description=english('caption_effect_tool'),annotations=WRITE)
def set_subtitle_effect(alignment_id:str,revision:int,scope:Literal['all','caption','word','range'],caption:dict,index:int=0,end_index:int|None=None,mode:Literal['word','phrase']='phrase')->dict:
    return audio_client.request('/media/jobs/'+media_id(alignment_id)+'/caption-effect',dict(revision=revision,scope=scope,caption=caption,index=index,end_index=end_index,mode=mode))

@mcp.tool(description=english('caption_groups_tool'),annotations=READ)
def get_subtitle_groups(alignment_id:str,mode:Literal['word','phrase']='phrase')->dict:
    return audio_client.request('/media/jobs/'+media_id(alignment_id)+'/caption-groups?mode='+mode)

@mcp.tool(description=english('media_edit_words'),annotations=WRITE)
def save_subtitle_words(alignment_id:str,revision:int,words:list[dict])->dict:
    return audio_client.request('/media/jobs/'+media_id(alignment_id)+'/words',dict(revision=revision,words=words))

@mcp.tool(description=english('media_render'),annotations=WRITE)
def render_storyboard(request_id:str,alignment_id:str,words_revision:int,subtitles:Literal['word','phrase','none']|None=None,position:Literal['top','middle','bottom']|None=None,orientation:Literal['landscape','portrait','square']|None=None,font_size:int|None=None,margin:int|None=None,settings:dict|None=None,project_id:str='')->dict:
    from ember_video.media_options import OutputSettings
    extra=OutputSettings(**(settings or {})).model_dump(exclude_unset=True)
    explicit={k:v for k,v in dict(subtitles=subtitles,position=position,orientation=orientation,font_size=font_size,margin=margin).items() if v is not None}
    return media_request(request_id,'/media/render',{**dict(alignment_id=media_id(alignment_id),words_revision=words_revision,project_id=media_id(project_id) if project_id else ''),**explicit,**extra})

@mcp.tool(description=english('sfx_align'),annotations=WRITE)
def align_sound_effects(request_id:str,audio_job_id:str,language:Literal['he','ru','en'])->dict:
    receipt(audio_job_id)
    return media_request(request_id,'/sounds/align',dict(audio_job_id=audio_job_id,language=language))

@mcp.tool(description=english('sfx_mix'),annotations=WRITE)
def mix_sound_effects(request_id:str,alignment_id:str,words_revision:int,sound_effects:list[dict],narration_gain:float=1)->dict:
    return media_request(request_id,'/sounds/mix',dict(alignment_id=media_id(alignment_id),words_revision=words_revision,sound_effects=sound_effects,narration_gain=narration_gain))

@mcp.tool(description=english('sfx_search'),annotations=READ)
def search_sound_effects(query:str='',folder:str='',tags:list[str]|None=None,lang:Literal['he','ru','en']|None=None,favorites:bool=False)->dict:
    from urllib.parse import urlencode
    return dict(sounds=audio_client.request('/sounds?'+urlencode(dict(query=query,folder=folder,tags=','.join(tags or []),favorites=favorites,**({'lang':lang} if lang else {})))),facets=audio_client.request('/sounds/facets'),guide=t('sfx_guide'))

@mcp.tool(description=english('sfx_edit'),annotations=WRITE)
def edit_sound_effect(sound_id:str,metadata:dict)->dict:
    import re
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,180}',sound_id):raise ValueError(t('invalid'))
    return audio_client.request('/sounds/'+sound_id+'/metadata',metadata)

@mcp.tool(description=english('music_search'),annotations=READ)
def search_music(query:str='',genre:str='',culture:str='',mood:str='',occasion:str='',pace:str='',tags:list[str]|None=None,category:str='',favorites_only:bool=False)->dict:
    from urllib.parse import urlencode
    params=dict(query=query,genre=genre,culture=culture,mood=mood,occasion=occasion,pace=pace,tags=','.join(tags or []),category=category,favorites_only=str(favorites_only).lower())
    return dict(tracks=audio_client.request('/music?'+urlencode(params)),facets=audio_client.request('/music/facets'),guide=t('music_guide'))

@mcp.tool(description=english('music_timeline_tool'),annotations=WRITE)
def set_video_music_timeline(project_id:str,revision:int,segments:list[dict])->dict:
    return audio_client.request('/projects/'+media_id(project_id)+'/music-timeline',dict(revision=revision,segments=segments))

@mcp.tool(description=english('music_edit'),annotations=WRITE)
def edit_music_metadata(music_id:str,metadata:dict)->dict:
    return audio_client.request('/music/'+media_id(music_id),metadata)

@mcp.tool(description=english('music_archive'),annotations=WRITE)
def archive_music(music_id:str,revision:int,archived:bool=True)->dict:
    return audio_client.request('/music/'+media_id(music_id)+'/archive',dict(revision=revision,archived=archived))

@mcp.tool(description=english('social_read'),annotations=READ)
def get_social_workspace(project_id:str='')->dict:
    from urllib.parse import urlencode
    return dict(connections=audio_client.request('/social/connections'),publications=audio_client.request('/social/publications?'+urlencode(dict(project_id=project_id))),guide=english('social_guide'))

@mcp.tool(description=english('channel_history_guide'),annotations=READ)
def list_channel_projects(channel_id:str='',platform:str='',query:str='',language:str='',offset:int=0,limit:int=50)->dict:
    from urllib.parse import urlencode
    if offset<0 or not 1<=limit<=100:raise ValueError(t('invalid'))
    return audio_client.request('/channel-history?'+urlencode(dict(channel_id=channel_id,platform=platform,query=query,language=language,offset=offset,limit=limit)))

@mcp.tool(description=english('social_draft'),annotations=WRITE)
def save_social_draft(draft:dict,publication_id:str|None=None)->dict:
    return audio_client.request('/social/publications'+('/'+media_id(publication_id) if publication_id else ''),draft)

@mcp.tool(description=english('social_publish'),annotations=EXTERNAL_WRITE)
async def publish_social_video(publication_id:str)->dict:
    import asyncio
    # Buffer fetches media from this gateway while the publishing service waits.
    # Keep its event loop free to serve that request and preflight callbacks.
    return await asyncio.to_thread(audio_client.request,'/social/publications/'+media_id(publication_id)+'/publish',{},timeout=180)

@mcp.tool(description=english('social_comments'),annotations=READ)
def get_social_comments(publication_id:str)->dict:
    # Compatibility for clients whose discovered tool schema is still cached.
    from urllib.parse import urlencode
    if publication_id.startswith('page:'):
        parts=publication_id.split(':')
        if len(parts)!=3 or not parts[2].isdigit():raise ValueError(t('invalid'))
        return audio_client.request('/social/inbox/threads?'+urlencode(dict(channel_id='' if parts[1]=='all' else parts[1],offset=int(parts[2]),limit=20)))
    if publication_id=='all' or publication_id.startswith('UC'):
        return audio_client.request('/social/inbox/threads?'+urlencode(dict(channel_id='' if publication_id=='all' else publication_id,limit=20)))
    if publication_id.startswith('inbox:'):
        parts=publication_id.split(':')
        if len(parts)!=4:raise ValueError(t('invalid'))
        return audio_client.request('/social/inbox/thread?'+urlencode(dict(channel_id=parts[1],thread_id=parts[2])))
    return audio_client.request('/social/publications/'+media_id(publication_id)+'/comments')

@mcp.tool(description=english('inbox_sync_tool'),annotations=WRITE)
def sync_all_channel_comments()->dict:
    return audio_client.request('/social/inbox/sync',{})

@mcp.tool(description=english('inbox_status_tool'),annotations=READ)
def get_comment_sync_status()->dict:
    return audio_client.request('/social/inbox/status')

@mcp.tool(description=english('inbox_list_tool'),annotations=READ)
def list_cached_comment_threads(channel_id:str='',needs_reply:bool=False,offset:int=0,limit:int=20)->dict:
    from urllib.parse import urlencode
    return audio_client.request('/social/inbox/threads?'+urlencode(dict(channel_id=channel_id,needs_reply=str(needs_reply).lower(),offset=offset,limit=limit)))

@mcp.tool(description=english('inbox_thread_tool'),annotations=READ)
def get_cached_comment_thread(channel_id:str,thread_id:str)->dict:
    from urllib.parse import urlencode
    return audio_client.request('/social/inbox/thread?'+urlencode(dict(channel_id=channel_id,thread_id=thread_id)))

@mcp.tool(description=english('inbox_reply_tool'),annotations=EXTERNAL_WRITE)
def reply_to_cached_comment(channel_id:str,thread_id:str,revision:str,text:str,request_id:str)->dict:
    return audio_client.request('/social/inbox/reply',dict(channel_id=channel_id,thread_id=thread_id,revision=revision,text=text,request_id=request_id),timeout=180)

@mcp.tool(description=english('social_sync'),annotations=WRITE)
def sync_social_comments(publication_id:str)->dict:
    # Sync is explicitly global; keep the legacy argument for old schemas.
    return audio_client.request('/social/inbox/sync',{})

@mcp.tool(description=english('social_reply'),annotations=EXTERNAL_WRITE)
def reply_to_social_comment(publication_id:str,comment_id:str,text:str,request_id:str)->dict:
    if publication_id.startswith('inbox:'):
        parts=publication_id.split(':')
        if len(parts)!=4:raise ValueError(t('invalid'))
        return audio_client.request('/social/inbox/reply',dict(channel_id=parts[1],thread_id=parts[2],revision=parts[3],text=text,request_id=request_id),timeout=180)
    return audio_client.request('/social/publications/'+media_id(publication_id)+'/reply',dict(comment_id=comment_id,text=text,request_id=request_id))

@mcp.tool(description=english('video_import_tool'),annotations=EXTERNAL_WRITE)
def import_ready_video(download_url:str,name:str,project_id:str='',language:Literal['he','ru','en']='ru')->dict:
    result=audio_client.request('/media/videos/import',dict(download_url=download_url,name=name,project_id=project_id,language=language))
    return dict(result,monitor_url=activity_link(result.get('project_id') or project_id))

def media_id(value):
    import re
    if not re.fullmatch('[a-f0-9]{32}',value):raise ValueError(t('missing'))
    return value

def media_signature(ident,kind,expires):
    return hmac.new(signing_key(),f'media:{ident}:{kind}:{expires}'.encode(),hashlib.sha256).hexdigest()

@mcp.tool(description=english('media_job'),annotations=READ)
def get_video_job(job_id:str)->dict:
    ident=media_id(job_id)
    result=audio_client.request('/media/jobs/'+ident)
    if result['status']=='ready':
        expires=int(time.time())+3600
        kinds=('video',) if result.get('kind')=='import_video' else ('video','srt','vtt','audio') if result.get('kind')=='render' else ('srt','vtt','audio') if result.get('kind')=='transcribe' else ('audio',)
        result['files']={kind:PUBLIC+f'/media-file/{ident}/{kind}?expires={expires}&signature={media_signature(ident,kind,expires)}' for kind in kinds}
        if result.get('kind') in ('render','import_video'):
            result.update(storage='ember',video_job_id=ident,workflow=english('project_video_workflow'))
            result.update(download_url=result['files']['video'],preview_url=result['files']['video']+'&download=false',expires_at=expires,delivery_instruction=t('media_deliver'))
    result['monitor_url']=activity_link()
    return result

@mcp.tool(description=english('video_resolve_tool'),annotations=READ)
def find_ready_video(download_url:str='',video_job_id:str='')->dict:
    import re
    videos=audio_client.request('/media/renders')
    if video_job_id:
        ident=media_id(video_job_id)
        row=next((v for v in videos if v['video_job_id']==ident),None)
        if row is None:return dict(found=False,guide=t('missing'))
        return dict(found=True,video_job_id=ident,project_id=row['project_id'],video=get_video_job(ident))
    if not download_url:
        return dict(videos=videos)
    parsed=urlsplit(download_url)
    match=re.fullmatch(r'/media-file/([a-f0-9]{32})/video',parsed.path)
    if parsed.scheme!='https' or parsed.netloc!=urlsplit(PUBLIC).netloc or not match:
        return dict(found=False,guide=t('video_resolve_external'))
    ident=match.group(1)
    row=next((v for v in videos if v['id']==ident),None)
    if row is None:return dict(found=False,guide=t('missing'))
    return dict(found=True,video_job_id=ident,project_id=row['project_id'],video=get_video_job(ident))

@mcp.tool(description=english('media_cancel'),annotations=WRITE)
def cancel_video_job(job_id:str)->dict:
    return audio_client.request('/media/jobs/'+media_id(job_id)+'/cancel',{})

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():yield
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
from ember_video.i18n import locale_boundary
app.middleware('http')(locale_boundary)

# RFC 6750 / RFC 9728 discovery must distinguish an absent credential from a
# rejected one. MCP SDK 1.30 reports invalid_token for both and omits scope.
# Keep its token validation and session handling for every credentialed request.
_MCP_PATHS={'/mcp','/mcp/'}
_RESOURCE_METADATA='/.well-known/oauth-protected-resource'
_OAUTH_PATHS=_MCP_PATHS|{_RESOURCE_METADATA,_RESOURCE_METADATA+'/mcp',
    '/.well-known/oauth-authorization-server','/register','/authorize','/consent','/token','/revoke'}

def oauth_challenge(error=None):
    challenge=f'Bearer resource_metadata="{PUBLIC}{_RESOURCE_METADATA}/mcp", scope="{auth.SCOPE}"'
    if error:challenge+=f', error="{error}"'
    return challenge

@app.middleware('http')
async def oauth_discovery_boundary(request:Request,call_next):
    path=request.url.path
    if STDIO or path not in _OAUTH_PATHS:return await call_next(request)
    credential=bool(request.headers.get('authorization','').strip())
    from ember_video.mcp_diagnostics import record_connection
    try:
        if path in _MCP_PATHS and not credential:
            # First contact: no tool execution, no token and no approval bypass.
            # Metadata uses the configured origin, never an untrusted Host header.
            response=JSONResponse({'error':'authorization_required'},status_code=401,
                headers={'WWW-Authenticate':oauth_challenge(),'Cache-Control':'no-store'})
        else:
            response=await call_next(request)
            if path in _MCP_PATHS:
                if response.status_code==401:
                    response.headers['WWW-Authenticate']=oauth_challenge('invalid_token')
                    response.headers['Cache-Control']='no-store'
                elif response.status_code==403 and 'insufficient_scope' in response.headers.get('www-authenticate',''):
                    response.headers['WWW-Authenticate']=oauth_challenge('insufficient_scope')
                    response.headers['Cache-Control']='no-store'
        record_connection(path,request.method,response.status_code,credential)
        return response
    except Exception:
        record_connection(path,request.method,500,credential)
        raise

@app.get(_RESOURCE_METADATA)
@app.get(_RESOURCE_METADATA+'/mcp')
def protected_resource_metadata():
    if STDIO:raise HTTPException(404)
    return JSONResponse(dict(resource=PUBLIC+'/mcp',authorization_servers=[PUBLIC],
        bearer_methods_supported=['header'],scopes_supported=[auth.SCOPE]),
        headers={'Cache-Control':'no-store'})

_health_instance=secrets.token_hex(16)
@app.get('/health')
def health():return {'status':'ok','product':'ember_video','instance':_health_instance}

@app.get('/dubbing-file/{ident}/{kind}')
def dubbing_file(ident:str,kind:Literal['source','output','audio','subtitles'],expires:int,signature:str):
    ident=media_id(ident)
    if expires<time.time() or expires>time.time()+3601 or not hmac.compare_digest(signature,globals()['signature']('dubbing:'+ident,expires)):raise HTTPException(403)
    import urllib.request
    from ember_video.config import AUDIO
    from fastapi.responses import StreamingResponse
    response=urllib.request.urlopen(AUDIO+f'/dubbing/{ident}/files/{kind}',timeout=30)
    def chunks():
        try:
            while block:=response.read(1024*256):yield block
        finally:response.close()
    return StreamingResponse(chunks(),media_type='application/x-subrip' if kind=='subtitles' else 'audio/wav' if kind=='audio' else 'video/mp4',headers={'Cache-Control':'private, no-store'})

def check_activity(expires,sig):
    if expires<time.time() or expires>time.time()+3601 or not hmac.compare_digest(sig,signature('activity',expires)):raise HTTPException(403)

@app.get('/activity')
def activity_page(expires:int,signature:str):
    check_activity(expires,signature)
    from fastapi.responses import FileResponse
    from ember_video.config import ROOT
    return FileResponse(ROOT/'ember_video/activity.html',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'"})

@app.get('/activity.js')
@app.get('/activity.css')
def activity_static(request:Request):
    from fastapi.responses import FileResponse
    from ember_video.config import ROOT
    return FileResponse(ROOT/'ember_video'/request.url.path.removeprefix('/'))

@app.get('/activity/catalog')
def activity_catalog(language:str='en'):
    from ember_video.activity import labels
    return labels(language)

@app.get('/activity/data')
def activity_data(expires:int,signature:str,offset:int=0,limit:int=50,project_id:str=''):
    check_activity(expires,signature)
    if offset<0 or not 1<=limit<=100:raise HTTPException(400)
    result=audio_client.request(f'/activity/data?offset={offset}&limit={limit}'+('&project_id='+media_id(project_id) if project_id else ''))
    for row in result['jobs']:
        if row.get('result'):
            if row['source']=='dubbing':row['result']['url']=dubbing_links({'id':row['id'],'output_run':True})['video_url']
            else:row['result']['url']=f'/activity-file/{row["source"]}/{row["id"]}?expires={expires}&signature={signature}'
    sign_project_results(result,expires,signature)
    return JSONResponse(result,headers={'Cache-Control':'private, no-store'})

@app.get('/activity-file/{source}/{ident}')
def activity_file(source:Literal['video','audio','download','image_video','text_image'],ident:str,expires:int,signature:str):
    import re
    check_activity(expires,signature)
    if not re.fullmatch('[a-f0-9]{24}' if source=='audio' else '[a-f0-9]{32}',ident):raise HTTPException(404)
    path={'text_image':f'/text-image/jobs/{ident}/image','image_video':f'/image-video/jobs/{ident}/video','video':f'/media/jobs/{ident}/file/video','audio':f'/jobs/{ident}/audio','download':f'/tools/youtube/assets/{ident}/file'}[source]
    return Response(audio_client.request(path,binary=True),media_type={'text_image':'image/png','image_video':'video/mp4','video':'video/mp4','audio':'audio/wav','download':'application/octet-stream'}[source],headers={'Cache-Control':'private, no-store'})

@app.get('/consent')
def consent(ticket:str):
    with auth.db() as c:
        approved=auth.get(c,'approved',auth.digest(ticket));pending=auth.get(c,'request',auth.digest(ticket))
    if approved:return RedirectResponse(approved['url'],303)
    if not pending:raise HTTPException(400,t('expired'))
    return HTMLResponse('<!doctype html><html lang="ru"><meta charset="utf-8"><meta http-equiv="refresh" content="3"><title>Ember Video</title><h1>'+html.escape(t('consent_title'))+'</h1><p>'+html.escape(t('consent_note'))+'</p><p>'+html.escape(str(pending.get('client_name') or pending['client_id']))+'</p><p>'+html.escape(pending['params']['redirect_uri'])+'</p><code>'+html.escape(pending.get('pairing',''))+'</code></html>',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'"})

@app.get('/training-clip/{ident}/{clip_id}')
def training_clip(ident:str,clip_id:str,expires:int,signature:str):
    import re
    if not re.fullmatch('[a-f0-9]{24}',ident) or not re.fullmatch('[a-f0-9]{16}',clip_id):raise HTTPException(404)
    if expires<time.time() or expires>time.time()+3601 or not hmac.compare_digest(signature,media_signature(ident,'training-'+clip_id,expires)):raise HTTPException(403)
    return Response(audio_client.request('/voice-training/sessions/'+ident+'/clips/'+clip_id,binary=True),media_type='audio/wav',headers={'Cache-Control':'private, no-store'})

@app.get('/audio/{jid}')
def audio(jid:str,expires:int,signature:str,original:bool=False):
    if expires<time.time() or expires>time.time()+3601 or not hmac.compare_digest(signature,globals()['signature'](jid+('-original' if original else ''),expires)):raise HTTPException(403)
    try:receipt(jid)
    except ValueError:raise HTTPException(404)
    return Response(audio_client.request('/jobs/'+jid+('/original' if original else '/audio'),binary=True),media_type='audio/wav',headers={'Cache-Control':'private, no-store','Content-Disposition':f'attachment; filename="{jid}.wav"'})

@app.api_route('/buffer-media/{ident}/video.mp4', methods=['GET','HEAD'])
def buffer_media(ident:str, signature:str):
    from fastapi.responses import FileResponse
    from ember_video import social,media
    media_id(ident)
    if not hmac.compare_digest(signature,media_signature(ident,'buffer',0)):raise HTTPException(403)
    with social.database() as db:row=social.load(db,ident)
    if row.get('provider')!='buffer' or row.get('status') not in ('publishing','unknown','uploaded','published','scheduled','awaiting_creator'):raise HTTPException(404)
    path=media.item('jobs',row['video_job_id'])/'output.mp4'
    if not path.is_file():raise HTTPException(404)
    return FileResponse(path,media_type='video/mp4',headers={'Cache-Control':'private, no-store'})


@app.get('/media-file/{ident}/{kind}')
def media_file(ident:str,kind:Literal['video','srt','vtt','audio'],expires:int,signature:str,download:bool=True):
    from fastapi.responses import StreamingResponse
    import urllib.request
    from ember_video.config import AUDIO
    media_id(ident)
    if expires<time.time() or expires>time.time()+3601 or not hmac.compare_digest(signature,media_signature(ident,kind,expires)):raise HTTPException(403)
    response=urllib.request.urlopen(AUDIO+'/media/jobs/'+ident+'/file/'+kind,timeout=30)
    def chunks():
        try:
            while data:=response.read(1024*1024):yield data
        finally:response.close()
    extension,mime={'video':('mp4','video/mp4'),'srt':('srt','application/x-subrip'),'vtt':('vtt','text/vtt'),'audio':('wav','audio/wav')}[kind]
    disposition='attachment' if download else 'inline'
    return StreamingResponse(chunks(),media_type=mime,headers={'Cache-Control':'private, no-store','Content-Disposition':f'{disposition}; filename="{ident}.{extension}"'})

@mcp.tool(description=english('download_search_tool'),annotations=READ)
def search_youtube_sources(query:str,count:int=5)->dict:
    from urllib.parse import urlencode
    return audio_client.request('/tools/youtube/search?'+urlencode(dict(query=query,count=count)),timeout=90)

@mcp.tool(description=english('download_import_tool'),annotations=EXTERNAL_WRITE)
def import_youtube_sources(urls:list[str],mode:Literal['video','audio']='video',project_id:str='',combine:bool=False)->dict:
    result=audio_client.request('/tools/youtube/import',dict(urls=urls,mode=mode,project_id=project_id,combine=combine))
    return dict(result,monitor_url=activity_link(project_id))

@mcp.tool(description=english('download_status_tool'),annotations=READ)
def get_youtube_source(asset_id:str)->dict:
    row=audio_client.request('/tools/youtube/assets/'+media_id(asset_id))
    if row['status']=='ready':
        expires=int(time.time())+3600
        row['download_url']=PUBLIC+f'/source-file/{asset_id}?expires={expires}&signature={media_signature(asset_id,"source",expires)}'
    return row

@mcp.tool(description=english('download_music_tool'),annotations=WRITE)
def save_youtube_audio_to_library(asset_id:str,name:str,kind:Literal['music','sound']='music',tags:list[str]|None=None,folder:str='imports',description:str='')->dict:
    return audio_client.request('/tools/youtube/assets/'+media_id(asset_id)+'/library',dict(kind=kind,name=name,tags=tags or [],folder=folder,description=description),timeout=180)

@mcp.tool(description=english('download_list_tool'),annotations=READ)
def list_youtube_sources()->list:
    return audio_client.request('/tools/youtube/assets')

@mcp.tool(description=english('download_cancel_tool'),annotations=WRITE)
def cancel_youtube_source(asset_id:str)->dict:
    return audio_client.request('/tools/youtube/assets/'+media_id(asset_id)+'/cancel',{})

@app.get('/source-file/{ident}')
def source_file(ident:str,expires:int,signature:str):
    import urllib.request
    from fastapi.responses import StreamingResponse
    from ember_video.config import AUDIO
    media_id(ident)
    if expires<time.time() or expires>time.time()+3601 or not hmac.compare_digest(signature,media_signature(ident,'source',expires)):raise HTTPException(403)
    row=audio_client.request('/tools/youtube/assets/'+ident)
    if row['status']!='ready':raise HTTPException(404)
    response=urllib.request.urlopen(AUDIO+'/tools/youtube/assets/'+ident+'/file',timeout=30)
    def chunks():
        try:
            while data:=response.read(1024*1024):yield data
        finally:response.close()
    ext,mime=('mp4','video/mp4') if row['mode']=='video' else ('mp3','audio/mpeg')
    return StreamingResponse(chunks(),media_type=mime,headers={'Cache-Control':'private, no-store','Content-Disposition':f'attachment; filename="{ident}.{ext}"'})

@app.put('/image-upload/{token}')
async def image_upload(token:str,request:Request):
    import base64
    from starlette.concurrency import run_in_threadpool
    key=auth.digest(token)
    with auth.db() as connection:
        if not auth.get(connection,'image_upload',key):raise HTTPException(403,t('invalid'))
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>20*1024*1024:raise HTTPException(413,t('invalid'))
    digest=hashlib.sha256(data).hexdigest()
    def store_image():
        with auth.db() as connection:
            connection.execute('BEGIN IMMEDIATE')
            ticket=auth.get(connection,'image_upload',key)
            if not ticket:raise HTTPException(403,t('invalid'))
            if ticket.get('result'):
                if ticket['sha256']!=digest:raise HTTPException(409,t('conflict'))
                return ticket['result']
            result=audio_client.request('/media/assets/bytes',dict(project_id=ticket['project_id'],name=ticket['name'],data_base64=base64.b64encode(data).decode('ascii')))
            expiry=connection.execute("SELECT expires FROM records WHERE kind='image_upload' AND id=?",(key,)).fetchone()[0]
            auth.put(connection,'image_upload',key,dict(ticket,result=result,sha256=digest),expiry)
            return result
    return await run_in_threadpool(store_image)

@app.put('/voice-upload/{token}')
async def voice_upload(token:str,request:Request):
    from starlette.concurrency import run_in_threadpool
    key=auth.digest(token)
    with auth.db() as c:
        if not auth.get(c,'voice_upload',key):raise HTTPException(403,t('invalid'))
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>20*1024*1024:raise HTTPException(413,t('invalid'))
    digest=hashlib.sha256(data).hexdigest()
    def store_voice():
        import httpx
        from ember_video.config import AUDIO
        with auth.db() as c:
            c.execute('BEGIN IMMEDIATE');ticket=auth.get(c,'voice_upload',key)
            if not ticket:raise HTTPException(403,t('invalid'))
            if ticket.get('result'):
                if ticket['sha256']!=digest:raise HTTPException(409,t('conflict'))
                return ticket['result']
            r=httpx.post(AUDIO+'/voices',headers={'x-ember-request':'1'},data={k:ticket[k] for k in ('name','language','gender')},files={'file':('sample.wav',bytes(data),'application/octet-stream')},timeout=120)
            if not r.is_success:raise HTTPException(400,t('invalid'))
            result=r.json();expiry=c.execute("SELECT expires FROM records WHERE kind='voice_upload' AND id=?",(key,)).fetchone()[0]
            auth.put(c,'voice_upload',key,dict(ticket,result=result,sha256=digest),expiry);return result
    return await run_in_threadpool(store_voice)

@app.get('/.well-known/oauth-authorization-server')
def oauth_metadata():
    return JSONResponse(dict(issuer=PUBLIC,authorization_endpoint=PUBLIC+'/authorize',
        token_endpoint=PUBLIC+'/token',registration_endpoint=PUBLIC+'/register',
        revocation_endpoint=PUBLIC+'/revoke',response_types_supported=['code'],
        grant_types_supported=['authorization_code','refresh_token'],
        token_endpoint_auth_methods_supported=['none','client_secret_basic','client_secret_post'],
        code_challenge_methods_supported=['S256'],scopes_supported=['audio'],
        client_id_metadata_document_supported=True,
        authorization_response_iss_parameter_supported=True),
        headers={'Cache-Control':'no-store'})

app.mount('/',mcp.streamable_http_app())


@mcp.tool(description=english('youtube_manage_read'),annotations=READ)
def list_youtube_videos(cursor:str='',channel_id:str='')->dict:
    from urllib.parse import urlencode
    return audio_client.request('/social/youtube/videos?'+urlencode(dict(cursor=cursor,channel_id=channel_id)))

@mcp.tool(description=english('tiktok_status_tool'),annotations=READ)
def get_tiktok_upload_status(publication_id:str)->dict:
    return audio_client.request('/social/tiktok/publications/'+media_id(publication_id)+'/status',{})

@mcp.tool(description=english('youtube_manage_read'),annotations=READ)
def get_youtube_video(video_id:str,channel_id:str='')->dict:
    return audio_client.request('/social/youtube/videos/'+youtube_id(video_id)+channel_query(channel_id))

def channel_query(channel_id):
    from urllib.parse import urlencode
    return '?' + urlencode(dict(channel_id=channel_id))


def youtube_id(value):
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',value):raise ValueError(t('invalid'))
    return value

@mcp.tool(description=english('youtube_manage_edit'),annotations=EXTERNAL_WRITE)
def edit_youtube_video(video_id:str,changes:dict,channel_id:str='')->dict:
    return audio_client.request('/social/youtube/videos/'+youtube_id(video_id)+'/edit'+channel_query(channel_id),changes)

@mcp.tool(description=english('youtube_manage_delete'),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=True,openWorldHint=True))
def delete_youtube_video(video_id:str,confirm_video_id:str,channel_id:str='')->dict:
    return audio_client.request('/social/youtube/videos/'+youtube_id(video_id)+'/delete'+channel_query(channel_id),dict(confirm_video_id=confirm_video_id))

@mcp.tool(description=english('youtube_manage_download'),annotations=READ)
def download_youtube_video(video_id:str,channel_id:str='')->dict:
    source=audio_client.request('/social/youtube/videos/'+youtube_id(video_id)+'/source'+channel_query(channel_id))
    return get_video_job(source['video_job_id'])


@mcp.tool(description=english('animation_cutout_tool'),annotations=WRITE)
def create_image_cutout(image_id:str,name:str,project_id:str='',remove_background:bool=True,left:float=0,top:float=0,right:float=1,bottom:float=1)->dict:
    return audio_client.request('/animation/cutout',dict(image_id=media_id(image_id),name=name,project_id=project_id,remove_background=remove_background,left=left,top=top,right=right,bottom=bottom),timeout=200)

@mcp.tool(description=english('animation_review_tool'),annotations=READ)
def inspect_scene_animation(project_id:str,scene_id:str,alignment_id:str=''):
    import base64
    from mcp.types import CallToolResult,TextContent,ImageContent
    raw=audio_client.request('/animation/'+media_id(project_id)+'/'+media_id(scene_id)+'/review'+('?alignment_id='+media_id(alignment_id) if alignment_id else ''),binary=True,timeout=180)
    return CallToolResult(content=[TextContent(type='text',text=t('animation_guide')),ImageContent(type='image',mimeType='image/jpeg',data=base64.b64encode(raw).decode())])

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8893,access_log=False)
