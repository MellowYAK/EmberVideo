let downloadTimer;
async function loadDownloadTools(){
 const selected=$('#download-project').value;
 const rows=await api('/projects');$('#download-project').replaceChildren(option('',t('download_library')),...rows.map(p=>option(p.id,p.title)));$('#download-project').value=selected;
 await refreshDownloads();
}
async function refreshDownloads(){
 clearTimeout(downloadTimer);
 const rows=await api('/tools/youtube/assets'),box=$('#download-assets');box.replaceChildren();
 for(const row of rows){
  const card=document.createElement('article');card.className='card';const title=document.createElement('h3'),status=document.createElement('p'),link=document.createElement('a');
  title.textContent=row.name||(row.name_key?catalog[row.name_key]:'')||row.source_url;status.textContent=t('download_'+row.status)+' · '+(row.progress||0)+'%';link.textContent=t('download_source');link.href=row.source_url;link.target='_blank';link.rel='noopener noreferrer';card.append(title,status);if(row.source_url)card.append(link);
  if(row.status==='ready'){
   const player=document.createElement(row.mode==='video'?'video':'audio');player.controls=true;player.preload='none';player.src='/tools/youtube/assets/'+row.id+'/file';player.style.cssText='max-width:100%;max-height:260px';
   const save=document.createElement('a');save.textContent=t('download_save');save.href=player.src;save.download=row.id+(row.mode==='video'?'.mp4':'.mp3');
   const attach=document.createElement('button');attach.textContent=t('download_attach');attach.onclick=async()=>{try{const pid=$('#download-project').value;if(!pid)throw Error(t('download_choose_project'));await api('/tools/youtube/assets/'+row.id+'/attach/'+pid,{});notice(t('download_attached'));}catch(e){notice(e.message);}};
   card.append(player,save,attach);addTranscriptionControls(card,row);if(row.mode==='audio'){
    const kind=document.createElement('select'),name=document.createElement('input'),tags=document.createElement('input'),folder=document.createElement('input'),add=document.createElement('button');
    kind.append(option('music',t('download_library_music')),option('sound',t('download_library_sound')));
    for(const [field,key] of [[kind,'download_library_kind'],[name,'download_library_name'],[tags,'download_library_tags'],[folder,'download_library_folder']]){const label=document.createElement('label');label.textContent=t(key);label.append(field);card.append(label);}
    name.value=row.name||'';folder.value='imports';add.textContent=t('download_library_add');
    add.onclick=async()=>{add.disabled=true;try{const result=await api('/tools/youtube/assets/'+row.id+'/library',{kind:kind.value,name:name.value,tags:tags.value.split(',').map(x=>x.trim()).filter(Boolean),folder:folder.value});notice(t('download_library_saved')+' '+result.id);if(typeof refreshMusic==='function')await refreshMusic();}catch(e){notice(e.message);}finally{add.disabled=false;}};card.append(add);
   }if(row.mode==='video'){const review=document.createElement('button');review.textContent=t('footage_review');review.onclick=()=>openFootage(row).catch(e=>notice(e.message));card.append(review);}
  }else if(['queued','running'].includes(row.status)){
   const cancel=document.createElement('button');cancel.textContent=t('download_cancel');cancel.onclick=async()=>{try{await api('/tools/youtube/assets/'+row.id+'/cancel',{});await refreshDownloads();}catch(e){notice(e.message);}};card.append(cancel);
  }else if(row.error_key){const error=document.createElement('p');error.textContent=catalog[row.error_key]||t('error');card.append(error);}
  const id=document.createElement('small');id.textContent=row.id;card.append(id);box.append(card);
 }
 if(rows.some(x=>['queued','running'].includes(x.status)))downloadTimer=setTimeout(()=>refreshDownloads().catch(e=>notice(e.message)),2500);
}

function addTranscriptionControls(card,row,sourceKind='download'){
 const button=document.createElement('button'),language=document.createElement('select'),result=document.createElement('div');
 for(const code of ['he','ru','en'])language.append(option(code,t('transcribe_'+code)));
 language.setAttribute('aria-label',t('transcribe_language'));button.textContent=t('transcribe_start');card.append(language,button,result);
 button.onclick=async()=>{button.disabled=true;try{
  const job=await api('/media/transcribe',{source_kind:sourceKind,asset_id:row.id,language:language.value});result.textContent=t('transcribe_pending')+' '+job.id;
  const poll=async()=>{try{const state=await api('/media/jobs/'+job.id);
   if(state.status==='ready'){const data=await api('/media/jobs/'+job.id+'/words');result.replaceChildren();const text=document.createElement('textarea');text.value=data.words.map(w=>w.text).join(' ');text.readOnly=true;text.setAttribute('aria-label',t('transcribe_text'));result.append(text);
    for(const kind of ['srt','vtt']){const link=document.createElement('a');link.textContent=t('transcribe_'+kind);link.href='/media/jobs/'+job.id+'/file/'+kind;link.download=job.id+'.'+kind;result.append(link);}button.disabled=false;
   }else if(['failed','cancelled'].includes(state.status)){result.textContent=state.error_key?catalog[state.error_key]:t('error');button.disabled=false;}
   else if(result.isConnected)setTimeout(poll,2500);
  }catch(e){result.textContent=e.message;button.disabled=false;}};await poll();
 }catch(e){result.textContent=e.message;button.disabled=false;}};
}
$('#download-form').onsubmit=async e=>{e.preventDefault();const button=$('#download-start');button.disabled=true;try{await api('/tools/youtube/import',{urls:$('#download-urls').value.split(/\s+/).filter(Boolean),mode:$('#download-mode').value,project_id:$('#download-project').value,combine:$('#download-mode').value==='audio'&&$('#download-combine').checked});await refreshDownloads();}catch(err){notice(err.message);}finally{button.disabled=false;}};
$('#download-mode').onchange=()=>{$('#download-combine-box').hidden=$('#download-mode').value!=='audio';};
$('#download-refresh').onclick=()=>loadDownloadTools().catch(e=>notice(e.message));
$('#download-search').onclick=async()=>{const b=$('#download-search');b.disabled=true;try{
 const data=await api('/tools/youtube/search?'+new URLSearchParams({query:$('#download-query').value,count:$('#download-count').value}));const box=$('#download-results');box.replaceChildren();
 for(const row of data.results){const label=document.createElement('label'),check=document.createElement('input'),text=document.createElement('span');check.type='checkbox';text.textContent=row.title+' · '+(row.channel||'');check.onchange=()=>{const list=new Set($('#download-urls').value.split(/\s+/).filter(Boolean));if(check.checked)list.add(row.source_url);else list.delete(row.source_url);$('#download-urls').value=[...list].join('\n');};label.append(check,text);box.append(label);}
 }catch(e){notice(e.message);}finally{b.disabled=false;}};
