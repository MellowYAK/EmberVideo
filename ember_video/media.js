let mediaAssets=[],mediaAudio=[],mediaJob=null,mediaAlignment=null,mediaWords=null,mediaTimer=null;
function mediaSelect(selector,rows,value){const node=$(selector);node.replaceChildren(option('',t('mv_none')),...rows.map(r=>option(r.id,r.name||r.id)));if(value&&!rows.some(r=>r.id===value))node.append(option(value,t('shell_missing_item')));node.value=value||'';}
function renderMediaFields(){$("#review-mode").value=project?.workflow||"direct";$("#review-materials").replaceChildren();$("#review-approve").hidden=true;$("#review-state").textContent="";const s=currentScene();mediaSelect('#scene-asset',mediaAssets,s?.image_id);mediaSelect('#scene-audio-job',mediaAudio,s?.audio_job_id);mediaSelect('#project-audio-job',mediaAudio,project?.audio_job_id);$('#project-language').value=project?.language||'he';$('#scene-effect').value=s?.effect||'none';$('#scene-duration-mode').value=s?.duration_mode||'fixed';$('#scene-preview').hidden=!s?.image_id;if(s?.image_id)$('#scene-preview').src='/media/assets/'+s.image_id+'/image';renderMediaExtras();if(typeof renderStock==='function')renderStock();}
let renderLocalCards;
async function refreshMedia(){if(typeof refreshStock==='function')await refreshStock();[mediaAssets,mediaAudio]=await Promise.all([api('/media/assets'),api('/jobs')]);renderMediaFields();const box=$('#media-assets');box.replaceChildren();for(const asset of mediaAssets){const figure=document.createElement('figure'),img=document.createElement('img'),label=document.createElement('figcaption');img.src='/media/assets/'+asset.id+'/image';img.alt=asset.name;img.loading='lazy';label.textContent=asset.name;figure.append(img,label);box.append(figure);}if(renderLocalCards)await renderLocalCards(box);}
$('#media-refresh').onclick=()=>refreshMedia().catch(e=>notice(e.message));
for(const id of ['scene-asset','scene-audio-job','scene-duration-mode','scene-effect','project-audio-job','project-language'])$('#'+id).onchange=()=>{syncProject();dirty();renderMediaFields();};
async function saveMediaProject(){if(project?.id&&!projectDirty)return;syncProject();const {id,...body}=project;project=await api('/projects'+(id?'/'+id:''),body);projects=await api('/projects');projectDirty=false;renderProject();}
function mediaStatus(state){$('#media-state').textContent=state.error||t('mv_status_'+state.status)+(state.status==='running'&&state.total_frames?' · '+Math.round(100*state.frames/state.total_frames)+'%':state.status==='running'&&state.words?' · '+state.words+' '+t('mv_words'):'');$('#media-cancel').hidden=!['queued','running','cancelling'].includes(state.status);$('#media-align').disabled=!$('#media-cancel').hidden;$('#media-render').disabled=!$('#media-cancel').hidden;}
async function pollMedia(){clearTimeout(mediaTimer);if(!mediaJob)return;const requested=mediaJob;try{const state=await api('/media/jobs/'+requested);if(mediaJob!==requested)return;mediaStatus(state);if(['queued','running','cancelling'].includes(state.status)){mediaTimer=setTimeout(pollMedia,1500);return;}if(state.status==='ready'){if(state.kind==='align'){mediaAlignment=mediaJob;localStorage.setItem('ember-media-alignment',mediaAlignment);await loadMediaWords();}else{const base='/media/jobs/'+mediaJob+'/file/';$('#media-player').src=base+'video';$('#media-download').href=base+'video';$('#media-srt').href=base+'srt';$('#media-vtt').href=base+'vtt';$('#media-mixed-audio').href=base+'audio';$('#media-result').hidden=false;let identity=$('#media-video-identity');if(!identity){identity=document.createElement('p');identity.id='media-video-identity';$('#media-result').prepend(identity);}identity.textContent=t('project_video_id')+' '+(state.video_job_id||mediaJob);identity.style.overflowWrap='anywhere';for(const id of ['media-srt','media-vtt','media-mixed-audio'])$('#'+id).hidden=state.kind==='import_video';}}}catch(error){notice(error.message);}}
$('#media-align').onclick=async()=>{try{await saveMediaProject();const state=await api('/media/align',{project_id:project.id,revision:project.revision});mediaJob=state.id;localStorage.setItem('ember-media-job',mediaJob);$('#media-words-panel').hidden=true;$('#media-result').hidden=true;mediaStatus(state);pollMedia();}catch(error){notice(error.message);}};
async function loadMediaWords(){mediaWords=await api('/media/jobs/'+mediaAlignment+'/words');$('#media-words-panel').hidden=false;$('#media-timeline-audio').src='/media/jobs/'+mediaAlignment+'/file/audio';const table=$('#media-words');table.replaceChildren();const header=document.createElement('div');header.className='word-row';for(const key of ['mv_text','mv_start','mv_end','mv_listen','word_style']){const node=document.createElement('strong');node.textContent=t(key);header.append(node);}table.append(header);for(const [i,w] of mediaWords.words.entries()){const row=document.createElement('div');row.className='word-row'+(w.probability<.7?' uncertain':'');for(const key of ['text','start','end']){const field=document.createElement('input');field.value=w[key];field.setAttribute('aria-label',t('mv_'+key)+' '+(i+1));if(key!=='text'){field.type='number';field.min='0';field.step='.01';}else field.dir='auto';field.onchange=()=>{w[key]=key==='text'?field.value:Number(field.value);};row.append(field);}const play=document.createElement('button');play.textContent='▶';play.setAttribute('aria-label',t('mv_listen'));play.onclick=()=>{const audio=$('#media-timeline-audio');audio.currentTime=w.start;audio.play();};const edit=document.createElement('button');edit.textContent=t('word_style');edit.onclick=()=>openWordStyle(i);row.append(play,edit);table.append(row);}}
async function saveMediaWords(){mediaWords=await api('/media/jobs/'+mediaAlignment+'/words',{revision:mediaWords.revision,words:mediaWords.words});}
$('#media-save-words').onclick=async()=>{try{await saveMediaWords();notice(t('saved'));}catch(error){notice(error.message);}};
$('#media-render').onclick=async()=>{try{await saveMediaProject();await saveMediaWords();const state=await api('/media/render',{alignment_id:mediaAlignment,words_revision:mediaWords.revision,...mediaOptions(),project_id:project.id});mediaJob=state.id;localStorage.setItem('ember-media-job',mediaJob);mediaStatus(state);pollMedia();}catch(error){notice(error.message);}};
$('#media-cancel').onclick=async()=>{try{mediaStatus(await api('/media/jobs/'+mediaJob+'/cancel',{}));}catch(error){notice(error.message);}};
async function initMedia(){await refreshMedia();await initMediaExtras();mediaAlignment=null;mediaJob=null;}

