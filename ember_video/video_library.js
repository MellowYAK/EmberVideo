// Two pages share this file: every video with its uploads, and the saved video templates.
(()=>{'use strict';
const $=s=>document.querySelector(s),templates=location.pathname==='/video-templates',query=new URLSearchParams(location.search),lang=document.documentElement.lang||'en';
const PLACES=['youtube','tiktok','instagram','facebook'],PARTS=['music','voice','overlays'];let cat={},state=query.get('state')||'',offset=0,channels=[],turn=0;
const t=(k,v={})=>Object.entries(v).reduce((s,[a,b])=>s.replace('{'+a+'}',b),cat['ui.local_voice.'+k]||'');
async function api(path,data){const o={headers:{'x-ember-language':lang}};if(data!==undefined){o.method='POST';o.headers['x-ember-request']='1';o.headers['content-type']='application/json';o.body=JSON.stringify(data);}const r=await fetch(path,o),v=await r.json().catch(()=>({}));if(!r.ok)throw Error(typeof v.detail==='string'?v.detail:t('error'));return v;}
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const button=(text,action,cls)=>{const b=node('button',text,cls);b.type='button';b.onclick=action;return b;};
const option=(value,text)=>{const o=node('option',text);o.value=value;return o;};
const fail=e=>{$('#error').textContent=e?.message||'';};
const platform=k=>t('track_platform_'+k),placeName=p=>!p.name||p.name.toLowerCase()===p.platform?platform(p.platform):p.name;
const placeText=p=>placeName(p)+(placeName(p)!==platform(p.platform)&&!['other','brand'].includes(p.platform)?' · '+platform(p.platform):'');
const day=v=>new Date(typeof v==='number'?v*1000:v).toLocaleDateString(({en:'en-GB',ru:'ru-RU',he:'he-IL'})[lang],{day:'numeric',month:'short',year:'numeric'});
function play(url){$('#video').src=url;$('#player').showModal();$('#video').play().catch(()=>{});}
$('#player').onclose=()=>{$('#video').pause();$('#video').removeAttribute('src');$('#video').load();};
for(const b of document.querySelectorAll('[data-close]'))b.onclick=()=>b.closest('dialog').close();
// A form stays open with its message until the server accepts it.
function submit(form,work){form.onsubmit=async e=>{e.preventDefault();const b=form.querySelector('[type=submit]'),box=form.querySelector('.form-error');b.disabled=true;box.textContent='';try{await work();form.closest('dialog').close();}catch(err){box.textContent=err.message;}finally{b.disabled=false;}};}
function open(dialog){dialog.querySelector('.form-error').textContent='';dialog.showModal();}
function picture(url,label,action){const b=button(undefined,action,'picture');b.disabled=!action;if(url){const i=node('img');i.src=url;i.alt='';i.loading='lazy';b.append(i);}if(action){b.setAttribute('aria-label',label);b.append(node('span','▶','play'));}else b.append(node('span',url?'':t('vl_state_no_video')));return b;}
function empty(text,action){const box=node('div',undefined,'empty');box.append(node('p',text));if(action)box.append(action);return box;}
function linkTo(text,href,cls='button'){const a=node('a',text,cls);a.href=href;return a;}

// --- Videos and uploads ---
function placeLine(d,row){
 const li=node('li');li.append(node('i',undefined,'dot '+d.state),node('bdi',placeText(d)),node('span',t('vl_place_'+d.state)+(d.state==='scheduled'&&d.publish_at?' · '+day(d.publish_at):'')+(d.state==='uploaded'&&d.video_job_id&&row.main_video_id&&d.video_job_id!==row.main_video_id?' · '+t('vl_older_version'):'')));
 if(/^https:\/\//.test(d.url)){const a=linkTo(t('vl_open'),d.url,'');a.target='_blank';a.rel='noopener';li.append(a);}
 return li;
}
function videoCard(row){
 const card=node('article'),body=node('div',undefined,'body'),head=node('div',undefined,'head'),main=row.main_video_id;
 const title=node('h2');title.append(linkTo(row.title,'/?project='+row.project_id+'#scenes',''));title.dir='auto';head.append(title,node('span',t('vl_state_'+row.state),'state '+row.state));
 const list=node('ul');list.append(...row.destinations.map(d=>placeLine(d,row)));
 const actions=node('div',undefined,'actions');actions.append(button(t('vl_places_button'),()=>editPlaces(row)));if(main)actions.append(button(t('vt_save'),()=>saveTemplate(main,row.title)));
 body.append(head,row.destinations.length?list:node('p',t('vl_no_place'),'facts'),actions);
 card.append(picture(main&&'/my-videos/poster/'+main,t('vl_play')+' '+row.title,main?()=>play('/media/jobs/'+main+'/file/video'):null),body);return card;
}
function earlierCard(row){const card=node('article'),body=node('div',undefined,'body'),list=node('ul'),title=node('h2',row.title);title.dir='auto';list.append(placeLine(row,{}));body.append(title,node('p',row.created_at?day(row.created_at):'','facts'),list);card.append(body);return card;}
function addPlace(p){
 const row=node('div',undefined,'place'),tick=node('label',undefined,'tick'),box=node('input'),status=node('select'),link=node('input',undefined,'link');
 box.type='checkbox';box.checked=!!p.on;tick.append(box,node('span',placeText(p)));
 status.append(option('no',t('vl_place_not_uploaded')),option('yes',t('vl_place_uploaded')));if(['scheduled','waiting','check'].includes(p.state))status.prepend(option('keep',t('vl_place_'+p.state)));
 status.value=p.state==='uploaded'?'yes':['scheduled','waiting','check'].includes(p.state)?'keep':'no';status.setAttribute('aria-label',t('vl_upload_state')+' '+placeText(p));
 link.type='url';link.pattern='https://.+';link.dir='ltr';link.placeholder=t('vl_link');link.setAttribute('aria-label',t('vl_link'));link.value=p.url||'';
 const show=()=>{status.hidden=!box.checked;link.hidden=!box.checked||status.value!=='yes';};box.onchange=status.onchange=show;show();
 row.place=p;row.before=[status.value,link.value];row.read=()=>({on:box.checked,status:status.value,url:link.hidden?'':link.value.trim()});row.append(tick,status,link);$('#place-rows').append(row);return row;
}
let editing=null;
function editPlaces(row){
 editing=row;$('#place-rows').replaceChildren();$('#place-name').value='';
 const shown=row.destinations.map(d=>({...d,on:true})),has=p=>shown.some(d=>d.platform===p.platform&&(!p.channel_id||d.channel_id===p.channel_id));
 for(const c of channels)if(!has(c))shown.push({...c,state:'not_uploaded'});
 for(const k of PLACES)if(!has({platform:k}))shown.push({platform:k,name:platform(k),channel_id:'',state:'not_uploaded'});
 shown.forEach(addPlace);open($('#places'));
}
$('#place-add').onclick=()=>{const name=$('#place-name').value.trim();if(!name)return $('#place-name').focus();addPlace({platform:'other',name,channel_id:'',state:'not_uploaded',on:true});$('#place-name').value='';};
submit($('#places-form'),async()=>{
 if($('#place-name').value.trim())$('#place-add').click();
 const rows=[...$('#place-rows').children].map(r=>({place:r.place,before:r.before,...r.read()})),path='/projects/'+editing.project_id,chosen=rows.filter(r=>r.on);
 await api(path+'/destinations',{destinations:chosen.map(r=>({platform:r.place.platform,name:r.place.name||platform(r.place.platform),channel_id:r.place.channel_id||''}))});
 for(const r of rows){
  // A place that was unticked no longer claims an upload either.
  const wanted=r.on?r.status:r.before[0]==='no'?'no':'off';if(wanted==='keep'||wanted===r.before[0]&&(wanted!=='yes'||r.url===r.before[1]))continue;
  const same=r.place.state==='uploaded'&&r.place.video_job_id&&editing.videos.some(v=>v.id===r.place.video_job_id);
  await api(path+'/upload-mark',{platform:r.place.platform,name:r.place.name||platform(r.place.platform),channel_id:r.place.channel_id||'',uploaded:wanted==='yes',url:wanted==='yes'?r.url:'',video_job_id:same?r.place.video_job_id:''});
 }
 await load();
});
let source=null;
function saveTemplate(job,name){source=job;$('#save-name').value=name.slice(0,100);$('#save-notes').value='';open($('#save'));$('#save-name').select();}
submit($('#save-form'),async()=>{const row=await api('/video-templates/save',{name:$('#save-name').value,notes:$('#save-notes').value,video_job_id:source});location.href='/video-templates?template='+row.id;});

// --- Templates ---
const ratio=s=>s.preset&&s.preset!=='custom'?t('format_'+s.preset):t({portrait:'vt_portrait',square:'mv_square'}[s.orientation]||'vt_landscape');
function facts(row){
 const s=row.style.settings,box=node('ul'),line=(k,v,...extra)=>{const li=node('li');li.append(node('span',t(k)),node('bdi',v),...extra);box.append(li);};
 line('vt_fact_format',ratio(s));
 if(s.subtitles==='none')line('vt_fact_captions',t('vt_no_captions'));else{const colors=[s.caption_color,...(s.caption_style==='karaoke'?[s.highlight_color]:[])].filter(Boolean).map(c=>{const v=document.createElementNS('http://www.w3.org/2000/svg','svg'),r=document.createElementNS(v.namespaceURI,'rect');v.setAttribute('class','swatch');v.setAttribute('aria-hidden','true');r.setAttribute('width','100%');r.setAttribute('height','100%');r.setAttribute('fill',c);v.append(r);return v;});line('vt_fact_captions',t('caption_'+(s.caption_style||'classic'))+' · '+t('mv_'+(s.position||'bottom')),...colors);}
 if(row.style.music.length)line('vt_fact_music',row.style.music.map(m=>m.name).join(', '));
 if(row.style.voice)line('vt_fact_voice',row.style.voice.name);
 return box;
}
function templateCard(row){
 const card=node('article'),body=node('div',undefined,'body'),title=node('h2',row.name),actions=node('div',undefined,'actions');title.dir='auto';card.dataset.id=row.id;
 actions.append(button(t('vt_use'),()=>useTemplate(row).catch(fail),'primary'),button(t('vt_edit'),()=>editTemplate(row)));
 body.append(title);if(row.notes){const n=node('p',row.notes,'notes');n.dir='auto';body.append(n);}body.append(facts(row),actions);
 card.append(picture(row.poster_url,t('vl_play')+' '+row.name,row.sample_url?()=>play(row.sample_url):null),body);return card;
}
const present=row=>PARTS.filter(k=>k==='voice'?row.style.voice?.available:row.style[k].length);
const partName=(row,k)=>k==='music'?row.style.music.map(m=>m.name).join(', '):k==='voice'?row.style.voice.name:'';
function askRows(box,row,values){
 box.replaceChildren();for(const k of present(row)){const label=node('label'),select=node('select');select.dataset.part=k;select.append(...values.map(v=>option(v,t('vt_'+v+(v==='ask'?'':'_'+k)))));label.append(node('span',t('vt_part_'+k)+(partName(row,k)?' · '+partName(row,k):'')),select);box.append(label);}
 return [...box.querySelectorAll('select')];
}
let current=null,asked=[];
function editTemplate(row){current=row;$('#edit-name').value=row.name;$('#edit-notes').value=row.notes;asked=askRows($('#edit-ask'),row,['ask','keep','change']);for(const s of asked)s.value=row.ask[s.dataset.part];open($('#edit'));}
submit($('#edit-form'),async()=>{await api('/video-templates/'+current.id,{revision:current.revision,name:$('#edit-name').value,notes:$('#edit-notes').value,ask:{...current.ask,...Object.fromEntries(asked.map(s=>[s.dataset.part,s.value]))}});await load();});
$('#edit-remove').onclick=async()=>{if(!confirm(t('vt_remove_confirm',{name:current.name})))return;try{await api('/video-templates/'+current.id,{revision:current.revision,archived:true});$('#edit').close();await load();}catch(e){$('#edit .form-error').textContent=e.message;}};
async function useTemplate(row){
 current=row;const rows=await api('/projects'),select=$('#use-project');select.replaceChildren(option('',t('vt_new_video')),...rows.map(p=>option(p.id,p.title)));
 select.rows=rows;$('#use-title').textContent=t('vt_use_title',{name:row.name});$('#use-name').value='';asked=askRows($('#use-ask'),row,['keep','change']);for(const s of asked)s.value=row.ask[s.dataset.part]==='change'?'change':'keep';
 select.onchange=()=>{$('#use-name-row').hidden=!!select.value;$('#use-name').required=!select.value;};select.onchange();open($('#use'));
}
submit($('#use-form'),async()=>{const pid=$('#use-project').value,p=$('#use-project').rows.find(r=>r.id===pid);const r=await api('/video-templates/'+current.id+'/use',{project_id:pid,revision:p?.revision||0,title:$('#use-name').value,...Object.fromEntries(asked.map(s=>['keep_'+s.dataset.part,s.value==='keep']))});location.href='/?project='+r.project_id+'#scenes';});

// --- Loading ---
function filters(counts){
 const keys=['','uploaded','not_uploaded',...(counts.no_video?['no_video']:[]),...(counts.earlier||state==='earlier'?['earlier']:[])];
 $('#filters').replaceChildren(...keys.map(k=>{const b=button(t('vl_filter_'+(k||'all'))+' · '+counts[k||'all'],()=>{state=k;load().catch(fail);});b.setAttribute('aria-pressed',String(state===k));return b;}));
}
async function load(more=false){
 const mine=++turn;if(!more)offset=0;const u=new URLSearchParams({query:$('#search').value});let cards,next=null,data;
 if(templates){
  data=await api('/video-templates/data?'+u);if(mine!==turn)return;cards=data.items.map(templateCard);
  $('#search').hidden=!data.items.length&&!$('#search').value;$('#removed').hidden=!data.archived_count;
  if(data.archived_count){const old=await api('/video-templates/data?archived=true');if(mine!==turn)return;$('#removed-list').replaceChildren(...old.items.map(r=>{const line=node('div');line.append(node('bdi',r.name),button(t('vt_restore'),()=>api('/video-templates/'+r.id,{revision:r.revision,archived:false}).then(()=>load()).catch(fail)));return line;}));}
  if(!cards.length)cards=[empty(t($('#search').value?'vl_nothing':'vt_empty'),$('#search').value?null:linkTo(t('vt_choose_video'),'/my-videos'))];
 }else{
  u.set('state',state);u.set('platform',$('#place').value);u.set('offset',offset);data=await api('/my-videos/data?'+u);if(mine!==turn)return;
  channels=data.channels;filters(data.counts);cards=data.items.map(state==='earlier'?earlierCard:videoCard);next=data.next_offset;
  if(!cards.length&&!more)cards=[empty(t(data.counts.all||$('#search').value||$('#place').value?'vl_nothing':'vl_empty'),data.counts.all?null:linkTo(t('vl_start'),'/#scenes'))];
 }
 if(more)$('#cards').append(...cards);else $('#cards').replaceChildren(...cards);offset=next;$('#more').hidden=next===null;fail();
}
$('#more').onclick=()=>load(true).catch(fail);$('#place').onchange=()=>load().catch(fail);let typing;$('#search').oninput=()=>{clearTimeout(typing);typing=setTimeout(()=>load().catch(fail),250);};
(async()=>{
 cat=await api('/catalog?lang='+lang);document.title=t(templates?'vt_page':'vl_page')+' — Ember Video';$('#title').textContent=t(templates?'vt_page':'vl_page');$('#intro').textContent=t(templates?'vt_intro':'vl_intro');
 for(const e of document.querySelectorAll('[data-t]'))e.textContent=t(e.dataset.t);$('#search').placeholder=t('shell_ed_search');$('#search').setAttribute('aria-label',t('shell_ed_search'));$('#place-name').placeholder=t('vl_other_place');$('#place-name').setAttribute('aria-label',t('vl_other_place'));
 $('#filters').hidden=$('#place').hidden=templates;$('#place').setAttribute('aria-label',t('vl_all_places'));$('#place').append(option('',t('vl_all_places')),...[...PLACES,'other'].map(k=>option(k,platform(k))));
 await load();
 const job=query.get('save'),pid=query.get('project');
 if(templates){const id=query.get('template');[...document.querySelectorAll('article')].find(a=>a.dataset.id===id)?.scrollIntoView({block:'center'});}
 else if(pid&&/^[a-f0-9]{32}$/.test(pid)){const row=await api('/projects/'+pid+'/uploads');if(job&&row.videos.some(v=>v.id===job))saveTemplate(job,row.title);else editPlaces(row);}
})().catch(fail);
})();
