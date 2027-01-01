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
filters.innerHTML='<label><span data-t="voice_search"></span><input id="voice-search" type="search"></label><label><span data-t="category"></span><select id="voice-category-filter"></select></label><label><span data-t="voice_kind"></span><select id="voice-kind-filter"></select></label><label><span data-t="voice_tag"></span><select id="voice-tag-filter"></select></label>';
$('#voice-library').prepend(filters);
let voiceDetails={},engineNames={},engineReady={},detailsLoaded=false,detailsAsked=false;
// What each voice is and which engine it belongs to, so nobody has to guess from its name.
async function loadVoiceDetails(){
 const data=await api('/voice-catalog');voiceDetails=Object.fromEntries(data.voices.map(v=>[v.id,v]));
 engineNames=Object.fromEntries(data.models.map(m=>[m.id,m.label_key]));engineReady=Object.fromEntries(data.models.map(m=>[m.id,m.available]));detailsLoaded=true;renderLibrary();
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
   const note=document.createElement('p');note.textContent=[inLanguage(v.tagline),inLanguage(v.description)].filter(Boolean).join(' — ');
   const uses=document.createElement('p');uses.textContent=[(v.uses||[]).map(x=>t('use_'+x)).join(', '),(v.tags||[]).join(', '),v.hebrew_profile?t('hebrew_profile_'+v.hebrew_profile.toLowerCase()):'',v.recommended_profile].filter(Boolean).join(' \u00b7 ');
   const busy=v.job?.status==='running';running=running||busy;
   get.type='button';get.disabled=v.installed||busy;get.textContent=v.installed?t('pack_installed'):busy?t('pack_downloading')+' '+v.job.progress+'%':t('pack_download');
   get.onclick=async()=>{get.disabled=true;try{await api('/voice-packs/'+v.id,{});}catch(e){notice(e.message);}await loadPacks();};
   card.append(title,meta,note,uses,voiceFacts(v),get);
   if(engineReady[v.best_engine]===false){const warn=document.createElement('p'),link=document.createElement('a');warn.className='voice-warning';link.href='http://127.0.0.1:8892/';link.textContent=t('pack_engine_install');warn.append(t('pack_engine_missing')+' '+engineName(v.best_engine)+'. ',link);card.append(warn);}
   if(v.job?.status==='failed'){const bad=document.createElement('p');bad.className='voice-warning';bad.textContent=v.job.error;card.append(bad);}
   list.append(card);
  }
  if(running)setTimeout(loadPacks,1500);else if(loadPacks.running){await loadVoices();await loadVoiceDetails();}
  loadPacks.running=running;
 }catch(e){state.textContent=e.message;}
}
$('#voice-packs').addEventListener('toggle',()=>{if($('#voice-packs').open)loadPacks();});
let editingVoice=null,sampleRows=[],sampleBusy=false,voiceLimit=24;

