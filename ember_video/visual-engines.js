(()=>{'use strict';
const $=s=>document.querySelector(s),lang=(document.cookie.match(/(?:^|; )ember_language=(en|ru|he)/)||[])[1]||'en';let cat={},state={},confirming='',drawn='';
const t=(k,values={})=>Object.entries(values).reduce((s,[n,v])=>s.split('{'+n+'}').join(v),cat['ui.local_voice.'+k]||cat['server.video.'+k]||k);
async function api(path,data){const o={headers:{'x-ember-language':lang}};if(data!==undefined){o.method='POST';o.headers['x-ember-request']='1';o.headers['content-type']='application/json';o.body=JSON.stringify(data);}const r=await fetch('/visual-engines'+path,o),v=await r.json();if(!r.ok)throw Error(typeof v.detail==='string'?v.detail:t('invalid'));return v;}
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e;};
const gb=n=>(n/1e9).toFixed(1),mem=n=>String(Math.round(n/102.4)/10);
// Paths and card names keep their own direction inside Hebrew text.
const ltr=s=>'\u2068'+s+'\u2069';
async function act(work){try{$('#error').textContent='';await work();await load(true);}catch(e){$('#error').textContent=e.message;$('#error').scrollIntoView({block:'nearest'});}}
function button(key,work,cls){const b=node('button',t(key),cls);b.type='button';b.onclick=()=>{b.disabled=true;act(work).finally(()=>b.disabled=false);};return b;}
function progress(d){
 const box=node('div','','download'),bar=document.createElement('progress');
 if(d.status==='running'){const whole=!d.total||d.done>=d.total;if(d.total){bar.max=d.total;bar.value=d.done;}box.append(bar,node('p',whole?t('visual_checking'):t('visual_downloading',{done:gb(d.done),total:gb(d.total)})));}
 else if(d.status==='paused')box.append(node('p',t('visual_paused')));
 else if(d.status==='failed')box.append(node('p',d.error,'problem'));
 return box;
}
function card(m){
 const box=node('article','','card'),head=node('div','','model-head'),facts=node('ul','','facts'),actions=node('div','','actions'),isDefault=state.defaults[m.kind]===m.id;
 head.append(node('h3',m.name),node('span',t(m.installed?'visual_installed':'visual_not_here'),'tag'+(m.installed?' on':'')));if(isDefault)head.append(node('span',t('visual_default'),'tag'));
 box.append(head,node('p',m.about));
 if(m.speed)facts.append(node('li',m.speed));
 if(m.min_vram_mb)facts.append(node('li',t(m.estimate?'visual_memory_estimate':'visual_memory',{value:mem(m.min_vram_mb)})));
 if(m.download_bytes)facts.append(node('li',t('visual_download_size',{value:gb(m.download_bytes)})));
 if(m.license)facts.append(node('li',t('visual_license',{value:m.license})));
 box.append(facts);
 if(m.card_problem)box.append(node('p',m.card_problem,'problem'));else if(m.card)box.append(node('p',t('visual_runs_on',{card:ltr(m.card)}),'hint'));
 if(!m.id.startsWith('http:')&&state.cards.length){
  const label=node('label'),pick=node('select'),auto=node('option',t('visual_automatic'));auto.value='';pick.append(auto);
  for(const c of state.cards){const o=node('option',c.name);o.value=c.uuid;o.disabled=c.total_mb<m.min_vram_mb;pick.append(o);}
  pick.value=m.card_choice;pick.onchange=()=>act(()=>api('/defaults',{model:m.id,card:pick.value}));label.append(node('span',t('visual_card')),pick);box.append(label);
 }
 const d=m.download;if(d)box.append(progress(d));
 if(m.installed&&!isDefault)actions.append(button('visual_make_default',()=>api('/defaults',{[m.kind]:m.id})));
 if(d?.status==='running')actions.append(button('visual_pause',()=>api('/download/'+m.id+'/pause',{})));
 else if(!m.installed&&m.download_bytes){
  if(confirming===m.id){
   box.append(node('p',t('visual_confirm',{name:ltr(m.name),size:gb(m.missing_bytes),license:ltr(m.license),free:gb(state.free_bytes),folder:ltr(state.download_folder)}),'confirm'));
   actions.append(button('visual_start_download',async()=>{confirming='';await api('/download/'+m.id,{});},'primary'),button('visual_close',async()=>{confirming='';}));
  }else actions.append(button(d?'visual_resume':'visual_download',async()=>{confirming=m.id;}));
 }
 if(actions.childNodes.length)box.append(actions);
 return box;
}
function connections(){
 $('#connections').replaceChildren(...state.connections.map(c=>{
  const row=node('div','','connection'),about=node('div'),address=node('p',c.address,'hint'),answer=node('p','','hint'),actions=node('div','','actions');address.dir='ltr';answer.setAttribute('role','status');
  about.append(node('strong',c.name),address,answer);
  const check=node('button',t('visual_check'));check.type='button';check.onclick=async()=>{check.disabled=true;answer.textContent='';try{const r=await api('/connections/'+c.id+'/check',{});answer.textContent=t('visual_check_ok',{models:r.models.map(ltr).join(', ')||'0'});}catch(e){answer.textContent=e.message;}check.disabled=false;};
  const edit=node('button',t('visual_edit'));edit.type='button';edit.onclick=()=>{for(const k of ['id','name','address','api','model'])$('#c-'+k).value=c[k];$('#c-key').value='';$('#c-kept').hidden=!c.has_key;$('#c-cancel').hidden=false;$('#c-name').focus();};
  actions.append(check,edit,button('visual_remove',()=>api('/connections/'+c.id+'/remove',{})));row.append(about,actions);return row;}));
}
const clear=()=>{$('#connection').reset();$('#c-id').value='';$('#c-kept').hidden=$('#c-cancel').hidden=true;};
$('#c-cancel').onclick=clear;
$('#connection').onsubmit=e=>{e.preventDefault();act(async()=>{await api('/connections',{id:$('#c-id').value,name:$('#c-name').value,address:$('#c-address').value,api:$('#c-api').value,model:$('#c-model').value,key:$('#c-key').value,keep_key:!$('#c-kept').hidden});clear();});};
$('#folder-form').onsubmit=e=>{e.preventDefault();$('#folder-saved').textContent='';act(async()=>{await api('/folder',{folder:$('#folder').value});$('#folder-saved').textContent=t('visual_saved');});};
function draw(force){
 $('#cards').replaceChildren(...(state.cards.length?state.cards.map(c=>node('li',ltr(c.name)+' · '+t('visual_card_row',{free:mem(c.free_mb),total:mem(c.total_mb)}))):[node('li',t('visual_cards_none'))]));
 // Free memory changes all the time; the model cards are redrawn only when something else did.
 const now=JSON.stringify([state.models,state.defaults,state.connections,state.cards.map(c=>c.uuid),confirming]);
 if(!force&&(now===drawn||document.activeElement?.closest('.models select')))return;drawn=now;
 for(const kind of ['image','video'])$('#'+kind).replaceChildren(...state.models.filter(m=>m.kind===kind).map(card));
 connections();$('#folder-now').textContent=t('visual_folder_now',{folder:ltr(state.download_folder)});
 if(document.activeElement!==$('#folder'))$('#folder').value=state.folder;
}
async function load(force){state=await api('/status');draw(force);}
async function poll(){try{await load();}catch(e){$('#error').textContent=e.message;}setTimeout(poll,state.models?.some(m=>m.download?.status==='running')?2000:8000);}
(async()=>{cat=await(await fetch('/catalog?lang='+lang)).json();document.documentElement.lang=lang;document.documentElement.dir=lang==='he'?'rtl':'ltr';document.title=t('visual_title');document.querySelectorAll('[data-t]').forEach(e=>e.textContent=t(e.dataset.t));poll();})().catch(e=>$('#error').textContent=e.message);
})();
