// Sort voices: one voice at a time, with everything another person needs to choose it.
(()=>{
const root=$('#voice-sort'),make=(tag,cls,key)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(key){e.dataset.t=key;e.textContent=t(key);}return e;};
const USES=['story','podcast','ads','character','dialogue','learning','news','calm'];
root.innerHTML='<div class="sort-layout"><div class="card sort-side"><label><span data-t="sort_show"></span><select id="sort-filter"><option value="todo" data-t="sort_todo"></option><option value="ready" data-t="sort_ready"></option><option value="all" data-t="all"></option></select></label><label><span data-t="voice_search"></span><input id="sort-search" type="search"></label><p id="sort-count" role="status"></p><div id="sort-list"></div></div><div class="card" id="sort-form-card"><p id="sort-empty" data-t="sort_pick"></p><form id="sort-form" hidden></form></div></div><div class="card" id="sort-share"><h2 data-t="sort_share_title"></h2><p data-t="sort_share_intro"></p><button type="button" id="sort-prepare" data-t="sort_prepare"></button><div id="sort-result" role="status"></div></div>';
const form=$('#sort-form'),own=()=>voices.filter(v=>v.id.startsWith('voice_'));
let current=null,dirty=false,busy=false;
const gaps=v=>voiceDetails[v.id]?.missing||[];
function rows(){const state=$('#sort-filter').value,query=$('#sort-search').value.trim().toLocaleLowerCase();return own().filter(v=>(state==='all'||(state==='ready')===!gaps(v).length)&&(!query||[voiceLabel(v),v.group,v.variation,...(v.tags||[])].join(' ').toLocaleLowerCase().includes(query)));}
function drawList(){
 const list=rows(),all=own();$('#sort-count').textContent=t('sort_count').replace('{ready}',all.filter(v=>!gaps(v).length).length).replace('{all}',all.length);
 $('#sort-list').replaceChildren(...list.map(v=>{const b=make('button','sort-row'),name=make('span'),state=make('small');b.type='button';voiceTitle(name,v);const left=gaps(v);state.textContent=left.length?t('sort_left').replace('{count}',left.length):'✓';b.classList.toggle('done',!left.length);if(v.id===current?.id)b.setAttribute('aria-current','true');b.append(name,state);b.onclick=()=>pick(v);return b;}));
 if(!list.length)$('#sort-list').append(make('p','','sort_none'));
 const chosen=all.filter(v=>v.share_permission&&!gaps(v).length).length;$('#sort-prepare').disabled=!chosen;$('#sort-prepare').textContent=t('sort_prepare')+' ('+chosen+')';
}
const local=map=>(map||{})[uiLanguage]||'';
const other=map=>Object.entries(map||{}).find(([k,v])=>k!==uiLanguage&&v)?.[1]||'';
function field(key,control,help){const label=make('label');label.append(make('span','',key),control);if(help)label.append(make('small','',help));return label;}
function choice(id,values,value){const s=make('select');s.name=id;s.append(...values.map(([k,label])=>option(k,label)));s.value=value;return s;}
function chips(name,values,chosen,label){const box=make('div','sort-chips');for(const value of values){const l=make('label','sort-chip'),c=make('input'),s=make('span');c.type='checkbox';c.name=name;c.value=value;c.checked=chosen.includes(value);s.textContent=label(value);l.append(c,s);box.append(l);}return box;}
function drawForm(){
 const v=current,d=voiceDetails[v.id]||{};form.replaceChildren();form.hidden=false;$('#sort-empty').hidden=true;dirty=false;
 const head=make('div','sort-head'),play=make('button'),title=make('h2'),kind=make('span','voice-kind '+voiceKind(v));play.type='button';play.textContent='▶ '+t('sort_listen');play.onclick=()=>{document.querySelector('[data-view=sort]').append(player);playVoice(v);};voiceTitle(title,v);kind.textContent=t('kind_'+voiceKind(v));head.append(play,title,kind);
 const need=make('p','sort-need');need.textContent=gaps(v).length?t('sort_missing')+' '+gaps(v).map(x=>t('sort_need_'+x)).join(', '):t('sort_complete');
 const name=make('input');name.name='name';name.maxLength=100;name.required=true;name.value=v.name||'';
 const folder=make('input'),variation=make('input'),names=make('datalist');folder.name='group';folder.maxLength=300;folder.value=v.group||'';names.id='sort-folders';names.append(...folderNames().map(g=>option(g,g)));folder.setAttribute('list','sort-folders');variation.name='variation';variation.maxLength=40;variation.value=v.variation||'';const place=make('div','field-grid');place.append(field('folder',folder,'folder_field_help'),field('variation',variation,'variation_help'),names);
 const line=make('input');line.name='tagline';line.maxLength=120;line.value=local(v.tagline);line.placeholder=other(v.tagline)||t('sort_tagline_example');
 const text=make('textarea');text.name='description';text.maxLength=1000;text.rows=4;text.value=local(v.description);text.placeholder=other(v.description)||t('sort_description_example');
 const uses=make('fieldset');uses.append(make('legend','','sort_uses'),chips('uses',USES,v.uses||[],x=>t('use_'+x)));
 const tags=make('input');tags.name='tags';tags.maxLength=400;tags.value=(v.tags||[]).join(', ');
 const known=[...new Set(voices.flatMap(x=>x.tags||[]))].filter(x=>!(v.tags||[]).includes(x)).slice(0,12),hints=make('div','sort-chips');
 for(const tag of known){const b=make('button','voice-tag');b.type='button';b.textContent='+ '+tag;b.onclick=()=>{tags.value=[...splitTags(tags.value),tag].join(', ');b.remove();dirty=true;};hints.append(b);}
 const facts=make('div','field-grid');facts.append(field('language',choice('language',['he','ru','en'].map(x=>[x,t(x)]),v.language||'he')),field('gender',choice('gender',['unknown','male','female'].map(x=>[x,t('gender_'+x)]),v.gender||'unknown')),field('category',choice('category',[...$('#edit-category').options].map(o=>[o.value,o.textContent]),v.category||'general')));
 const engine=make('p');engine.textContent=t(voiceKind(v)==='fine_tuned'?'engine_only':'sort_engine')+' '+engineName(voiceKind(v)==='fine_tuned'?d.best_engine||v.training_engine:values(v).model);
 const setup=make('fieldset');setup.id='sort-profiles';setup.append(make('legend','','sort_profiles'),make('p','','sort_profiles_note'),engine);
 const permit=make('label','check'),box=make('input');box.type='checkbox';box.name='share_permission';box.checked=!!v.share_permission;permit.append(box,make('span','','sort_permission'));
 const bar=make('div','hub-actions'),save=make('button','primary','sort_save_next'),only=make('button','','sort_save'),skip=make('button','','sort_skip');save.type='submit';only.type='button';skip.type='button';
 only.onclick=()=>store().catch(e=>notice(e.message));skip.onclick=()=>{dirty=false;next();};bar.append(save,only,skip);
 form.append(head,need,field('name',name),place,field('sort_tagline',line,'sort_tagline_help'),field('sort_description',text,'sort_language_help'),uses,field('voice_tags',tags,'voice_tags_help'),hints,facts,setup,permit,bar);
 drawProfiles().catch(e=>notice(e.message));
}
const values=v=>({...processingDefaults,...processingData.global,...processingData.voices?.[v.id]});
// Which settings a stranger gets at once, and which extra profiles go with the voice.
async function drawProfiles(){
 const v=current,data=await api('/voice-profiles?voice_id='+encodeURIComponent(v.id));if(current?.id!==v.id)return;
 const box=$('#sort-profiles');box.querySelectorAll('.sort-profile').forEach(e=>e.remove());
 if(v.language==='he'&&values(v).model==='chatterbox'){
  const pick=choice('reading',['B','A'].map(k=>[k,t('hebrew_profile_'+k.toLowerCase())]),hebrewProfileOf(values(v))),row=field('hebrew_profile',pick);row.classList.add('sort-profile');
  pick.onchange=async e=>{e.stopPropagation();try{processingData=await api('/processing',{scope:v.id,settings:{...values(v),...hebrewProfiles[pick.value]}});notice(t('saved'));await drawProfiles();}catch(err){notice(err.message);}};box.append(row);
 }
 for(const p of data.profiles){
  const row=make('div','sort-profile sort-profile-row'),name=make('strong'),main=make('button'),label=make('label','check'),go=make('input');name.textContent=p.name;
  main.type='button';main.textContent=t(p.active?'sort_recommended':'sort_recommend');main.disabled=p.active;main.onclick=async()=>{try{await api('/voice-profiles/'+p.id,{action:'apply'});await loadProcessing();await drawProfiles();}catch(e){notice(e.message);}};
  go.type='checkbox';go.checked=!!p.shared;go.onchange=async e=>{e.stopPropagation();try{await api('/voice-profiles/'+p.id,{action:go.checked?'share':'keep_private'});notice(t('saved'));}catch(err){go.checked=!go.checked;notice(err.message);}};label.append(go,make('span','','sort_travels'));row.append(name,main,label);box.append(row);
 }
 const add=make('div','sort-profile sort-profile-row'),name=make('input'),save=make('button','','sort_profile_save'),open=make('button','text-button','nav_processing');name.maxLength=100;name.placeholder=t('profile_name');name.setAttribute('aria-label',t('profile_name'));save.type='button';open.type='button';
 name.oninput=e=>e.stopPropagation();save.onclick=async()=>{if(!name.value.trim()){name.focus();return;}try{await api('/voice-profiles',{voice_id:v.id,name:name.value.trim(),shared:true});await drawProfiles();notice(t('saved'));}catch(e){notice(e.message);}};
 open.onclick=()=>{$('#processing-scope').value=v.id;$('#processing-scope').dispatchEvent(new Event('change'));showView('processing');};add.append(name,save,open);box.append(add);
}
function changes(){
 const v=current,f=form.elements,out={},put=(key,value,before)=>{if(JSON.stringify(value)!==JSON.stringify(before))out[key]=value;};
 put('name',f.name.value.trim(),v.name||'');put('group',f.group.value.trim(),v.group||'');put('variation',f.variation.value.trim(),v.variation||'');for(const key of ['tagline','description'])if(f[key].value.trim()!==local(v[key]))out[key]={[uiLanguage]:f[key].value.trim()};
 put('uses',[...form.querySelectorAll('[name=uses]:checked')].map(x=>x.value),v.uses||[]);put('tags',splitTags(f.tags.value),v.tags||[]);
 put('language',f.language.value,v.language||'he');put('gender',f.gender.value,v.gender||'unknown');put('category',f.category.value,v.category||'general');put('share_permission',f.share_permission.checked,!!v.share_permission);return out;
}
async function store(){
 if(!current||busy)return;busy=true;
 try{const id=current.id,out=changes();if(Object.keys(out).length){await api('/voices/'+id+'/details',out);await loadVoices();await loadVoiceDetails();}dirty=false;current=voices.find(v=>v.id===id)||null;drawList();if(current)drawForm();notice(t('saved'));}
 finally{busy=false;}
}
async function pick(v){
 // Moving to another voice saves what was typed, so nothing is lost.
 try{if(dirty)await store();}catch(e){notice(e.message);return;}
 current=voices.find(x=>x.id===v.id);drawList();drawForm();if(matchMedia('(max-width:900px)').matches)$('#sort-form-card').scrollIntoView();
}
function next(){const all=own(),list=rows(),from=all.findIndex(v=>v.id===current?.id),after=list.find(v=>all.findIndex(x=>x.id===v.id)>from)||list.find(v=>v.id!==current?.id);if(after)pick(after);else{current=null;form.hidden=true;$('#sort-empty').hidden=false;drawList();}}
form.onsubmit=async e=>{e.preventDefault();try{await store();next();}catch(err){notice(err.message);}};
form.addEventListener('input',()=>dirty=true);form.addEventListener('change',()=>dirty=true);
$('#sort-filter').onchange=drawList;$('#sort-search').oninput=drawList;
$('#sort-prepare').onclick=async()=>{
 const button=$('#sort-prepare'),result=$('#sort-result');if(!await askPerson(t('sort_prepare_confirm')))return;button.disabled=true;result.textContent=t('sort_preparing');
 try{const made=await api('/voice-packs/share-many',{permission:true});result.replaceChildren();const done=make('p');done.textContent=t('sort_prepared').replace('{count}',made.ready.length)+' '+made.folder;result.append(done);for(const x of made.skipped){const p=make('p','voice-warning');p.textContent=x.name+': '+(x.error||t('sort_missing')+' '+x.missing.map(k=>t('sort_need_'+k)).join(', '));result.append(p);}}
 catch(e){result.textContent=e.message;}finally{drawList();}
};
globalThis.sortVoice=v=>{showView('sort');pick(v);};
document.addEventListener('ember-voices',()=>{drawList();if(current&&!dirty&&!form.hidden){const fresh=voices.find(v=>v.id===current.id);if(!fresh){current=null;form.hidden=true;$('#sort-empty').hidden=false;}}});
if(voices.length)drawList();
})();
