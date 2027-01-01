let uiLanguage=(document.cookie.match(/(?:^|; )ember_language=(en|ru|he)/)||[])[1]||'en';
let labels={},busy=false;const el=id=>document.getElementById(id),selection=new Set(['voice_service','video_gateway']);
const node=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
async function api(path,body){const r=await fetch(path,body===undefined?{headers:{'X-Ember-Language':uiLanguage}}:{method:'POST',headers:{'Content-Type':'application/json','X-Ember-Request':'1','X-Ember-Language':uiLanguage},body:JSON.stringify(body)});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:labels.invalid);return d;}
async function act(path,body){if(busy)return;busy=true;el('message').textContent=labels.hub_working;try{const result=await api(path,body);el('message').textContent=result.results?Object.entries(result.results).map(([k,v])=>labels[k]+' · '+labels['hub_'+v]).join('\n'):labels.hub_done;}catch(e){el('message').textContent=e.message;}finally{busy=false;await refresh();}}
function serviceRow(name,state){
 let row=el('svc-'+name),pick=el('pick-'+name);
 if(!row){
  row=node('div');row.id='svc-'+name;row.className='service-row';row.append(node('span'),node('em'),node('button'));el('services').append(row);
  pick=node('label');pick.id='pick-'+name;const check=node('input');check.type='checkbox';check.checked=selection.has(name);
  check.onchange=()=>check.checked?selection.add(name):selection.delete(name);pick.append(check,node('span'));el('service-picks').append(pick);
 }
 const [caption,pill,button]=row.children;caption.textContent=labels[name];
 pill.textContent=labels[!state.installed?'hub_not_installed':state.running?'running':'stopped'];pill.className='state '+(!state.installed?'off':state.running?'on':'stopped');
 button.hidden=!state.installed;button.disabled=busy;button.textContent=labels[state.running?'stop':'start'];button.onclick=()=>act('/service/'+name+'/'+(state.running?'stop':'start'),{});
  pick.hidden=!state.installed;pick.lastChild.textContent=labels[name];if(!state.installed)el('install-help').hidden=false;
}
// The first screen answers three questions: is it on, is an assistant connected, is it up to date.
function dashboard(s){
 const core=['voice_service','video_gateway'],up=core.filter(k=>s.services[k]?.running),state=up.length===core.length?'on':up.length?'part':'off';
 el('power').dataset.state=state;el('power-title').textContent=labels['shell_power_'+state];el('power-note').textContent=state==='part'?labels.shell_power_missing+' '+core.filter(k=>!s.services[k]?.running).map(k=>labels[k]).join(', '):labels['shell_power_'+state+'_note'];
 const ready=core.filter(k=>s.services[k]?.installed!==false&&s.services[k]);if(state==='off'&&ready.length<core.length)el('power-note').textContent=ready.length?labels.shell_power_some.replace('{names}',ready.map(k=>labels[k]).join(', ')):labels.shell_power_none;
 el('start-all').hidden=state==='on';el('start-all').disabled=busy||!ready.length;el('open-studio').hidden=!s.services.voice_service?.running;el('open-studio').className='button'+(state==='on'?' primary':'');
 const chat=s.services.video_gateway||{};el('tile-chat').className='state '+(!chat.installed?'off':chat.running?'on':'stopped');el('tile-chat').textContent=labels[!chat.installed?'hub_not_installed':chat.running?'running':'stopped'];
 chatRunning=chat.running;chatInstalled=chat.installed!==false;chatNote();
 el('tile-tools').replaceChildren(...['voice_service','text_image_service','image_video_service'].filter(k=>s.services[k]).map(k=>{const v=s.services[k],li=node('li'),pill=node('em',labels[!v.installed?'hub_not_installed':v.running?'running':'stopped']);pill.className='state '+(!v.installed?'off':v.running?'on':'stopped');li.append(node('span',labels['shell_tool_'+k]),pill);return li;}));
}
async function refresh(){try{const s=await api('/status');labels=s.labels;document.title=labels.hub_title;document.documentElement.lang=uiLanguage;document.documentElement.dir=uiLanguage==='he'?'rtl':'ltr';el('ui-language').value=uiLanguage;document.querySelectorAll('[data-t]').forEach(e=>e.textContent=labels[e.dataset.t]??window.emberShell?.text(e.dataset.t)??'');el('url').textContent=s.url;el('install-root').textContent=s.install_root+' | '+s.version;renderUpdates(s.update);window.emberShell?.update(s.update);
for(const [name,state] of Object.entries(s.services))serviceRow(name,state);
dashboard(s);
el('pending').replaceChildren();el('pending').hidden=!s.pending.length;if(s.pending.length)el('pending').append(node('h2',labels.shell_ask_title));for(const request of s.pending){const row=node('p',(request.client_name||labels.client)+' · '+(request.redirect_uri||'')+' ');for(const allow of [true,false]){const b=node('button',labels[allow?'approve':'deny']);b.onclick=()=>{const code=allow?window.prompt(labels.pairing_prompt):'';if(allow&&!code)return;act('/approve/'+request.id,{allow,code});};row.append(b);}el('pending').append(row);}}catch(e){el('message').textContent=e.message;}}
el('start-all').onclick=()=>act('/start-selected',{services:[...el('services').children].filter(r=>!r.querySelector('button').hidden).map(r=>r.id.slice(4))});
el('start-selected').onclick=()=>{if(!selection.size){el('message').textContent=labels.hub_choose;return;}act('/start-selected',{services:[...selection]});};
let lastDiagnostics=null,updateBusy=false;
function l(key){return labels['hub_'+key]||key;}
function renderUpdates(u){if(!u)return;const summary=el('update-summary');summary.replaceChildren();summary.append(node('p',l('update_installed')+': '+(u.installed||'')));summary.append(node('p',l('update_available')+': '+(u.version||l('update_unknown'))));summary.append(node('p',l('update_state_'+u.status)+(u.error?' '+l('update_error_'+u.error):'')));const releaseNotes=typeof u.notes==='object'&&u.notes!==null?(u.notes[uiLanguage]||u.notes.en||''):u.notes;
const fresh=(typeof u.notes==='object'&&u.notes?.features)||[],shown=[u.version,labels.whats_new_title,fresh.length,releaseNotes].join('|'),box=el('update-notes');
if((releaseNotes||fresh.length)&&box.dataset.shown!==shown){
 box.dataset.shown=shown;box.replaceChildren();
 if(fresh.length){const title=node('h3',labels.whats_new_title+' '),version=document.createElement('bdi');version.textContent=u.version||'';title.append(version);const grid=node('div');grid.className='new-features';
  for(const f of fresh){const card=node('article'),kind=node('span',labels['whats_new_'+f.kind]);kind.className='kind '+f.kind;
   if(f.picture){const img=document.createElement('img');img.src='/updates/picture/'+encodeURIComponent(f.id);img.alt=f.title[uiLanguage];img.width=1280;img.height=720;img.onerror=()=>img.remove();card.append(img);}
   card.append(kind,node('h4',f.title[uiLanguage]),node('p',f.text[uiLanguage]));grid.append(card);}
  box.append(title,grid);}
 if(releaseNotes){const details=node('details'),title=node('summary',l('update_changes')),notes=node('p',releaseNotes);notes.className='release-text';details.append(title,notes);details.open=!fresh.length;box.append(details);}
}
if(u.retry_at)summary.append(node('p',l('update_retry_at')+': '+new Date(u.retry_at*1000).toLocaleString(({en:'en-GB',ru:'ru-RU',he:'he-IL'})[uiLanguage])));

if(u.status==='downloading'){
 const bar=node('progress');
 if(u.size){bar.max=u.size;bar.value=u.received||0;}
 summary.append(bar,node('span',' '+((u.received||0)/1048576).toFixed(1)+' MiB'));
}
const next=u.status==='staged'?'install-update':u.available?'stage-update':'check-updates';for(const id of ['check-updates','stage-update','install-update']){el(id).className=id===next?'primary':'';el(id).hidden=id==='stage-update'?!u.available&&u.status!=='downloading':id==='install-update'&&u.status!=='staged';}
el('stage-update').disabled=u.status==='downloading'||!u.available||updateBusy;el('install-update').disabled=u.status!=='staged'||updateBusy;el('check-updates').disabled=updateBusy;}
async function updateAction(action){if(updateBusy)return;updateBusy=true;el('update-summary').textContent=l('working');const timer=action==='stage'?setInterval(()=>api('/update-status').then(u=>{if(updateBusy&&u.status==='downloading')renderUpdates(u);}).catch(()=>{}),600):null;
try{const result=await api('/update-'+action,{});renderUpdates(result);}catch(error){el('update-summary').textContent=error.message;}finally{clearInterval(timer);updateBusy=false;await refresh();await renderInventory();}}
async function renderInventory(){
 try{
  const data=await api('/update-inventory'),target=el('update-inventory');
  target.replaceChildren();
  const items=Object.entries(data.items||{});
  if(!items.length)return;
  // The list matters only when something is wrong, so problems are shown and the rest stays folded.
  const box=node('details'),bad=items.filter(([,e])=>['missing','failed'].includes(e.outcome||e.status)),voices=items.filter(([name])=>name.startsWith('voice-ref-'));
  const line=([name,entry])=>node('li',(labels['hub_component_'+name.replaceAll('-','_')]||name)+' · '+l(entry.outcome?'update_outcome_'+entry.outcome:'update_item_'+entry.status));
  const ul=node('ul');ul.append(...items.filter(i=>!voices.includes(i)||bad.includes(i)).map(line));
  if(voices.length)ul.append(node('li',labels.shell_sample_voices+' · '+voices.length));
  box.append(node('summary',l('update_inventory_title')+' ('+(items.length-bad.length)+' / '+items.length+')'),ul);box.open=bad.length>0;target.append(box);return;

 }catch(error){el('update-inventory').textContent=error.message;}
}
function renderDiagnostics(data){lastDiagnostics=data;el('copy-diagnostics').hidden=false;const parent=el('diagnostics');parent.replaceChildren();parent.append(node('p',l('connection_summary')+': '+l('summary_'+data.summary)));parent.append(node('p',l('checked_at')+': '+(data.checked_at||'')));for(const [name,row] of Object.entries(data.steps||{})){const part=node('div');part.className='service-row';const state=node('strong',l('state_'+row.state));state.className=row.state==='ok'?'good':'bad';part.append(node('span',l('diag_'+name)+' : '),state);if(row.http)part.append(node('span',' HTTP '+row.http));if(row.reason)part.append(node('p',l('reason_'+row.reason)));if(row.action)part.append(node('p',l('action_'+row.action)));parent.append(part);}}
el('diagnose').onclick=async()=>{if(el('diagnose').disabled)return;el('diagnose').disabled=true;try{el('diagnostics').textContent=labels.hub_working;const data=await api('/connection-diagnostics');renderDiagnostics(data);}catch(error){el('diagnostics').textContent=error.message;}finally{el('diagnose').disabled=false;}};
el('copy-diagnostics').onclick=async()=>{if(!lastDiagnostics)return;const clean=JSON.stringify(lastDiagnostics,null,2);if(navigator.clipboard && navigator.clipboard.writeText)try{await navigator.clipboard.writeText(clean);}catch(error){el('message').textContent=error.message;}};
el('check-updates').onclick=()=>updateAction('check');
el('stage-update').onclick=()=>updateAction('stage');
el('install-update').onclick=()=>{if(!window.confirm(l('update_confirm')))return;updateAction('install');};
el('ui-language').onchange=async e=>{uiLanguage=e.target.value;document.cookie='ember_language='+uiLanguage+';path=/;max-age=31536000;SameSite=Strict';await refresh();await renderMcp();await loadFolders();await renderInventory();};
let chatRunning=false,chatPublic=false;
let chatInstalled=true;
function chatNote(){el('https-note').hidden=chatPublic;el('url-line').hidden=!chatPublic;el('tile-chat-note').textContent=labels[!chatInstalled?'shell_install_note':!chatRunning?'shell_tile_chat_off':chatPublic?'shell_tile_chat_on':'shell_tile_chat_local'];}
async function renderMcp(){
 try{
  const data=await api('/mcp-configuration');
  el('url').textContent=data.url;chatPublic=!!data.public_configured;chatNote();
  el('mcp-pill').className='state '+(!data.installed?'off':data.running?'on':'stopped');el('mcp-pill').textContent=labels[!data.installed?'hub_not_installed':data.running?'running':'stopped'];
  el('mcp-config-state').textContent=l(!data.installed?'mcp_missing':!data.running?'mcp_stopped':data.public_configured?'mcp_ready':'mcp_local_ready');
  if(document.activeElement!==el('mcp-origin'))el('mcp-origin').value=data.public_origin||'';
 }catch(error){el('mcp-config-state').textContent=error.message;}
}
for(const [button,source] of [['copy-url','url'],['copy-local','local-url']])el(button).onclick=async()=>{try{await navigator.clipboard.writeText(el(source).textContent);el(button).textContent=labels.shell_copied;}catch(error){el('mcp-config-state').textContent=error.message;}};
el('save-mcp-origin').onclick=async()=>{
 try{await api('/mcp-origin',{origin:el('mcp-origin').value});await renderMcp();}
 catch(error){el('mcp-config-state').textContent=error.message;}
};

