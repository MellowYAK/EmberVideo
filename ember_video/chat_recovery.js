'use strict';
const $=id=>document.getElementById(id), labels=JSON.parse($('labels').textContent);
let profile=null;
async function api(path,body){
 const r=await fetch('/recovery/'+path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Ember-Request':'1'},...(body?{body:JSON.stringify(body)}:{})});
 const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:labels.failed);return data;
}
async function run(fn){try{$('status').textContent='';await fn();}catch(e){$('status').textContent=e.message||labels.failed;}}
function display(data){
 $('context').textContent=JSON.stringify(data,null,2);$('summary').replaceChildren();
 const line=text=>{const p=document.createElement('p');p.textContent=text;$('summary').append(p);};
 if(data.project_unavailable)line(labels.unavailable);
 if(data.checkpoint_stale)line(labels.stale);
 const c=data.current;if(!c)return;
 line(c.title);line(labels.revision+': '+c.revision);
 line(['scenes','images','clips'].map(k=>labels[k]+': '+c.counts[k]).join(' · '));
 line(labels.active+': '+c.active_total);
 line(c.current_ready_video_ids.length?labels.ready:labels.not_ready);
 const pending=c.tasks.filter(t=>t.status!=='ready');
 line(labels.remaining+': '+(pending.map(t=>t.name).join(', ')||labels.none));
}
async function load(){
 const data=await api('context?'+new URLSearchParams({channel:$('channel').value,series:$('series').value}));
 profile=data.profile||null;
 if(profile){$('recipe').value=profile.recipe;$('project_id').value=profile.project_id;$('pending_request').value=profile.pending_request;}
 else {$('recipe').value='';$('project_id').value='';$('pending_request').value='';}
 display(data);if(data.requires_selection)$('status').textContent=labels.choose;
}
async function listing(){
 $('profiles').replaceChildren(new Option(labels.new,''));
 let offset=0;
 do{const data=await api('context?offset='+offset+'&limit=50');for(const p of data.profiles){const o=new Option(p.channel+(p.series?' / '+p.series:''),p.id);o.dataset.channel=p.channel;o.dataset.series=p.series;$('profiles').add(o);}offset=data.next_offset;}while(offset!==null);
}
$('profiles').onchange=()=>run(async()=>{const o=$('profiles').selectedOptions[0];profile=null;$('channel').value=o.dataset.channel||'';$('series').value=o.dataset.series||'';await load();});
$('load').onclick=()=>run(load);
$('recovery-form').onsubmit=e=>{e.preventDefault();run(async()=>{
 const same=profile&&profile.channel===$('channel').value&&profile.series===$('series').value;
 const data=await api('profile',{revision:same?profile.revision:0,channel:$('channel').value,series:$('series').value,aliases:same?profile.aliases:[],recipe:$('recipe').value,project_id:$('project_id').value,pending_request:$('pending_request').value});
 profile=data.profile;display(data);$('status').textContent=labels.saved;await listing();$('profiles').value=profile.id;
});};
$('copy').onclick=()=>run(async()=>{const text=labels.prompt.replace('{channel}',$('channel').value).replace('{series}',$('series').value);await navigator.clipboard.writeText(text);$('status').textContent=labels.copied;});
run(listing);
