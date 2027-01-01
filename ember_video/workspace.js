let projects=[],project=null,sceneIndex=0,projectDirty=false;
function dirty(){projectDirty=true;$('#project-status').textContent=t('media_unsaved');}
function currentScene(){return project?.scenes[sceneIndex];}
function syncProject(){if(!project)return;project.title=$('#project-title').value;const s=currentScene();if(s){s.title=$('#scene-title').value;s.script=$('#scene-script').value;s.duration=Number($('#scene-duration').value);s.image_prompt=$('#scene-image').value;s.video_prompt=$('#scene-video').value;s.image_id=$('#scene-asset').value;s.clip_id=$('#scene-clip').value;s.clip_start=Number($('#scene-clip-start').value);s.clip_loop=$('#scene-clip-loop').checked;s.clip_end=$('#scene-clip-end').value?Number($('#scene-clip-end').value):null;s.clip_speed=Number($('#scene-clip-speed').value)/100;s.clip_volume=Number($('#scene-clip-volume').value)/100;s.audio_job_id=$('#scene-audio-job').value;s.duration_mode=$('#scene-duration-mode').value;s.effect=$('#scene-effect').value;s.caption=captionValues('scene-caption');}project.audio_job_id=$('#project-audio-job').value;project.language=$('#project-language').value||'he';project.output=mediaOptions();}
function safeSwitch(){return !projectDirty||confirm(t('media_discard'));}
function newProject(){if(!safeSwitch())return;project={title:t('media_default_project'),revision:0,scenes:[]};sceneIndex=0;dirty();resetProjectMedia();renderProject();refreshProjectOutputs().catch(e=>notice(e.message));}
async function openProject(id){if(!safeSwitch())return;try{project=await api('/projects/'+id);sceneIndex=0;projectDirty=false;resetProjectMedia();const url=new URL(location.href);url.searchParams.set('project',id);history.replaceState(null,'',url);renderProject();await refreshMedia();await refreshProjectOutputs();}catch(e){notice(e.message);}}
function renderProject(){$('#project-save').disabled=!project;
 $('#project-identity').value=project?.id||t('media_unsaved');
 $('#project-select').replaceChildren(option('',t('media_new')),...projects.map(p=>option(p.id,p.title)));$('#project-select').value=project?.id||'';
 $('#project-title').value=project?.title||'';$('#project-status').textContent=t(projectDirty?'media_unsaved':project?.id?'media_saved':'media_new');
 const list=$('#scene-list');list.replaceChildren();(project?.scenes||[]).forEach((s,i)=>{const b=document.createElement('button');const pic=document.createElement(s.clip_id?'video':s.image_id?'img':'i'),text=document.createElement('span'),name=document.createElement('strong'),info=document.createElement('small');
  if(s.clip_id){pic.preload='metadata';pic.muted=true;pic.src='/stock/clips/'+s.clip_id+'/video';}else if(s.image_id){pic.src='/media/assets/'+s.image_id+'/image';pic.alt='';pic.loading='lazy';}
  name.textContent=(i+1)+'. '+s.title;info.textContent=(s.duration_mode==='audio'?t('mv_auto'):s.duration+' '+t('media_seconds'))+' · '+t(s.audio_job_id?'shell_has_voice':'shell_no_voice');text.append(name,info);b.append(pic,text);b.className=i===sceneIndex?'selected':'';b.onclick=()=>{syncProject();sceneIndex=i;renderProject();};list.append(b);});
 const s=currentScene();$('#scene-fields').hidden=!s;$('#scene-empty').hidden=!!s;
 if(s){$('#scene-title').value=s.title;$('#scene-script').value=s.script;$('#scene-duration').value=s.duration;$('#scene-image').value=s.image_prompt;$('#scene-video').value=s.video_prompt;}
 $('#scene-up').disabled=sceneIndex===0;$('#scene-down').disabled=!project||sceneIndex>=project.scenes.length-1;
 const recent=$('#recent-projects');recent.replaceChildren();if(!projects.length){const p=document.createElement('p');p.textContent=t('media_no_projects');recent.append(p);}
 projects.slice(0,6).forEach(p=>{const b=document.createElement('button'),h=document.createElement('h3'),sub=document.createElement('p');h.textContent=p.title;sub.textContent=t('scene_count').replace('{count}',p.scenes.length);b.append(h,sub);b.onclick=()=>{openProject(p.id);showView('scenes');};recent.append(b);});
 renderTimeline();
 if(typeof renderMediaFields==='function')renderMediaFields();
}
function renderTimeline(){const el=$('#video-timeline');el.replaceChildren();for(const [i,s] of (project?.scenes||[]).entries()){const b=document.createElement('button');const name=document.createElement('bdi'),time=document.createElement('small');name.textContent=(i+1)+'. '+s.title;time.textContent=s.duration_mode==='audio'?t('mv_auto'):s.duration+' '+t('media_seconds');b.append(name,time);b.onclick=()=>{sceneIndex=i;renderProject();showView('scenes');};el.append(b);}}
async function initWorkspace(){projects=await api('/projects');const wanted=new URL(location.href).searchParams.get('project');project=structuredClone(projects.find(p=>p.id===wanted)||projects[0]||{title:t('media_default_project'),revision:0,scenes:[]});projectDirty=false;renderProject();await initMedia();await refreshProjectOutputs();}
$('#project-new').onclick=newProject;
$('#project-select').onchange=e=>{if(e.target.value)openProject(e.target.value);else newProject();e.target.value=project?.id||'';};
$('#project-title').oninput=()=>{syncProject();dirty();};
for(const id of ['scene-title','scene-script','scene-duration','scene-image','scene-video'])$('#'+id).oninput=()=>{syncProject();dirty();renderTimeline();};
$('#scene-add').onclick=()=>{syncProject();if(project.scenes.length>=100)return;project.scenes.push({id:crypto.randomUUID().replaceAll('-',''),title:t('media_default_scene')+' '+(project.scenes.length+1),script:'',image_prompt:'',video_prompt:'',duration:5});sceneIndex=project.scenes.length-1;dirty();renderProject();};
$('#scene-remove').onclick=()=>{if(!currentScene()||!confirm(t('media_remove_confirm')))return;project.scenes.splice(sceneIndex,1);sceneIndex=Math.max(0,sceneIndex-1);dirty();renderProject();};
function moveScene(delta){syncProject();const next=sceneIndex+delta;if(next<0||next>=project.scenes.length)return;[project.scenes[next],project.scenes[sceneIndex]]=[project.scenes[sceneIndex],project.scenes[next]];sceneIndex=next;dirty();renderProject();}
$('#scene-up').onclick=()=>moveScene(-1);$('#scene-down').onclick=()=>moveScene(1);
$('#project-save').onclick=async()=>{syncProject();if(!project.title.trim()){notice(t('media_need_title'));return;}const button=$('#project-save');button.disabled=true;try{const {id,...body}=project;project=await api('/projects'+(id?'/'+id:''),body);projectDirty=false;projects=await api('/projects');renderProject();await refreshProjectOutputs();notice(t('media_saved'));}catch(e){notice(e.message);}finally{button.disabled=false;}};
// A video made from a template keeps the template's voice when that was chosen.
async function templateVoice(){const pid=project?.id;if(!pid)return;try{const kept=(await api('/projects/'+pid+'/video-template')).voice,list=$('#create').elements.voice;if(!kept||project?.id!==pid)return;const language=$('#create').elements.language;if(language&&kept.language&&language.value!==kept.language&&[...language.options].some(o=>o.value===kept.language)){language.value=kept.language;language.dispatchEvent(new Event('change',{bubbles:true}));}if([...list.options].some(o=>o.value===kept.voice_id)){list.value=kept.voice_id;list.dispatchEvent(new Event('change',{bubbles:true}));}}catch{}}
$('#scene-audio').onclick=()=>{syncProject();const s=currentScene();if(!s)return;const f=$('#create');f.elements.mode.value='tts';f.elements.text.value=s.script;localStorage.setItem('ember-voice-draft',s.script);updateMode();updateCharCount();showView('studio');templateVoice();notice(t('media_audio_transfer'));};
window.addEventListener('beforeunload',e=>{if(projectDirty){e.preventDefault();e.returnValue='';}});

