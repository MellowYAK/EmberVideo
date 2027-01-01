// One menu for every Ember page. Pages keep their own scripts; this file only adds navigation and sub-tabs.
(()=>{'use strict';
const STUDIO='http://127.0.0.1:8890',HUB='http://127.0.0.1:8892',onHub=location.port==='8892';
const GROUPS=[
 {key:'home',icon:'⌂',href:'/#home'},
 {key:'voice',icon:'◉',items:[['nav_studio','/#studio'],['nav_library','/#library','/#clone'],['sort_title','/#sort'],['enhance_studio_title','/enhance'],['nav_processing','/#processing','/word-avoidance']]},
 {key:'video',icon:'▷',items:[['vl_page','/my-videos'],['vt_page','/video-templates'],['shell_projects','/#scenes'],['shell_editor','/scene-builder'],['shell_produce','/#video'],['dub_title','/dubbing-studio']]},
 {key:'images',icon:'▧',items:[['t2i_title','/text-image'],['i2v_title','/image-video'],['visual_title','/visual-engines']]},
 {key:'sound',icon:'♫',items:[['music_library','/#music'],['sfx_library','/#sounds']]},
 {key:'media',icon:'▤',items:[['media_images','/#images'],['shell_download','/#tools']]},
 {key:'publish',icon:'↗',items:[['social_title','/#social'],['inbox_title','/social/inbox/page']]},
 {key:'jobs',icon:'◷',href:'/activity'},
 {key:'system',icon:'⚙',items:[['shell_control',HUB+'/'],['nav_connections','/#connections'],['nav_api','/#api'],['recovery_title','/recovery'],['docs_help','/help'],['docs_about','/about']]},
];
// Pages without a language of their own start in the saved one, so nothing is drawn in another language first.
if(!document.documentElement.lang){
 const wanted=new URLSearchParams(location.search).get('lang'),saved=(document.cookie.match(/(?:^|; )ember_language=(en|ru|he)/)||[])[1]||'en';
 document.documentElement.lang=['en','ru','he'].includes(wanted)?wanted:saved;document.documentElement.dir=document.documentElement.lang==='he'?'rtl':'ltr';
}
const lang=()=>['en','he','ru'].includes(document.documentElement.lang)&&!onHub?document.documentElement.lang:(document.cookie.match(/(?:^|; )ember_language=(en|ru|he)/)||[])[1]||'en';
let labels={},loaded=false,turn=0;
const text=k=>labels['ui.local_voice.'+k]||labels['server.video.'+k]||(loaded?k:'');
const full=href=>href.startsWith('http')?href:onHub?STUDIO+href:href;
const make=(tag,cls,value)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(value!==undefined)e.textContent=value;return e;};
const side=make('aside','shell-side'),menu=make('nav','shell-menu');
const toggle=make('button','shell-toggle','☰');toggle.type='button';toggle.setAttribute('aria-expanded','false');
toggle.onclick=()=>{const open=document.body.classList.toggle('shell-open');toggle.setAttribute('aria-expanded',String(open));};
function here(href){
 const u=new URL(full(href),location.href);
 if(u.origin!==location.origin||u.pathname!==location.pathname)return false;
 return u.pathname!=='/'||onHub||(u.hash||'#home')===(location.hash||'#home');
}
function link(key,href,cls,also){
 const a=make('a',cls);a.href=full(href);a.append(make('span','',text(key)));
 if(here(href)||also&&here(also))a.setAttribute('aria-current','page');
 return a;
}
function draw(){
 const brand=make('a','shell-brand');brand.href=full('/#home');brand.append(make('span','shell-mark','◒'),make('span','',text('brand')));
 menu.replaceChildren();menu.setAttribute('aria-label',text('nav_label'));toggle.setAttribute('aria-label',text('nav_label'));
 for(const group of GROUPS){
  if(group.href){const a=link('shell_'+group.key,group.href,'shell-top');a.prepend(make('span','shell-icon',group.icon));menu.append(a);continue;}
  const box=make('details','shell-group'),head=make('summary','shell-top');
  head.append(make('span','shell-icon',group.icon),make('span','',text('shell_'+group.key)));
  const list=make('div','shell-items');list.append(...group.items.map(([key,href,also])=>link(key,href,'shell-item',also)));
  box.open=group.items.some(([,href,also])=>here(href)||also&&here(also));
  // One open group at a time keeps the whole menu on the screen.
  head.addEventListener('click',()=>{for(const other of menu.querySelectorAll('details'))if(other!==box)other.open=false;});
  box.append(head,list);menu.append(box);
 }
 side.replaceChildren(brand,menu,updatePill,languages());drawUpdate();
}
// Update notice: red when there is a new version, green when up to date, grey when it is not known.
const updatePill=make('a','shell-update');updatePill.href=HUB+'/#updates';updatePill.hidden=true;updatePill.setAttribute('role','status');
let update=null,asks=0,updateTimer;
function drawUpdate(){
 const state=update?.signal,cards=document.querySelectorAll('[data-update-card]');
 toggle.classList.toggle('has-update',state==='new');toggle.setAttribute('aria-label',text('nav_label')+(state==='new'?' — '+text('update_new'):''));
 updatePill.hidden=!state||!loaded;for(const card of cards)card.hidden=updatePill.hidden;if(updatePill.hidden)return;
 const waiting=state==='unknown'&&update.status==='not_checked',title=text(waiting?'update_checking':'update_'+state),version=state==='new'?update.version:update.installed;
 const number=()=>{const n=make('bdi','',version||'');n.dir='ltr';return n;};
 updatePill.dataset.state=state;updatePill.replaceChildren(make('span','update-dot',state==='new'?'↑':state==='current'?'✓':'?'),make('strong','',title),number());
 for(const card of cards){
  card.dataset.state=state;const body=make('div'),line=make('p');line.append(text('shell_tile_version')+' ',make('bdi','',update.installed||''));
  if(state==='new')line.append(' · '+text('update_new_version')+' ',number());
  if(update.checked_at)line.append(' · '+text('update_checked')+' '+new Date(update.checked_at*1000).toLocaleTimeString(document.documentElement.lang||lang(),{hour:'2-digit',minute:'2-digit'}));
  if(state==='unknown'&&!waiting)line.append(' · '+text('update_unknown_note'));
  body.append(make('strong','',title),line);const go=make('a','button'+(state==='new'?' primary':''),text(state==='new'?'update_open':'shell_hub_updates'));go.href=HUB+'/#updates';
  card.replaceChildren(make('span','update-dot',state==='new'?'↑':state==='current'?'✓':'?'),body,go);
 }
}
function setUpdate(next){const same=JSON.stringify(next)===JSON.stringify(update);update=next;if(!same)drawUpdate();}
async function askUpdate(){
 clearTimeout(updateTimer);
 try{const r=await fetch(onHub?'/update-status':'/update-signal');if(r.ok)setUpdate(await r.json());}catch{}
 // Right after Ember opens, the first check is still running.
 updateTimer=setTimeout(askUpdate,(!update||update.status==='not_checked')&&asks++<12?5000:300000);
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)askUpdate();});
// One language switch for every page. A page with its own list keeps its unsaved fields; others reload.
const picker=()=>document.querySelector('#ui-language,#language:not([name]),#locale');
function languages(){
 const box=make('div','shell-languages');box.setAttribute('role','group');box.setAttribute('aria-label',text('ui_language'));
 const now=document.documentElement.lang||lang();
 for(const [code,name] of [['en','English'],['ru','Русский'],['he','עברית']]){
  const b=make('button','',name);b.type='button';b.lang=code;b.setAttribute('aria-pressed',String(now===code));
  b.onclick=()=>{
   if(now===code)return;document.cookie='ember_language='+code+';path=/;max-age=31536000;SameSite=Strict';
   const list=picker();if(list&&[...list.options].some(o=>o.value===code)){list.value=code;list.dispatchEvent(new Event('change',{bubbles:true}));return;}
   const u=new URL(location.href);if(u.searchParams.has('lang')||['/enhance','/word-avoidance','/help','/about'].includes(u.pathname))u.searchParams.set('lang',code);
   location.href=u;if(u.href===location.href)location.reload();
  };box.append(b);
 }
 return box;
}
// The browser writes "Choose files" in its own language, so the button and the names are drawn here.
const pickers=new Set();
function files(root=document){
 for(const input of root.querySelectorAll('main input[type=file],dialog input[type=file]')){
  if(pickers.has(input)||input.closest('.dropzone'))continue;pickers.add(input);
  const face=make('span','file-face'),button=make('span','file-button'),names=make('span','file-names');face.append(button,names);
  input.classList.add('file-native');input.after(face);if(!input.closest('label'))face.onclick=()=>input.click();
  const native=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');
  const show=()=>{button.textContent=text(input.multiple?'shell_pick_files':'shell_pick_file');names.textContent=[...input.files].map(f=>f.name).join(', ')||text('shell_no_file');};
  Object.defineProperty(input,'value',{configurable:true,get(){return native.get.call(input);},set(v){native.set.call(input,v);show();}});
  input.showFiles=show;input.addEventListener('change',show);input.form?.addEventListener('reset',()=>setTimeout(show));show();
 }
}
// On a low screen the update sign stays at the bottom of the menu, so the chosen page is moved above it.
function showCurrent(){const link=side.querySelector('[aria-current=page]'),sign=side.querySelector('.shell-update');if(!link)return;const under=link.getBoundingClientRect().bottom+12-(sign?sign.getBoundingClientRect().top:side.getBoundingClientRect().bottom);if(under>0)side.scrollTop+=under;}
function sync(){draw();requestAnimationFrame(showCurrent);document.body.classList.remove('shell-open');toggle.setAttribute('aria-expanded','false');}
// The page can change language while an earlier request is still open: only the newest answer counts.
async function load(){
 const mine=++turn;
 for(let attempt=0;attempt<4;attempt++){
  try{const r=await fetch('/catalog?lang='+lang(),{headers:{'x-ember-language':lang()}});if(r.ok){const next=await r.json();if(mine!==turn)return;labels=next;loaded=true;break;}}catch{}
  if(mine!==turn)return;
  await new Promise(r=>setTimeout(r,400*(attempt+1)));if(mine!==turn)return;
 }
 draw();requestAnimationFrame(showCurrent);for(const tabs of all)tabs.label();files();for(const input of pickers)input.showFiles();
}
// Sub-tabs: each entry is [label key, elements]. Only a class is used, so scripts that hide a card still work.
const all=[];
function tabs(host,name,entries,before){
 const bar=make('div','shell-tabs');bar.setAttribute('role','tablist');
 const buttons=entries.map(([key,nodes],index)=>{
  const b=make('button','',text(key));b.type='button';b.setAttribute('role','tab');b.dataset.tab=key;b.onclick=()=>show(index);
  b.onkeydown=e=>{const step=e.key==='ArrowLeft'?1:e.key==='ArrowRight'?-1:0;if(!step)return;const dir=document.documentElement.dir==='rtl'?step:-step,next=(index+dir+entries.length)%entries.length;show(next);buttons[next].focus();};
  return b;
 });
 function show(index){
  entries.forEach(([,nodes],i)=>nodes.filter(Boolean).forEach(n=>n.classList.toggle('shell-off',i!==index)));
  buttons.forEach((b,i)=>{b.setAttribute('aria-selected',String(i===index));b.tabIndex=i===index?0:-1;});
  try{sessionStorage.setItem('ember-tab-'+name,entries[index][0]);}catch{}
 }
 bar.append(...buttons);if(before)before.before(bar);else host.prepend(bar);
 let first=0;try{first=Math.max(0,entries.findIndex(([key])=>key===sessionStorage.getItem('ember-tab-'+name)));}catch{}
 show(first);
 const control={bar,show:key=>show(Math.max(0,entries.findIndex(e=>e[0]===key))),label:()=>buttons.forEach(b=>b.textContent=text(b.dataset.tab))};
 all.push(control);return control;
}
// A tab strip slides on a phone, so the chosen tab is brought into view.
function centre(b){const bar=b.parentElement,a=b.getBoundingClientRect(),c=bar.getBoundingClientRect();if(bar.scrollWidth>bar.clientWidth)bar.scrollBy({left:a.left+a.width/2-c.left-c.width/2});}
new MutationObserver(list=>{for(const {target} of list)if(target.getAttribute('aria-selected')==='true'&&target.closest('.shell-tabs'))requestAnimationFrame(()=>centre(target));}).observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:['aria-selected']});
window.addEventListener('resize',()=>document.querySelectorAll('.shell-tabs [aria-selected=true]').forEach(centre));
window.emberShell={update:setUpdate,sync,tabs,files,text,reload:load};
document.body.classList.add('has-shell');document.body.prepend(toggle,side);
window.addEventListener('hashchange',sync);
new MutationObserver(load).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
document.addEventListener('DOMContentLoaded',()=>files());
load();
askUpdate();
})();