function fillVoiceForm(v){$('#edit-name').value=v.name||catalog[v.label_key]||'';$('#edit-category').value=v.category||'general';$('#edit-language').value=v.language||'he';$('#edit-gender').value=voiceGender(v);$('#edit-tags').value=(v.tags||[]).join(', ');}
async function openVoiceEditor(v){
 editingVoice=v;fillVoiceForm(v);voiceEditor.querySelector('section').hidden=v.id==='general';$('#edit-language').disabled=v.id==='general';
 $('#voice-sample-state').textContent='';$('#voice-preview-state').textContent='';
 $('#voice-generated-preview').hidden=true;$('#voice-sample-files').value='';
 $('#voice-preview-text').value=t('sample_'+(v.language||'en'));
 $('#voice-samples').replaceChildren();voiceEditor.showModal();if(v.id==='general')return;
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
// Text written in one language is better than none in another.
const inLanguage=map=>map?.[uiLanguage]||map?.en||Object.values(map||{}).find(Boolean)||'';
const voiceKind=v=>voiceDetails[v.id]?.kind||(v.id==='general'?'engine':v.training_id||v.training_engine?'fine_tuned':'sample');
const voiceFilters=['library-language','library-gender','voice-category-filter','voice-kind-filter','voice-tag-filter'];
function fillFilter(id,rows){const select=$('#'+id),previous=select.value;select.replaceChildren(option('',t('all')),...rows.map(([value,label])=>option(value,label)));if(rows.some(r=>r[0]===previous))select.value=previous;}
function filteredVoices(){
 const [language,gender,category,kind,tag]=voiceFilters.map(id=>$('#'+id).value),query=$('#voice-search').value.trim().toLocaleLowerCase(),favorite=$('#favorite-only')?.checked;
 return voices.filter(v=>(language==='all'||v.language===language)&&(gender==='all'||voiceGender(v)===gender)&&(!category||v.category===category)&&(!kind||voiceKind(v)===kind)&&(!tag||(v.tags||[]).includes(tag))&&(!favorite||v.favorite)&&(!query||[voiceLabel(v),v.group,v.variation,variationName(v),...(v.tags||[])].join(' ').toLocaleLowerCase().includes(query)));
}
async function saveVoiceDetails(v,changes){await api('/voices/'+v.id+'/details',changes);await loadVoices();notice(t('saved'));}
// A question inside the page. A browser can silently block its own confirm window, and then a button seems dead.
function askPerson(words,action='confirm_yes',danger=false){return new Promise(done=>{
 const box=document.createElement('dialog'),text=document.createElement('p'),row=document.createElement('div'),yes=document.createElement('button'),no=document.createElement('button');
 box.className='ask-dialog';text.textContent=words;text.id='ask-words';box.setAttribute('aria-labelledby','ask-words');row.className='hub-actions';yes.type=no.type='button';yes.className=danger?'danger':'primary';yes.textContent=t(action);no.textContent=t('confirm_no');
 let answer=false;yes.onclick=()=>{answer=true;box.close();};no.onclick=()=>box.close();box.onclose=()=>{box.remove();done(answer);};row.append(yes,no);box.append(text,row);document.body.append(box);box.showModal();(danger?no:yes).focus();});}
const voiceToast=document.createElement('div');voiceToast.id='voice-toast';voiceToast.hidden=true;voiceToast.setAttribute('role','status');document.body.append(voiceToast);
let toastTimer;
function toast(words,action,run,stay=false){
 clearTimeout(toastTimer);const text=document.createElement('span');text.textContent=words;voiceToast.replaceChildren(text);voiceToast.hidden=false;
 if(action){const b=document.createElement('button');b.type='button';b.textContent=t(action);b.onclick=()=>{voiceToast.hidden=true;run();};voiceToast.append(b);}
 if(!stay)toastTimer=setTimeout(()=>voiceToast.hidden=true,12000);
}
// Saving can take seconds on a busy disk, so the page says at once what is happening.
const leaving=new Set();
async function deleteVoice(v){
 const name=voiceLabel(v);if(leaving.has(v.id)||!await askPerson(t('voice_delete_confirm').replace('{name}',name),'voice_delete',true))return;
 leaving.add(v.id);renderLibrary();toast(t('voice_deleting').replace('{name}',name),null,null,true);
 try{await api('/voices/'+v.id+'/archive',{});voices=voices.filter(x=>x.id!==v.id);toast(t('voice_deleted').replace('{name}',name),'voice_undo',()=>restoreVoice(v.id,name));}
 catch(e){toast(t('voice_delete_failed').replace('{name}',name)+' '+e.message);return;}
 finally{leaving.delete(v.id);renderLibrary();}
 await loadVoices();
}
async function restoreVoice(id,name){
 toast(t('voice_restoring').replace('{name}',name),null,null,true);
 try{await api('/voices/'+id+'/restore',{});await loadVoices();toast(t('voice_restored').replace('{name}',name));return true;}
 catch(e){toast(t('voice_restore_failed').replace('{name}',name)+' '+e.message);return false;}
}
async function openDeleted(){
 let rows;try{rows=await api('/deleted-voices');}catch(e){notice(e.message);return;}
 const box=document.createElement('dialog'),title=document.createElement('h2'),help=document.createElement('p'),list=document.createElement('div'),close=document.createElement('button');box.className='deleted-dialog';title.textContent=t('voices_deleted');close.type='button';close.textContent=t('word_close');close.onclick=()=>box.close();box.onclose=()=>box.remove();
 const words=()=>help.textContent=t(list.children.length?'voices_deleted_help':'voices_deleted_none');
 list.append(...rows.map(v=>{const row=document.createElement('div'),name=document.createElement('span'),back=document.createElement('button');row.className='deleted-row';voiceTitle(name,v);back.type='button';back.textContent=t('voice_restore');back.setAttribute('aria-label',t('voice_restore')+' '+voiceLabel(v));
  back.onclick=async()=>{back.disabled=true;if(await restoreVoice(v.id,voiceLabel(v))){row.remove();words();}else back.disabled=false;};row.append(name,back);return row;}));
 words();box.append(title,help,list,close);document.body.append(box);box.showModal();
}
function voiceMenu(v){
 const actions=document.createElement('details'),menu=document.createElement('summary');actions.className='voice-card-actions';menu.textContent='⋯';menu.title=t('shell_actions');menu.setAttribute('aria-label',t('shell_actions')+' '+voiceLabel(v));actions.append(menu);
 const item=(key,action)=>{const b=document.createElement('button');b.type='button';b.textContent=t(key);b.onclick=async()=>{actions.open=false;try{await action();}catch(e){notice(e.message);}};actions.append(b);};
 item('card_edit',()=>openVoiceEditor(v));
 if(v.id.startsWith('voice_'))item('sort_open',()=>sortVoice(v));
 const move=document.createElement('label'),words=document.createElement('span'),select=document.createElement('select');words.textContent=t('card_move');
 select.append(...[...$('#edit-category').options].map(o=>option(o.value,o.textContent)));select.value=v.category||'general';
 select.onchange=async()=>{try{await saveVoiceDetails(v,{category:select.value});}catch(e){notice(e.message);select.value=v.category||'general';}};move.append(words,select);actions.append(move);
 const place=document.createElement('label'),placeName=document.createElement('span'),folder=document.createElement('select');placeName.textContent=t('folder');folder.append(option('',t('folder_none')),...folderChoices(),option(' new',t('folder_new')));folder.value=v.group||'';
 folder.onchange=async()=>{if(folder.value===' new'){folder.value=v.group||'';actions.open=false;openFolder('',[v.id]);return;}try{await saveVoiceDetails(v,{group:folder.value});}catch(e){notice(e.message);folder.value=v.group||'';}};place.append(placeName,folder);actions.append(place);
 item('nav_processing',()=>{$('#processing-scope').value=v.id;$('#processing-scope').dispatchEvent(new Event('change'));showView('processing');});
 if(v.id.startsWith('voice_')){
  item('card_file',()=>{location.href='/voice-packs/file/'+v.id;});
  item('share_prepare',async()=>{if(!await askPerson(t('share_confirm').replace('{name}',voiceLabel(v))))return;const made=await api('/voice-packs/share/'+v.id,{permission:true});notice(t('share_ready')+' '+made.folder);});
 }
 if(v.id==='general'){const kept=document.createElement('p');kept.textContent=t('card_base_kept');actions.append(kept);}
 else item('voice_delete',()=>deleteVoice(v));
 return actions;
}
function voiceCard(v){
 const card=document.createElement('article'),title=document.createElement('h3'),meta=document.createElement('p'),chosen=v.id===$('#voice').value;card.dataset.voice=v.id;if(leaving.has(v.id)){card.classList.add('leaving');card.setAttribute('aria-busy','true');card.inert=true;}card.classList.toggle('chosen',chosen);
 const button=(text,label,action)=>{const b=document.createElement('button');b.type='button';b.textContent=text;if(label){b.title=label;b.setAttribute('aria-label',label+' '+voiceLabel(v));}b.onclick=action;return b;};
 const star=button(v.favorite?'★':'☆',t('favorite'),async()=>{try{await api('/voice-designer/favorites/'+v.id,{favorite:!v.favorite});await loadVoices();}catch(e){notice(e.message);}});star.setAttribute('aria-pressed',String(!!v.favorite));
 const play=button('▶',t('live_play'),()=>playVoice(v));play.className='voice-play';
 voiceTitle(title,v);if(v.variation){const what=document.createElement('strong');what.className='voice-variation';what.textContent=variationName(v);title.prepend(what);}meta.textContent=[t(v.language||'all_languages'),t('gender_'+voiceGender(v)),catalog['ui.voice.'+v.category]].filter(Boolean).join(' \u00b7 ');
 const line=document.createElement('p'),words=inLanguage(v.tagline);line.className='voice-line';line.textContent=words;line.title=inLanguage(v.description);
 const choose=button(t(chosen?'shell_chosen':'choose_voice'),'',()=>{$('#create').elements.namedItem('language').value=v.language||'he';$('#create-gender').value='all';renderVoices();$('#voice').value=v.id;previewVoice();showView('studio');});
 const tags=document.createElement('div'),kind=document.createElement('span'),facts=voiceDetails[v.id];tags.className='voice-tags';kind.className='voice-kind '+voiceKind(v);kind.textContent=t('kind_'+voiceKind(v));
 kind.title=[t('kind_'+voiceKind(v)+'_help'),facts?.best_engine?engineName(facts.best_engine):''].filter(Boolean).join(' ');tags.append(kind);
 for(const tag of v.tags||[]){const chip=button(tag,t('voice_tag'),()=>{$('#voice-tag-filter').value=tag;renderLibrary();});chip.className='voice-tag';tags.append(chip);}
 card.append(star,title,meta,play,choose);if(words)card.append(line);card.append(tags,voiceMenu(v));return card;
}
// Folders: one person, several variations. Only names are kept; voice files never move.
let openedFolder='';
// A folder inside another one is a path: "Mike/Expressive". Every level of the path is a folder.
const levels=g=>g.split('/').map((_,i,all)=>all.slice(0,i+1).join('/'));
const folderNames=()=>[...new Set(voices.filter(v=>v.group).flatMap(v=>levels(v.group)))].sort((a,b)=>a.localeCompare(b));
const within=(group,folder)=>!folder||group===folder||(group||'').startsWith(folder+'/');
const folderLeaf=g=>g.split('/').pop(),folderParent=g=>g.split('/').slice(0,-1).join('/'),folderPath=g=>g.split('/').join(' / ');
// Folders as choices, moved in by their level. \u2003 is a wide space, which a list keeps.
const folderChoices=(skip='')=>folderNames().filter(g=>!skip||!within(g,skip)).map(g=>option(g,'\u2003'.repeat(g.split('/').length-1)+folderLeaf(g)));
const folderBar=document.createElement('div');folderBar.id='folder-bar';$('#voice-cards').before(folderBar);
const folderDialog=document.createElement('dialog');folderDialog.id='folder-dialog';
folderDialog.innerHTML='<form method="dialog"><h2 data-t="folder_edit"></h2><p data-t="folder_help"></p><label><span data-t="folder_name"></span><input id="folder-name" maxlength="60" required></label><label><span data-t="folder_parent"></span><select id="folder-parent"></select></label><label><span data-t="voice_search"></span><input id="folder-search" type="search"></label><div id="folder-voices"></div><p id="folder-state" role="status"></p><div class="hub-actions"><button type="submit" class="primary" data-t="sort_save"></button><button type="button" id="folder-cancel" data-t="word_close"></button><button type="button" id="folder-move" data-t="folder_move"></button><button type="button" id="folder-delete" data-t="folder_delete"></button></div></form>';
document.body.append(folderDialog);
let editedFolder='';
function openFolder(name,extra=[],inside=''){
 editedFolder=name;$('#folder-name').value=name?folderLeaf(name):'';$('#folder-parent').replaceChildren(option('',t('folder_top')),...folderChoices(name));$('#folder-parent').value=name?folderParent(name):inside;$('#folder-move').hidden=!name;$('#folder-search').value='';$('#folder-state').textContent='';$('#folder-delete').hidden=!name;folderDialog.querySelector('h2').textContent=t(name?'folder_edit':'folder_new');
 const mine=v=>!!name&&v.group===name||extra.includes(v.id);
 $('#folder-voices').replaceChildren(...[...voices].sort((a,b)=>mine(b)-mine(a)).map(v=>{
  const row=document.createElement('div'),label=document.createElement('label'),check=document.createElement('input'),title=document.createElement('span'),what=document.createElement('input');row.className='folder-row';row.dataset.words=[voiceLabel(v),v.group,v.variation].join(' ').toLocaleLowerCase();
  check.type='checkbox';check.value=v.id;check.checked=mine(v);voiceTitle(title,v);if(v.group&&v.group!==name){const now=document.createElement('small');now.textContent=' 📁 '+folderPath(v.group);title.append(now);}
  what.maxLength=40;what.value=v.variation||'';what.placeholder=t('variation');what.setAttribute('aria-label',t('variation')+' '+voiceLabel(v));what.hidden=!check.checked;check.onchange=()=>what.hidden=!check.checked;label.append(check,title);row.append(label,what);return row;}));
 folderDialog.showModal();
}
$('#folder-search').oninput=()=>{const q=$('#folder-search').value.trim().toLocaleLowerCase();for(const row of folderDialog.querySelectorAll('.folder-row'))row.hidden=!!q&&!row.dataset.words.includes(q);};
$('#folder-search').onkeydown=e=>{if(e.key==='Enter')e.preventDefault();};
$('#folder-cancel').onclick=()=>folderDialog.close();
folderDialog.querySelector('form').onsubmit=async e=>{
 e.preventDefault();const name=[$('#folder-parent').value,$('#folder-name').value.trim()].filter(Boolean).join('/'),rows=[...folderDialog.querySelectorAll('.folder-row')].filter(r=>r.querySelector('[type=checkbox]').checked).map(r=>({id:r.querySelector('[type=checkbox]').value,variation:r.querySelector('input:not([type=checkbox])').value.trim()}));
 if(!rows.length&&!voices.some(v=>editedFolder&&v.group!==editedFolder&&within(v.group,editedFolder))){$('#folder-state').textContent=t('folder_pick');return;}
 try{const made=await api('/voice-folders',{name,previous:editedFolder,voices:rows});openedFolder=made.name;folderDialog.close();await loadVoices();notice(t('saved'));}catch(err){$('#folder-state').textContent=err.message;}
};
$('#folder-delete').onclick=async()=>{if(!await askPerson(t('folder_delete_confirm').replace('{name}',folderPath(editedFolder))))return;try{await api('/voice-folders/remove',{name:editedFolder});openedFolder=folderParent(editedFolder);folderDialog.close();await loadVoices();notice(t('saved'));}catch(e){$('#folder-state').textContent=e.message;}};
$('#folder-move').onclick=()=>{folderDialog.close();openMove(editedFolder);};
// Move a whole folder, or only what is in it, into any folder or back to the top level.
function openMove(source){
 const box=document.createElement('dialog'),form=document.createElement('form'),title=document.createElement('h2'),what=document.createElement('fieldset'),place=document.createElement('label'),placeName=document.createElement('span'),target=document.createElement('select'),fresh=document.createElement('label'),freshName=document.createElement('span'),sub=document.createElement('input'),result=document.createElement('p'),state=document.createElement('p'),row=document.createElement('div'),go=document.createElement('button'),no=document.createElement('button');
 box.className='move-dialog';form.method='dialog';title.textContent=t('folder_move_title').replace('{name}',folderPath(source));const legend=document.createElement('legend');legend.textContent=t('folder_move_what');what.append(legend);
 for(const [value,key] of [['folder','folder_move_whole'],['contents','folder_move_contents']]){const l=document.createElement('label'),r=document.createElement('input'),s=document.createElement('span');r.type='radio';r.name='what';r.value=value;r.checked=value==='folder';s.textContent=t(key);l.append(r,s);what.append(l);}
 placeName.textContent=t('folder_move_to');place.append(placeName,target);freshName.textContent=t('folder_move_new');sub.maxLength=60;fresh.append(freshName,sub);result.className='move-result';state.setAttribute('role','status');row.className='hub-actions';go.type='submit';go.className='primary';go.textContent=t('folder_move_go');no.type='button';no.textContent=t('confirm_no');no.onclick=()=>box.close();row.append(go,no);
 const contents=()=>form.elements.what.value==='contents',into=()=>[target.value,...sub.value.split('/').map(x=>x.trim())].filter(Boolean).join('/');
 const count=voices.filter(v=>v.group&&within(v.group,source)).length;
 const show=()=>{const end=contents()?into():[into(),folderLeaf(source)].filter(Boolean).join('/');go.disabled=end===source;result.textContent=end===source?t('folder_move_same'):t(end?'folder_move_result':'folder_move_result_top').replace('{count}',count).replace('{name}',folderPath(end));};
 // Only the contents can go into a subfolder of the same folder.
 const fill=()=>{const was=target.value;target.replaceChildren(option('',t('folder_top')),...folderChoices(contents()?'':source));if([...target.options].some(o=>o.value===was))target.value=was;show();};
 what.onchange=fill;target.onchange=show;sub.oninput=show;
 form.onsubmit=async e=>{e.preventDefault();go.disabled=true;state.textContent=t('folder_moving');
  try{const made=await api('/voice-folders/move',{source,target:into(),contents:contents()});box.close();openedFolder=openedFolder?made.name:'';await loadVoices();
   toast(t('folder_moved').replace('{name}',folderPath(source)),'folder_undo',async()=>{try{await api('/voice-folders/undo',{undo:made.undo});openedFolder='';await loadVoices();toast(t('folder_undone'));}catch(err){toast(err.message);}});}
  catch(err){state.textContent=err.message;go.disabled=false;}};
 box.onclose=()=>box.remove();form.append(title,what,place,fresh,result,state,row);box.append(form);document.body.append(box);fill();box.showModal();
}
function folderCard(name,rows){
 const card=document.createElement('article'),icon=document.createElement('span'),title=document.createElement('h3'),meta=document.createElement('p'),tags=document.createElement('div'),open=document.createElement('button'),edit=document.createElement('button');card.className='voice-folder';card.dataset.folder=name;
 icon.className='folder-icon';icon.textContent='📁';icon.setAttribute('aria-hidden','true');title.textContent=folderLeaf(name);const subs=new Set(rows.filter(v=>v.group!==name).map(v=>v.group.slice(name.length+1).split('/')[0]));meta.textContent=[t('folder_count').replace('{count}',rows.length),...(subs.size?[t('folder_subs').replace('{count}',subs.size)]:[]),[...new Set(rows.map(v=>v.language).filter(Boolean))].map(t).join(', ')].join(' \u00b7 ');
 const enter=()=>{openedFolder=name;voiceLimit=24;renderLibrary();folderBar.scrollIntoView({block:'nearest'});};
 open.type='button';open.textContent=t('folder_open');open.setAttribute('aria-label',t('folder_open')+' '+name);open.onclick=enter;edit.type='button';edit.className='folder-edit';edit.textContent='✎';edit.title=t('folder_edit');edit.setAttribute('aria-label',t('folder_edit')+' '+name);edit.onclick=()=>openFolder(name);
 tags.className='voice-tags';const names=[...[...subs].map(x=>'📁 '+x),...new Set(rows.filter(v=>v.group===name).map(variationName).filter(Boolean))];for(const x of names.slice(0,5)){const chip=document.createElement('span');chip.className='folder-chip';chip.textContent=x;tags.append(chip);}if(names.length>5){const more=document.createElement('span');more.className='folder-chip';more.textContent='+'+(names.length-5);tags.append(more);}
 card.append(edit,icon,title,meta,open);if(names.length)card.append(tags);return card;
}
function paintFolderBar(all){
 folderBar.replaceChildren();const button=(key,action,cls)=>{const b=document.createElement('button');b.type='button';b.textContent=t(key);if(cls)b.className=cls;b.onclick=action;folderBar.append(b);};
 if(!openedFolder){button('folder_new',()=>openFolder(''));button('voices_deleted',openDeleted);return;}
 const trail=document.createElement('nav');trail.setAttribute('aria-label',t('folder'));const step=(words,to)=>{const b=document.createElement('button');b.type='button';b.textContent=words;b.onclick=()=>{openedFolder=to;voiceLimit=24;renderLibrary();};trail.append(b,Object.assign(document.createElement('span'),{textContent:'/'}));};
 step(t('folder_back'),'');for(const g of levels(openedFolder).slice(0,-1))step(folderLeaf(g),g);const title=document.createElement('h2');title.textContent='📁 '+folderLeaf(openedFolder);trail.append(title);folderBar.append(trail);
 button('folder_new_inside',()=>openFolder('',[],openedFolder));button('folder_move',()=>openMove(openedFolder));button('folder_edit',()=>openFolder(openedFolder));
}
globalThis.paintLibrary=function(){
 while(openedFolder&&!voices.some(v=>within(v.group,openedFolder)))openedFolder=folderParent(openedFolder);
 fillFilter('voice-category-filter',[...new Set(voices.map(v=>v.category))].filter(Boolean).map(c=>[c,catalog['ui.voice.'+c]||c]));
 fillFilter('voice-kind-filter',['fine_tuned','sample','engine'].map(k=>[k,t('kind_'+k)]));
 fillFilter('voice-tag-filter',[...new Set(voices.flatMap(v=>v.tags||[]))].sort((a,b)=>a.localeCompare(b)).map(x=>[x,x]));
 const found=filteredVoices(),rows=openedFolder?found.filter(v=>within(v.group,openedFolder)):found,cards=$('#voice-cards'),seen=new Set();paintFolderBar();
 const items=[],depth=openedFolder?openedFolder.split('/').length:0;
 for(const v of rows){if(!v.group||v.group===openedFolder)continue;const g=levels(v.group)[depth];if(!seen.has(g)){seen.add(g);items.push(()=>folderCard(g,rows.filter(x=>within(x.group,g))));}}
 for(const v of rows)if((v.group||'')===openedFolder)items.push(()=>voiceCard(v));
 cards.replaceChildren(...items.slice(0,voiceLimit).map(make=>make()));markPlaying();
 $('#library-count').textContent=t('library_count').replace('{count}',rows.length);
 if(!rows.length){const empty=document.createElement('p');empty.textContent=t('no_voices');cards.append(empty);}
 if(items.length>voiceLimit){const more=document.createElement('button');more.type='button';more.className='show-more';more.textContent=t('shell_more');more.onclick=()=>{voiceLimit+=24;renderLibrary();};cards.append(more);}
 document.dispatchEvent(new Event('ember-voices'));
 if(voices.length&&!detailsLoaded&&!detailsAsked){detailsAsked=true;loadVoiceDetails().catch(()=>{});}
};
for(const id of voiceFilters)$('#'+id).onchange=()=>renderLibrary();
$('#voice-search').oninput=()=>renderLibrary();
// One open menu at a time; a click elsewhere or Escape closes it.
document.addEventListener('click',e=>{for(const open of document.querySelectorAll('.voice-card-actions[open]'))if(!open.contains(e.target))open.open=false;});
document.addEventListener('keydown',e=>{if(e.key==='Escape')for(const open of document.querySelectorAll('.voice-card-actions[open]')){open.open=false;open.querySelector('summary').focus();}});
const editTags=document.createElement('label');editTags.innerHTML='<span data-t="voice_tags"></span><input id="edit-tags" maxlength="400"><small data-t="voice_tags_help"></small>';$('#edit button').before(editTags);
const splitTags=text=>text.split(/[,،\n]/).map(x=>x.trim()).filter(Boolean);
$('#edit').onsubmit=async e=>{
 e.preventDefault();const id=editingVoice?.id;if(!id)return;
 const now=editingVoice,changes={};
 for(const [key,value,before] of [['name',$('#edit-name').value.trim(),now.name||catalog[now.label_key]||''],['category',$('#edit-category').value,now.category||'general'],['language',$('#edit-language').value,now.language||'he'],['gender',$('#edit-gender').value,voiceGender(now)]])if(value!==before)changes[key]=value;
 const tags=splitTags($('#edit-tags').value);if(tags.join()!==(now.tags||[]).join())changes.tags=tags;
 try{if(Object.keys(changes).length){await api('/voices/'+id+'/details',changes);await loadVoices();}editingVoice=voices.find(v=>v.id===id);fillVoiceForm(editingVoice);notice(t('saved'));}catch(err){notice(err.message);}
};
$('#voice-samples-save').onclick=async()=>{
 if(sampleBusy||!editingVoice)return;
 const id=editingVoice.id,keep=[...$('#voice-samples').querySelectorAll('input:checked')].map(i=>i.dataset.sample),files=[...$('#voice-sample-files').files];
 if(!keep.length&&!files.length){notice(t('samples_keep_one'));return;}
 if(keep.length+files.length>20){notice(t('reference_count'));return;}
 if(keep.length<sampleRows.length&&!await askPerson(t('samples_remove_confirm')))return;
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
   if(body.action==='delete'&&!await askPerson(t('profile_delete_confirm').replace('{name}',p.name)))return;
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
