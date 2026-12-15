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
filters.innerHTML='<label><span data-t="voice_search"></span><input id="voice-search" type="search"></label><label><span data-t="category"></span><select id="voice-category-filter"></select></label>';
$('#voice-library').prepend(filters);
$('#voice-search').oninput=renderLibrary;
$('#voice-category-filter').onchange=renderLibrary;
let editingVoice=null,sampleRows=[],sampleBusy=false;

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
 originalRenderLibrary();
 const rows=voices.filter(v=>($('#library-language').value==='all'||v.language===$('#library-language').value)&&($('#library-gender').value==='all'||voiceGender(v)===$('#library-gender').value));
 let count=0;
 rows.forEach((v,i)=>{
  const card=$('#voice-cards').children[i];if(!card)return;
  card.hidden=!!((category.value&&v.category!==category.value)||!voiceLabel(v).toLocaleLowerCase().includes($('#voice-search').value.trim().toLocaleLowerCase()));
  if(!card.hidden)count++;
  const star=document.createElement('button');star.type='button';star.textContent=v.favorite?'★':'☆';star.title=t('favorite');star.setAttribute('aria-label',t('favorite'));star.setAttribute('aria-pressed',String(!!v.favorite));star.onclick=async()=>{try{await api('/voice-designer/favorites/'+v.id,{favorite:!v.favorite});await loadVoices();}catch(e){notice(e.message);}};card.prepend(star);
  if(v.id==='general')return;
  const actions=document.createElement('div');actions.className='row voice-card-actions';
  const edit=document.createElement('button');edit.type='button';edit.textContent=t('edit');edit.onclick=()=>openVoiceEditor(v);
  const remove=document.createElement('button');remove.type='button';remove.textContent=t('voice_delete');remove.onclick=async()=>{
   if(!confirm(t('voice_delete_confirm').replace('{name}',voiceLabel(v))))return;
   try{await api('/voices/'+v.id+'/archive',{});await loadVoices();notice(t('saved'));}catch(e){notice(e.message);}
  };actions.append(edit,remove);card.append(actions);
 });
 $('#library-count').textContent=t('library_count').replace('{count}',count);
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