$('#project-refresh').onclick=async()=>{if(!safeSwitch())return;try{const id=project?.id;projects=await api('/projects');if(id&&projects.some(p=>p.id===id)){projectDirty=false;await openProject(id);}else{project=projects[0]||{title:t('media_default_project'),revision:0,scenes:[]};projectDirty=false;renderProject();await refreshProjectOutputs();}}catch(e){notice(e.message);}};
let outputProject=null;
function resetProjectMedia(){clearTimeout(mediaTimer);mediaJob=null;mediaAlignment=null;mediaWords=null;$('#media-words-panel').hidden=true;$('#media-result').hidden=true;$('#media-cancel').hidden=true;$('#media-align').disabled=false;$('#media-render').disabled=false;outputProject=null;}
async function refreshProjectOutputs(){
 const pid=project?.id,box=$('#project-outputs');box.replaceChildren();$('#project-version').replaceChildren();$('#project-restore').disabled=true;$('#project-approved-status').textContent='';$('#project-materials').replaceChildren();if(!pid)return;
 if(outputProject!==pid){clearTimeout(mediaTimer);mediaJob=null;mediaAlignment=null;mediaWords=null;$('#media-words-panel').hidden=true;$('#media-result').hidden=true;outputProject=pid;}
 const data=await api('/projects/'+pid+'/workspace');if(project?.id!==pid)return;
 for(const asset of data.assets){const row=document.createElement('div'),label=document.createElement('p');label.textContent=t('project_asset_'+asset.kind)+' · '+asset.asset_id;row.append(label);if(asset.kind==='image'){const img=document.createElement('img');img.src='/media/assets/'+asset.asset_id+'/image';img.alt=asset.asset_id;img.loading='lazy';img.style.cssText='max-width:180px;max-height:120px;object-fit:contain';row.append(img);}else if(asset.kind==='clip'){const video=document.createElement('video');video.controls=true;video.muted=true;video.preload='metadata';video.src='/stock/clips/'+asset.asset_id+'/video';video.style.cssText='max-width:180px;max-height:120px';row.append(video);}else{const audio=document.createElement('audio');audio.controls=true;audio.preload='none';audio.src=({'audio':'/jobs/','music':'/music/','sound':'/sounds/','download':'/tools/youtube/assets/'})[asset.kind]+asset.asset_id+(asset.kind==='download'?'/file':'/audio');row.append(audio);}$('#project-materials').append(row);}
 $('#project-version').replaceChildren(...data.versions.map(v=>option(String(v.revision),t('project_revision')+' '+v.revision+' · '+v.title)));$('#project-restore').disabled=!data.versions.length;
 $('#project-approved-status').textContent=data.approved_video?t('project_approved_video')+' · '+data.approved_video.video_job_id:t('project_no_approved_video');
 const places=document.createElement('a');places.href='/my-videos?project='+pid;places.textContent=t('vl_places_button')+': '+(data.uploads.destinations.map(d=>d.name+' — '+t('vl_place_'+d.state)).join(', ')||t('vl_no_place'));$('#project-approved-status').append(document.createElement('br'),places);
 if(!data.jobs.length){box.textContent=t('project_no_outputs');return;}
 for(const job of data.jobs){const row=document.createElement('div'),label=document.createElement('span');label.textContent=t('project_job_'+job.kind)+' · '+t('mv_status_'+job.status)+' · '+t('project_revision')+' '+job.project_revision+' · '+new Date(job.created_at*1000).toLocaleString();row.append(label);
 if(job.video_job_id){const ident=document.createElement('p');ident.textContent=t('project_video_id')+' '+job.video_job_id;ident.style.overflowWrap='anywhere';row.append(ident);const copy=document.createElement('button');copy.textContent=t('project_copy_video_id');copy.onclick=()=>navigator.clipboard.writeText(job.video_job_id).then(()=>notice(t('project_video_id_copied'))).catch(e=>notice(e.message));row.append(copy);}
 if(['ready','running','queued'].includes(job.status)){const button=document.createElement('button');button.textContent=t('project_open_output');button.onclick=()=>{mediaJob=job.id;showView('video');pollMedia();};row.append(button);}
 if(job.status==='ready'&&['render','import_video'].includes(job.kind)){const approve=document.createElement('button');approve.textContent=t(data.approved_video?.video_job_id===job.id?'project_approved_video':'project_approve_video');approve.disabled=data.approved_video?.video_job_id===job.id;approve.onclick=async()=>{try{await api('/projects/'+pid+'/approve-video',{video_job_id:job.id});await refreshProjectOutputs();notice(t('project_approved_video'));}catch(e){notice(e.message);}};row.append(approve);if(job.kind==='render'){const keep=document.createElement('a');keep.className='button';keep.href='/my-videos?project='+pid+'&save='+job.id;keep.textContent=t('vt_save');row.append(keep);}}
 box.append(row);}
}