let libraryBusy=false;const openFolders=new Set();
function folderState(row){
 if(row.state==='missing_folder')return [labels.library_state_gone,false];
 if(row.total)return [labels.library_count_engines+' '+row.count+' / '+row.total,row.count>0];
 if('count' in row)return [labels['library_count_'+row.kind]+' '+row.count,true];
 if(!row.complete)return [labels.library_state_missing,false];
 return [labels['library_source_'+row.source]+(row.program?'':' · '+labels.library_program_missing),row.program];
}
function folderRow(row){
 const box=node('details');box.className='folder-row';box.dataset.kind=row.kind;box.open=openFolders.has(row.kind);box.ontoggle=()=>box.open?openFolders.add(row.kind):openFolders.delete(row.kind);
 const title=node('h3',labels['library_kind_'+row.kind.replaceAll('-','_')]);
 const [text,good]=folderState(row),state=node('p',text);state.className=good?'good':'bad';
 const line=node('div');line.className='folder-line';
 const input=node('input');input.type='text';input.dir='ltr';input.value=row.selected;input.placeholder=row.default||row.path||'';input.setAttribute('aria-label',title.textContent);input.autocomplete='off';input.spellcheck=false;
 const message=node('p');message.setAttribute('role','status');
 const save=async path=>{
  if(libraryBusy)return;libraryBusy=true;message.className='';message.textContent=labels.hub_working;
  try{renderFolders(await api('/library-folders',{kind:row.kind,path}));}
  catch(error){message.className='bad';message.textContent=error.message;}
  finally{libraryBusy=false;}
 };
 const browse=node('button',labels.library_browse),apply=node('button',labels.library_save),reset=node('button',labels.library_reset);
 browse.onclick=async()=>{const path=await pickFolder(input.value,message);if(path){input.value=path;await save(path);}};
 apply.onclick=()=>save(input.value);
 input.onkeydown=e=>{if(e.key==='Enter')save(input.value);};
 reset.onclick=()=>save('');reset.disabled=!row.selected;
 // Settings are copied once; there is no folder to go back to.
 if(row.kind==='settings'){apply.textContent=labels.library_settings_import;reset.hidden=true;}
 line.append(input,browse,apply,reset);
 const head=node('summary');head.append(title,state);box.append(head,line);
 if(row.path){const where=node('p',labels.library_using+' '),code=node('code',row.path);where.append(code);box.append(where);}
 if(row.missing&&row.missing.length){const lack=node('p',labels.library_missing_files+' '),code=node('code',row.missing.join(', '));lack.append(code);box.append(lack);}
 const details=node('details'),tree=node('pre',row.layout);tree.dir='ltr';
 details.append(node('summary',labels.library_layout),tree);
 const note=labels['library_layout_'+row.kind.replaceAll('-','_')];if(note)details.append(node('p',note));
 box.append(details,message);
 return box;
}
async function pickFolder(path,message){
 message.className='';message.textContent=labels.library_browse_wait;
 try{const data=await api('/library-folders/browse',{kind:'',path});message.textContent='';return data.path;}
 catch(error){message.className='bad';message.textContent=error.message;return '';}
}
function renderFolders(data){
 el('library-main').replaceChildren(...data.folders.map(folderRow));
 el('library-engines').replaceChildren(...data.engines.map(folderRow));
 const ready=data.engines.filter(r=>r.complete).length;el('engine-count').textContent=ready+' / '+data.engines.length;el('engine-count').className='state '+(ready===data.engines.length?'on':'stopped');
}
async function loadFolders(){try{renderFolders(await api('/library-folders'));}catch(error){el('library-main').textContent=error.message;}}
function confirmFolders(target,found){
 return new Promise(done=>{
  const list=node('ul');for(const [kind,place] of Object.entries(found)){const li=node('li',labels['library_kind_'+kind.replaceAll('-','_')]+': ');li.append(node('code',place));list.append(li);}
  const yes=node('button',labels.shell_use_found),no=node('button',labels.shell_cancel),line=node('div');yes.className='primary';line.className='hub-actions';line.append(yes,no);
  yes.onclick=()=>{yes.disabled=no.disabled=true;done(true);};no.onclick=()=>done(false);
  target.className='found';target.replaceChildren(node('p',labels.shell_found_check),list,line);yes.focus();
 });
}
async function findFolders(path){
 const target=el('library-found');if(libraryBusy)return;libraryBusy=true;target.className='';target.textContent=labels.library_searching;
 const buttons=[el('library-parent-browse'),el('library-detect'),el('library-computer')];buttons.forEach(b=>b.disabled=true);
 try{
  const found=await api('/library-folders/detect',{kind:'',path});let data;
  if(!await confirmFolders(target,found)){target.replaceChildren();return;}
  for(const [kind,place] of Object.entries(found))data=await api('/library-folders',{kind,path:place});
  renderFolders(data);target.replaceChildren();
  const title=node('p',labels.library_found);title.className='good';target.append(title);
  for(const [kind,place] of Object.entries(found)){
   const row=[...data.folders,...data.engines].find(r=>r.kind===kind),p=node('p',labels['library_kind_'+kind.replaceAll('-','_')]+': ');
   p.append(node('code',place),node('span',' · '+folderState(row)[0]));target.append(p);
  }
  const lack=data.engines.filter(r=>!r.complete);
  if(lack.length)target.append(node('p',labels.library_not_found+' '+lack.map(r=>labels['library_kind_'+r.kind.replaceAll('-','_')]).join(', ')));
 }catch(error){target.className='bad';target.textContent=error.message;await loadFolders();}
 finally{libraryBusy=false;buttons.forEach(b=>b.disabled=false);}
}
el('library-parent-browse').onclick=async()=>{const path=await pickFolder(el('library-parent').value,el('library-found'));if(path){el('library-parent').value=path;await findFolders(path);}};
el('library-detect').onclick=()=>{const path=el('library-parent').value.trim();if(path)findFolders(path);else el('library-parent').focus();};
el('library-parent').onkeydown=e=>{if(e.key==='Enter')el('library-detect').click();};
el('library-computer').onclick=()=>findFolders('');

const hubTabs=window.emberShell?.tabs(document.querySelector('main'),'hub',[['shell_hub_home',[el('hub-state')]],['shell_hub_connect',[el('hub-connect')]],['shell_hub_folders',[el('hub-folders')]],['shell_hub_updates',[el('hub-updates')]]],el('hub-state'));
for(const b of document.querySelectorAll('[data-open]'))b.onclick=()=>hubTabs?.show(b.dataset.open);
// The update notice on every page leads here.
function openUpdates(){if(location.hash!=='#updates')return;hubTabs?.show('shell_hub_updates');history.replaceState(null,'',location.pathname);window.emberShell?.sync();}
window.addEventListener('hashchange',openUpdates);openUpdates();
refresh().then(()=>Promise.all([loadFolders(),renderInventory(),renderMcp()]));setInterval(()=>{if(!busy){refresh();renderMcp();}},5000);
