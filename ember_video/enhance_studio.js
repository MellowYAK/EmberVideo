'use strict';
const $=id=>document.getElementById(id),labels=JSON.parse($('labels').textContent),form=$('enhance-form');
let jobId=sessionStorage.getItem('ember-enhancement-job'),timer,available=false;
let recordings=[];try{recordings=JSON.parse(localStorage.getItem('ember-enhancement-history')||'[]');if(!Array.isArray(recordings))recordings=[];}catch{}
function history(){const select=$('history');select.replaceChildren();for(const row of recordings){const option=document.createElement('option');option.value=row.id;option.textContent=row.name;select.append(option);}select.value=jobId||'';}
function remember(id,name){recordings=[{id,name},...recordings.filter(r=>r.id!==id)].slice(0,100);localStorage.setItem('ember-enhancement-history',JSON.stringify(recordings));history();}
$('history').onchange=()=>setJob($('history').value);history();
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'X-Ember-Request':'1',...(!(body instanceof FormData)&&body?{'Content-Type':'application/json'}:{})},...(body?{body:body instanceof FormData?body:JSON.stringify(body)}:{})});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:labels.failed);return d;}
function controls(busy){$('submit').disabled=busy||!available;$('retry').disabled=busy||!jobId||!available;$('cancel').disabled=!busy;$('retry').hidden=!jobId;$('cancel').hidden=!busy;document.querySelector('.history-label').hidden=!recordings.length;}
function settings(){return {enhance_method:form.elements.method.value,enhance_strength:Number(form.elements.strength.value)/100,enhance_denoise:Number(form.elements.denoise.value)/100,enhance_steps:Number(form.elements.steps.value),enhance_gain:Number(form.elements.gain.value)/100};}
function setJob(id){clearTimeout(timer);jobId=id;history();sessionStorage.setItem('ember-enhancement-job',id);$('results').hidden=true;controls(true);poll();}
async function poll(){clearTimeout(timer);const requested=jobId;try{const s=await api('/jobs/'+requested);if(requested!==jobId)return;$('status').textContent=s.error||labels[s.status]||labels.running;if(s.status==='ready'){if(s.enhancement){for(const [field,key] of Object.entries({method:'enhance_method',strength:'enhance_strength',denoise:'enhance_denoise',steps:'enhance_steps',gain:'enhance_gain'})){form.elements[field].value=field==='method'||field==='steps'?s.enhancement[key]:s.enhancement[key]*100;if(form.elements[field].type==='range')form.elements[field].nextElementSibling.value=form.elements[field].value+'%';}method();}controls(false);$('results').hidden=false;for(const kind of ['original','result']){const url='/jobs/'+jobId+(kind==='original'?'/original':'/audio');$(kind).src=url;$('download-'+kind).href=url;}}else if(['failed','cancelled'].includes(s.status)){controls(false);$('retry').disabled=true;}else{controls(true);timer=setTimeout(poll,2000);}}catch(e){if(requested!==jobId)return;$('status').textContent=e.message;timer=setTimeout(poll,5000);}}
form.onsubmit=async e=>{e.preventDefault();const files=Array.from($('file').files);if(!files.length)return;if(files.length>8){$('status').textContent=labels.batch_limit;return;}controls(true);const spec={mode:'enhance',use_saved:false,...settings()};let first;try{for(const file of files){const data=new FormData();data.append('file',file);data.append('spec',JSON.stringify(spec));const id=(await api('/jobs',data)).id;remember(id,file.name);first||=id;}setJob(first);}catch(e){$('status').textContent=e.message;controls(false);if(first){jobId=first;history();}}};
$('retry').onclick=async()=>{controls(true);try{const name=recordings.find(r=>r.id===jobId)?.name||labels.result;const id=(await api('/enhance/reprocess',{job_id:jobId,...settings()})).id;remember(id,name);setJob(id);}catch(e){$('status').textContent=e.message;controls(false);}};
$('cancel').onclick=async()=>{try{await api('/jobs/'+jobId+'/cancel',{});$('status').textContent=labels.cancelling;}catch(e){$('status').textContent=e.message;}};
for(const input of form.querySelectorAll('input[type=range]'))input.oninput=()=>input.nextElementSibling.value=input.value+'%';
function method(){const active=form.elements.method.value==='enhance';for(const name of ['steps','denoise']){form.elements[name].disabled=!active;form.elements[name].closest('label').hidden=!active;}}
form.elements.method.onchange=method;method();
for(const kind of ['original','result'])$(kind).onplay=()=>$(kind==='original'?'result':'original').pause();
$('file').onchange=()=>{$('filename').textContent=Array.from($('file').files).map(f=>f.name).join(' · ')||labels.empty;};
const drop=$('dropzone');
drop.ondragover=e=>{e.preventDefault();drop.classList.add('drag');};
drop.ondragleave=()=>drop.classList.remove('drag');
drop.ondrop=e=>{e.preventDefault();drop.classList.remove('drag');if(e.dataTransfer.files.length){$('file').files=e.dataTransfer.files;$('file').onchange();}};
let lastPlayer='original';
for(const kind of ['original','result'])$(kind).addEventListener('play',()=>lastPlayer=kind);
$('ab-switch').onclick=()=>{const source=$(lastPlayer),target=$(lastPlayer==='original'?'result':'original');target.currentTime=Math.min(source.currentTime,Number.isFinite(target.duration)?target.duration:source.currentTime);source.pause();target.play().catch(e=>$('status').textContent=labels.failed);};
(async()=>{try{const c=await api('/enhance/capabilities');available=c.available;controls(false);if(!available)$('status').textContent=labels.unavailable;if(jobId)poll();}catch(e){$('status').textContent=e.message;}})();
