// Library editing keeps one stable voice ID while reference revisions are immutable.
const voiceEditor=document.createElement('dialog');
voiceEditor.id='voice-editor';
voiceEditor.innerHTML='<div class="row"><h2 data-t="edit_voice_details"></h2><button type="button" id="voice-editor-close" data-t="word_close"></button></div><div id="voice-editor-form"></div><section><h3 data-t="samples_title"></h3><p data-t="samples_help"></p><div id="voice-samples"></div><label><span data-t="samples_add"></span><input id="voice-sample-files" type="file" accept="audio/*" multiple></label><button type="button" id="voice-samples-save" data-t="samples_save"></button><p id="voice-sample-state" role="status"></p><h3 data-t="samples_result"></h3><audio id="voice-updated-reference" controls></audio><label><span data-t="samples_preview_text"></span><textarea id="voice-preview-text" maxlength="500" rows="3"></textarea></label><button type="button" id="voice-preview-generate" data-t="samples_generate"></button><p id="voice-preview-state" role="status"></p><audio id="voice-generated-preview" controls hidden></audio></section>';
document.body.append(voiceEditor);
const oldDetails=$('#edit').parentElement;
$('#voice-editor-form').append($('#edit'));oldDetails.remove();$('#edit-voice').hidden=true;
$('#voice-editor-close').onclick=()=>voiceEditor.close();
voiceEditor.addEventListener('close',()=>voiceEditor.querySelectorAll('audio').forEach(a=>a.pause()));
const filters=document.createElement('div');filters.className='row voice-filters';
filters.innerHTML='<label><span data-t="voice_search"></span><input id="voice-search" type="search"></label><label><span data-t="category"></span><select id="voice-category-filter"></select></label><label><span data-t="voice_kind"></span><select id="voice-kind-filter"></select></label>';
$('#voice-library').prepend(filters);
$('#voice-search').oninput=renderLibrary;
$('#voice-category-filter').onchange=renderLibrary;$('#voice-kind-filter').onchange=renderLibrary;
let voiceDetails={},engineNames={};
// What each voice is and which engine it belongs to, so nobody has to guess from its name.
async function loadVoiceDetails(){
 const data=await api('/voice-catalog');voiceDetails=Object.fromEntries(data.voices.map(v=>[v.id,v]));
 engineNames=Object.fromEntries(data.models.map(m=>[m.id,m.label_key]));renderLibrary();
}
const engineName=id=>catalog[engineNames[id]]||id;
function voiceFacts(v){
 const facts=document.createElement('div');facts.className='voice-facts';
 const kind=document.createElement('strong');kind.className='voice-kind '+v.kind;kind.textContent=t('kind_'+v.kind);kind.title=t('kind_'+v.kind+'_help');
 const help=document.createElement('p');help.textContent=t('kind_'+v.kind+'_help');
 const engine=document.createElement('p');
 if(v.kind==='fine_tuned')engine.textContent=t('engine_only')+' '+engineName(v.best_engine||v.engines?.[0]||v.training_engine);
 else if(v.best_engine)engine.textContent=t('engine_chosen')+' '+engineName(v.best_engine);
 else engine.textContent=t('engine_fits')+' '+(v.compatible_models||v.engines||[]).map(engineName).join(', ');
 facts.append(kind,help,engine);
 if(v.kind==='sample'&&v.engine_chosen===false){const warn=document.createElement('p');warn.className='voice-warning';warn.textContent=t('engine_not_chosen')+' '+engineName(v.saved_model);facts.append(warn);}
 if(v.kind==='fine_tuned'&&v.fine_tuning?.status==='adapter_unavailable'){const warn=document.createElement('p');warn.className='voice-warning';warn.textContent=t('adapter_missing');facts.append(warn);}
 return facts;
}
async function loadPacks(){
 const state=$('#voice-packs-state'),list=$('#voice-pack-list');
 try{
  const data=await api('/voice-packs');state.textContent=!data.voices.length?t('packs_empty'):data.online?'':t('packs_offline');list.replaceChildren();let running=false;
  for(const v of data.voices){
   const card=document.createElement('article'),title=document.createElement('h3'),meta=document.createElement('p'),get=document.createElement('button');
   title.textContent=v.name;meta.textContent=[t(v.language),t('gender_'+v.gender),Math.max(1,Math.round(v.size/1048576))+' MB'].join(' \u00b7 ');
   const note=document.createElement('p');note.textContent=v.description?.[uiLanguage]||'';
   const busy=v.job?.status==='running';running=running||busy;
   get.type='button';get.disabled=v.installed||busy;get.textContent=v.installed?t('pack_installed'):busy?t('pack_downloading')+' '+v.job.progress+'%':t('pack_download');
   get.onclick=async()=>{get.disabled=true;try{await api('/voice-packs/'+v.id,{});}catch(e){notice(e.message);}await loadPacks();};
   card.append(title,meta,voiceFacts(v),note,get);
   if(v.job?.status==='failed'){const bad=document.createElement('p');bad.className='voice-warning';bad.textContent=v.job.error;card.append(bad);}
   list.append(card);
  }
  if(running)setTimeout(loadPacks,1500);else if(loadPacks.running){await loadVoices();await loadVoiceDetails();}
  loadPacks.running=running;
 }catch(e){state.textContent=e.message;}
}
$('#voice-packs').addEventListener('toggle',()=>{if($('#voice-packs').open)loadPacks();});
let editingVoice=null,sampleRows=[],sampleBusy=false,voiceLimit=24;