document.querySelector('[data-route="tools"]').addEventListener('click',()=>loadDownloadTools().catch(e=>notice(e.message)));
window.addEventListener('hashchange',()=>{if(location.hash==='#tools')loadDownloadTools().catch(e=>notice(e.message));});

let footage=null,footageProject=null;
async function openFootage(row){
 footage=row;$('#footage-editor').hidden=false;$('#footage-source').textContent=[row.name,row.channel,row.upload_date].filter(Boolean).join(' · ');
 $('#footage-player').src='/stock/clips/'+row.id+'/video';$('#footage-player').muted=true;
 $('#footage-start').value=0;$('#footage-end').value=Math.min(row.duration,10);$('#footage-sheet').hidden=true;
 for(const name of ['expected','observed','note','sources','status'])$('#footage-'+name).value='';$('#footage-status').textContent='';$('#footage-decision').value='uncertain';$('#footage-context').value='unverified';
 $('#footage-speed').value=100;$('#footage-volume').value=0;$('#footage-output').value='keep';
 const rows=await api('/projects');$('#footage-project').replaceChildren(option('',t('footage_choose_project')),...rows.map(p=>option(p.id,p.title)));if(rows.some(p=>p.id===$('#download-project').value))$('#footage-project').value=$('#download-project').value;
 await loadFootageProject();$('#footage-editor').scrollIntoView({behavior:'smooth'});
}
async function loadFootageProject(){const id=$('#footage-project').value;footageProject=id?await api('/projects/'+id):null;$('#footage-scene').replaceChildren(...(footageProject?.scenes||[]).map(s=>option(s.id,s.title+' · '+Number(s.duration.toFixed(2))+' '+t('media_seconds'))));}
$('#footage-project').onchange=()=>loadFootageProject().catch(e=>notice(e.message));
function footageRange(){return {start:Number($('#footage-start').value),end:Number($('#footage-end').value)};}
$('#footage-inspect').onclick=()=>{if(!footage)return;const range=footageRange();const img=$('#footage-sheet');img.hidden=false;img.src='/stock-review/'+footage.id+'/sheet?'+new URLSearchParams(range);img.onerror=()=>{img.hidden=true;notice(t('stock_review_failed'));};$('#footage-player').currentTime=range.start;};
$('#footage-player').ontimeupdate=()=>{const player=$('#footage-player');if(player.currentTime>=Number($('#footage-end').value))player.pause();};
$('#footage-player').onplay=()=>{const player=$('#footage-player'),range=footageRange();if(player.currentTime<range.start||player.currentTime>=range.end)player.currentTime=range.start;player.playbackRate=Number($('#footage-speed').value)/100;player.muted=Number($('#footage-volume').value)===0;player.volume=Math.min(1,Number($('#footage-volume').value)/100);};
$('#footage-feedback').onclick=async()=>{if(!footage)return;try{await api('/stock-review/'+footage.id+'/feedback',{...footageRange(),expected:$('#footage-expected').value,observed:$('#footage-observed').value,decision:$('#footage-decision').value,context_status:$('#footage-context').value,context_note:$('#footage-note').value,evidence_urls:$('#footage-sources').value.split(/\s+/).filter(Boolean)});$('#footage-status').textContent=t('footage_saved');}catch(e){notice(e.message);}};
$('#footage-place').onclick=async()=>{if(!footage||!footageProject)return;try{
 if(projectDirty&&project?.id===footageProject.id)throw Error(t('footage_unsaved'));
 const result=await api('/stock-review/'+footage.id+'/place',{...footageRange(),project_id:footageProject.id,revision:footageProject.revision,scene_id:$('#footage-scene').value,speed:Number($('#footage-speed').value)/100,volume:Number($('#footage-volume').value)/100,preset:$('#footage-output').value});
 footageProject=result.project;if(project?.id===footageProject.id){project=structuredClone(footageProject);projectDirty=false;await refreshStock();renderProject();}$('#footage-status').textContent=t('footage_placed');
 }catch(e){notice(e.message);}};

$('#download-query').addEventListener('input',()=>{$('#footage-google').href='https://www.google.com/search?'+new URLSearchParams({q:'site:youtube.com '+$('#download-query').value});});