let reviewedProject=null;
$('#review-mode').onchange=()=>{if(project){project.workflow=$('#review-mode').value;dirty();$('#review-approve').hidden=true;}};
$('#review-open').onclick=async()=>{try{
 await saveMediaProject();const result=await api('/media/review',{project_id:project.id,revision:project.revision});reviewedProject={id:project.id,revision:project.revision};
 const box=$('#review-materials');box.replaceChildren();
 const addAudio=id=>{if(id){const audio=document.createElement('audio');audio.controls=true;audio.src='/jobs/'+id+'/audio';box.append(audio);}};
 addAudio(result.project.audio_job_id);
 for(const scene of result.project.scenes){const title=document.createElement('h3');title.textContent=scene.title;const img=document.createElement(scene.clip_id?'video':'img');if(scene.clip_id){img.controls=true;img.muted=true;img.src='/stock/clips/'+scene.clip_id+'/video';}else img.src='/media/assets/'+scene.image_id+'/image';img.alt=scene.title;img.style.cssText='max-width:240px;max-height:160px;object-fit:contain';box.append(title,img);addAudio(scene.audio_job_id);}
 $('#review-state').textContent=t(result.approved?'review_approved':'review_pending');$('#review-approve').hidden=result.approved;
 }catch(error){notice(error.message);}};
$('#review-approve').onclick=async()=>{try{if(!reviewedProject||projectDirty||reviewedProject.id!==project.id||reviewedProject.revision!==project.revision)throw Error(t('review_again'));await api('/media/approve',{project_id:project.id,revision:project.revision});$('#review-state').textContent=t('review_approved');$('#review-approve').hidden=true;}catch(error){notice(error.message);}};