async function openVoiceEditor(v){
 editingVoice=v;$('#edit-voice').value=v.id;editSelection();
 $('#voice-sample-state').textContent='';$('#voice-preview-state').textContent='';
 $('#voice-generated-preview').hidden=true;$('#voice-sample-files').value='';
 $('#voice-preview-text').value=t('sample_'+(v.language||'en'));
 $('#voice-samples').replaceChildren();voiceEditor.showModal();
 try{await refreshVoiceSamples(v.id);}catch(e){notice(e.message);}
}
async function refreshVoiceSamples(id){
 const data=await api('/voices/'+id+'/samples');if(editingVoice?.id!==id)return;
 sampleRows=data.samples;$('#voice-samples').replaceChildren();
 for(const sample of sampleRows){
  const row=document.createElement('div');row.className='voice-sample-row';
  const label=document.createElement('label'),check=document.createElement('input'),name=document.createElement('span');
  check.type='checkbox';check.checked=true;check.dataset.sample=sample.id;name.textContent=sample.name;
  label.append(check,name);const audio=document.createElement('audio');audio.controls=true;audio.preload='none';audio.src='/voices/'+id+'/samples/'+sample.id+'?v='+Date.now();
  const download=document.createElement('a');download.href='/voices/'+id+'/samples/'+sample.id+'?download=true';download.download=sample.name;download.textContent=t('samples_download');
  const remove=document.createElement('button');remove.type='button';
  const update=()=>{remove.textContent=t(check.checked?'samples_remove':'samples_restore');row.dataset.removed=String(!check.checked);name.style.textDecoration=check.checked?'':'line-through';};
  remove.onclick=()=>{if(sampleBusy)return;check.checked=!check.checked;update();};check.onchange=update;update();
  row.append(label,audio,download,remove);$('#voice-samples').append(row);
 }
 $('#voice-updated-reference').src='/voices/'+id+'/reference?v='+Date.now();
}
const originalRenderLibrary=renderLibrary;
renderLibrary=function(){
 const category=$('#voice-category-filter'),previous=category.value;
 category.replaceChildren(option('',t('all')),...[...new Set(voices.map(v=>v.category))].filter(Boolean).map(c=>option(c,catalog['ui.voice.'+c]||c)));
 if([...category.options].some(o=>o.value===previous))category.value=previous;
 const kinds=$('#voice-kind-filter'),kindBefore=kinds.value;
 kinds.replaceChildren(option('',t('all')),...['fine_tuned','sample','engine'].map(k=>option(k,t('kind_'+k))));kinds.value=kindBefore||'';
 originalRenderLibrary();
 const rows=voices.filter(v=>($('#library-language').value==='all'||v.language===$('#library-language').value)&&($('#library-gender').value==='all'||voiceGender(v)===$('#library-gender').value));
 let count=0;
 rows.forEach((v,i)=>{
  const card=$('#voice-cards').children[i];if(!card)return;
  const facts=voiceDetails[v.id];if(facts?.kind)card.querySelector('p').after(voiceFacts(facts));
  card.hidden=!!((kinds.value&&facts?.kind!==kinds.value)||(category.value&&v.category!==category.value)||!voiceLabel(v).toLocaleLowerCase().includes($('#voice-search').value.trim().toLocaleLowerCase()));
  if(!card.hidden&&++count>voiceLimit)card.hidden=true;
  const star=document.createElement('button');star.type='button';star.textContent=v.favorite?'★':'☆';star.title=t('favorite');star.setAttribute('aria-label',t('favorite'));star.setAttribute('aria-pressed',String(!!v.favorite));star.onclick=async()=>{try{await api('/voice-designer/favorites/'+v.id,{favorite:!v.favorite});await loadVoices();}catch(e){notice(e.message);}};card.prepend(star);
  if(v.id==='general')return;
  const actions=document.createElement('details');actions.className='voice-card-actions';const menu=document.createElement('summary');menu.textContent='⋯';menu.setAttribute('aria-label',t('shell_actions'));menu.title=t('shell_actions');actions.append(menu);
  const edit=document.createElement('button');edit.type='button';edit.textContent=t('edit');edit.onclick=()=>openVoiceEditor(v);
  const remove=document.createElement('button');remove.type='button';remove.textContent=t('voice_delete');remove.onclick=async()=>{
   if(!confirm(t('voice_delete_confirm').replace('{name}',voiceLabel(v))))return;
   try{await api('/voices/'+v.id+'/archive',{});await loadVoices();notice(t('saved'));}catch(e){notice(e.message);}
  };actions.append(edit,remove);
  if(v.id.startsWith('voice_')){const share=document.createElement('button');share.type='button';share.textContent=t('share_prepare');share.onclick=async()=>{
   if(!confirm(t('share_confirm').replace('{name}',voiceLabel(v))))return;
   try{const made=await api('/voice-packs/share/'+v.id,{permission:true});notice(t('share_ready')+' '+made.folder);}catch(e){notice(e.message);}
  };actions.append(share);}
  card.append(actions);
 });
 $('#library-count').textContent=t('library_count').replace('{count}',count);
 if(count>voiceLimit){const more=document.createElement('button');more.type='button';more.className='show-more';more.textContent=t('shell_more');more.onclick=()=>{voiceLimit+=24;renderLibrary();};$('#voice-cards').append(more);}
};
$('#library-language').onchange=renderLibrary;$('#library-gender').onchange=renderLibrary;
$('#voice-search').oninput=renderLibrary;$('#voice-category-filter').onchange=renderLibrary;
$('#edit').onsubmit=async e=>{
 e.preventDefault();const id=editingVoice?.id;if(!id)return;
 try{await api('/voices/'+id,{name:$('#edit-name').value,category:$('#edit-category').value,language:$('#edit-language').value,gender:$('#edit-gender').value});await loadVoices();editingVoice=voices.find(v=>v.id===id);$('#edit-voice').value=id;editSelection();notice(t('saved'));}catch(err){notice(err.message);}
};
$('#voice-samples-save').onclick=async()=>{
 if(sampleBusy||!editingVoice)return;
 const id=editingVoice.id,keep=[...$('#voice-samples').querySelectorAll('input:checked')].map(i=>i.dataset.sample),files=[...$('#voice-sample-files').files];
 if(!keep.length&&!files.length){notice(t('samples_keep_one'));return;}
 if(keep.length+files.length>20){notice(t('reference_count'));return;}
 if(keep.length<sampleRows.length&&!confirm(t('samples_remove_confirm')))return;
 const data=new FormData();data.append('keep',JSON.stringify(keep));files.forEach(f=>data.append('file',f,f.name));
 sampleBusy=true;$('#voice-samples-save').disabled=true;$('#voice-preview-generate').disabled=true;$('#voice-editor-close').disabled=true;
 $('#voice-sample-state').textContent=t('clone_busy');
 try{await api('/voices/'+id+'/samples',data);await loadVoices();$('#edit-voice').value=id;editSelection();await refreshVoiceSamples(id);$('#voice-sample-files').value='';$('#voice-generated-preview').hidden=true;$('#voice-sample-state').textContent=t('samples_updated');}
 catch(e){$('#voice-sample-state').textContent=e.message;}
 finally{sampleBusy=false;$('#voice-samples-save').disabled=false;$('#voice-preview-generate').disabled=false;$('#voice-editor-close').disabled=false;}
};
voiceEditor.addEventListener('cancel',e=>{if(sampleBusy)e.preventDefault();});
$('#voice-preview-generate').onclick=async()=>{
 const v=editingVoice;if(!v)return;
 const button=$('#voice-preview-generate');button.disabled=true;
 try{
  const data=new FormData();data.append('spec',JSON.stringify({mode:'tts',voice:v.id,language:$('#edit-language').value,text:$('#voice-preview-text').value,use_saved:true}));
  const job=await api('/jobs',data);$('#voice-preview-state').textContent=t('queued');
  for(;;){
   await new Promise(r=>setTimeout(r,2000));const status=await api('/jobs/'+job.id);
   if(status.status==='ready'){if(editingVoice?.id===v.id){$('#voice-generated-preview').src='/jobs/'+job.id+'/audio';$('#voice-generated-preview').hidden=false;$('#voice-preview-state').textContent=t('samples_preview_ready');}break;}
   if(['failed','cancelled'].includes(status.status))throw Error(status.error||t('failed'));
  }
 }catch(e){$('#voice-preview-state').textContent=e.message;}finally{button.disabled=false;}
};
const plainLoadVoices=loadVoices;
loadVoices=async function(){await plainLoadVoices();loadVoiceDetails().catch(()=>{});};
if(voices.length)loadVoiceDetails().catch(()=>{});
// Saved setups of the voice chosen in the settings list.
function profileVoice(){const id=$('#processing-scope').value;return id&&id!=='global'?voices.find(v=>v.id===id):null;}
async function loadProfiles(){
 const v=profileVoice(),list=$('#profile-list');list.replaceChildren();
 $('#profiles-voice').textContent=v?voiceLabel(v):t('profile_choose_voice');
 $('#profile-save').disabled=!v;$('#voice-file-save').disabled=!v||!v.id.startsWith('voice_');if(!v)return;
 const data=await api('/voice-profiles?voice_id='+encodeURIComponent(v.id));if(profileVoice()?.id!==v.id)return;
 if(!data.profiles.length){const none=document.createElement('p');none.textContent=t('profile_none');list.append(none);}
 for(const p of data.profiles){
  const card=document.createElement('article'),title=document.createElement('h3'),note=document.createElement('p'),facts=document.createElement('p'),row=document.createElement('div');
  title.textContent=p.name+(p.active?' \u00b7 '+t('profile_active'):'');note.textContent=p.note||'';row.className='row';
  facts.textContent=[engineName(p.settings.model),t('settings_summary').replace('{quality}',t({quality:'quality_mode',fast:'fast',super_fast:'super_fast',ultra_fast:'ultra_fast'}[p.settings.quality])).replace('{speed}',p.settings.speed).replace('{echo}',p.settings.echo||0),t(p.shared?'profile_shared':'profile_private')].join(' \u00b7 ');
  const act=(key,body,after)=>{const b=document.createElement('button');b.type='button';b.textContent=t(key);b.onclick=async()=>{
   if(body.action==='delete'&&!confirm(t('profile_delete_confirm').replace('{name}',p.name)))return;
   try{const r=await api('/voice-profiles/'+p.id,body);await after?.(r);await loadProfiles();}catch(e){notice(e.message);}};row.append(b);return b;};
  act('profile_apply',{action:'apply'},async r=>{await loadProcessing();$('#profiles-state').textContent=t(r.files_match?'profile_applied':'profile_files_changed');}).disabled=p.active;
  act(p.shared?'profile_keep_private':'profile_share',{action:p.shared?'keep_private':'share'});act('profile_delete',{action:'delete'});
  card.append(title,facts,note,row);list.append(card);
 }
}
$('#profile-save').onclick=async()=>{
 const v=profileVoice(),name=$('#profile-name').value.trim();if(!v)return;if(!name){$('#profile-name').focus();return;}
 // Saves what is on the form now and makes it active, so the profile is what the person hears.
 try{const settings=processingValues();processingData=await api('/processing',{scope:v.id,settings});await api('/voice-profiles',{voice_id:v.id,name,note:$('#profile-note').value,settings});
  $('#profile-name').value='';$('#profile-note').value='';$('#profiles-state').textContent=t('saved');await loadProfiles();}catch(e){notice(e.message);}
};
$('#voice-file-save').onclick=()=>{const v=profileVoice();if(v)location.href='/voice-packs/file/'+v.id;};
$('#voice-file-open').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;const data=new FormData();data.append('file',file,file.name);
 try{const made=await api('/voice-packs/file',data);await loadVoices();$('#processing-scope').value=made.id;showProcessing();$('#profiles-state').textContent=t('voice_file_ready')+' '+made.name;await loadProfiles();}
 catch(error){notice(error.message);}finally{e.target.value='';}
};
$('#processing-scope').addEventListener('change',()=>loadProfiles().catch(e=>notice(e.message)));
const plainLoadProcessing=loadProcessing;
loadProcessing=async function(){await plainLoadProcessing();await loadProfiles().catch(()=>{});};