$('#project-restore').onclick=async()=>{if(!project?.id||!safeSwitch()||!confirm(t('project_restore_confirm')))return;try{project=await api('/projects/'+project.id+'/restore',{version:Number($('#project-version').value),revision:project.revision});projects=await api('/projects');projectDirty=false;resetProjectMedia();renderProject();await refreshProjectOutputs();}catch(e){notice(e.message);}};

document.querySelectorAll('[data-manage-projects]').forEach(button => {
 button.onclick = async () => {
  const dialog = $('#manage-projects'), list = $('#archive-project-list');
  const submit = $('#archive-submit'), status = $('#archive-status');
  try {
   const rows = await api('/projects');
   const selected = new Map();
   function update() {
    submit.disabled = selected.size === 0;
    status.textContent = t('project_selected_count').replace('{count}', selected.size);
   }
   list.replaceChildren();
   for (const row of rows) {
    const label = document.createElement('label'), check = document.createElement('input');
    check.type = 'checkbox';
    check.onchange = () => {
     if (check.checked) selected.set(row.id, row);
     else selected.delete(row.id);
     update();
    };
    label.append(check, document.createTextNode(row.title));
    list.append(label);
   }
   update();
   $('#archive-close').onclick = () => dialog.close();
   submit.onclick = async () => {
    const items = [...selected.values()];
    if (!items.length || !confirm(t('project_delete_confirm') + '\n\n' + items.map(row => row.title).join('\n'))) return;
    if (selected.has(project?.id) && !safeSwitch()) return;
    submit.disabled = true;
    try {
     const result = await api('/projects/archive/selected', {revisions:Object.fromEntries(items.map(row => [row.id,row.revision]))});
     if (projectDirty && !result.archived.includes(project?.id)) syncProject();
     projects = projects.filter(row => !result.archived.includes(row.id));
     if (result.archived.includes(project?.id)) {
      project = structuredClone(projects[0] || {title:t('media_default_project'),revision:0,scenes:[]});
      sceneIndex = 0;
      projectDirty = false;
      resetProjectMedia();
      const url = new URL(location.href);
      if (project.id) url.searchParams.set('project',project.id);
      else url.searchParams.delete('project');
      history.replaceState(null,'',url);
     }
     dialog.close();
     renderProject();
     await refreshProjectOutputs();
     notice(t('project_archived_count').replace('{count}',result.archived.length));
    } catch (error) { status.textContent = error.message; submit.disabled = false; }
   };
   // This dialog comes after the scripts in the page, so its labels are written when it opens.
   for(const e of dialog.querySelectorAll('[data-t]'))e.textContent=t(e.dataset.t);
   dialog.showModal();
  } catch (error) { notice(error.message); }
 };
});