{
 const picker=$('#media-upload'),zone=picker.closest('.card'),progress=$('#local-progress'),results=$('#local-results');
 const cancel=$('#local-cancel');
 let current=null,stopped=false;
 cancel.onclick=()=>{stopped=true;current?.abort();};
 function uploadFile(file,index,line){
  return new Promise((resolve,reject)=>{
   cancel.disabled=false;const xhr=current=new XMLHttpRequest(),body=new FormData();
   body.append('file',file);
   xhr.open('POST','/media/local');
   xhr.responseType='json';
   xhr.setRequestHeader('X-Ember-Request','1');
   xhr.setRequestHeader('X-Ember-Language',uiLanguage);
   xhr.upload.onprogress=e=>{
    if(e.lengthComputable){progress.value=index+e.loaded/e.total;line.textContent=file.name+' · '+Math.floor(100*e.loaded/e.total)+'%';}
   };
   xhr.upload.onload=()=>{line.textContent=file.name+' · '+t('local_process');cancel.disabled=true;};
   xhr.onload=()=>{
    if(xhr.status>=200&&xhr.status<300&&xhr.response?.id)resolve(xhr.response);
    else reject(Error(typeof xhr.response?.detail==='string'?xhr.response.detail:t('error')));
   };
   xhr.onerror=()=>reject(Error(t('error')));
   xhr.onabort=()=>reject(Error(t('local_stopped')));
   xhr.send(body);
  });
 }
 function actions(card,entry){
  const kind={assets:'image',music:'music',clips:'clip'}[entry.kind];
  if(project?.id){
   const pid=project.id,button=document.createElement('button');
   button.type='button';button.textContent=t('local_link')+' · '+project.title;
   button.onclick=async()=>{
    button.disabled=true;
    try{await api('/projects/'+pid+'/assets',{kind,asset_id:entry.id});button.textContent=t('local_linked');}
    catch(e){notice(e.message);button.disabled=false;}
   };
   card.append(button);
  }
  if(kind==='music'||kind==='clip'){
   if(entry.has_audio!==false)addTranscriptionControls(card,entry,kind);
   if(kind==='clip'&&entry.has_audio!==false){
    const link=document.createElement('a');
    link.href='/dubbing-studio?clip='+entry.id+'&lang='+uiLanguage;
    link.textContent=t('local_dub');card.append(link);
   }
  }
 }
 renderLocalCards=async box=>{
  const rows=await api('/media/local');
  for(const entry of rows){
   const card=document.createElement('figure'),title=document.createElement('figcaption');
   const clip=entry.kind==='clips',player=document.createElement(clip?'video':'audio');
   player.controls=true;player.preload='none';
   if(clip)player.poster='/stock/clips/'+entry.id+'/poster';
   player.src=clip?'/stock/clips/'+entry.id+'/video':'/music/'+entry.id+'/audio';
   title.textContent=entry.name;card.append(player,title);actions(card,entry);box.append(card);
  }
 };
 async function importLocal(files){
  if(picker.disabled||!files.length)return;
  picker.disabled=true;stopped=false;cancel.hidden=false;
  progress.max=files.length;progress.value=0;progress.hidden=false;results.replaceChildren();
  try{
   for(const [index,file] of files.entries()){
    if(stopped)break;
    const card=document.createElement('div'),line=document.createElement('p');
    results.append(card);card.append(line);line.textContent=file.name+' …';
    try{
     const entry=await uploadFile(file,index,line);
     line.textContent=file.name+' · '+t(entry.duplicate?'local_duplicate':'saved');
     if(entry.duplicate||entry.kind==='assets')actions(card,entry);
    }catch(e){line.textContent=file.name+' · '+e.message;}
    if(!stopped)progress.value=index+1;
   }
   await refreshMedia();
   if(typeof refreshMusic==='function')await refreshMusic();
  }catch(e){notice(e.message);}
  finally{picker.disabled=false;picker.value='';current=null;cancel.hidden=true;}
 }
 picker.onchange=()=>importLocal([...picker.files]);
 zone.addEventListener('dragover',e=>e.preventDefault());
 zone.addEventListener('drop',e=>{e.preventDefault();importLocal([...e.dataTransfer.files]);});
}
