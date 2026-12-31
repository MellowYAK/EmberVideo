'use strict';
const $=id=>document.getElementById(id), labels=JSON.parse($('labels').textContent);
let revision=0;const names=new Intl.DisplayNames([document.documentElement.lang],{type:'language'});for(const o of $('language').options)o.textContent=names.of(o.value);
async function api(path,body){const r=await fetch('/word-avoidance/'+path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Ember-Request':'1'},...(body?{body:JSON.stringify(body)}:{})});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:labels.invalid);return d;}
async function run(fn){try{await fn();}catch(e){$('status').textContent=e.message;}}
function row(rule={term:'',replacement:'',language:'all'}){
 const div=document.createElement('div');div.className='rule';
 for(const key of ['term','replacement','language']){const el=document.createElement(key==='language'?'select':'input');el.dataset.key=key;el.setAttribute('aria-label',labels[key]);if(key==='language'){for(const value of ['all','ru','he','en','ar'])el.add(new Option(value==='all'?labels.all:names.of(value),value));}else{el.placeholder=labels[key];el.maxLength=key==='term'?200:300;}el.value=rule[key];div.append(el);}
 const remove=document.createElement('button');remove.textContent=labels.remove;remove.onclick=()=>div.remove();div.append(remove);$('rules').append(div);
}
$('add').onclick=()=>row();
$('save').onclick=()=>run(async()=>{const rules=[...$('rules').children].map(div=>Object.fromEntries([...div.querySelectorAll('[data-key]')].map(el=>[el.dataset.key,el.value])));const result=await api('policy',{revision,enabled:$('enabled').checked,rules});revision=result.revision;$('status').textContent=labels.saved;});
$('preview').onclick=()=>run(async()=>{const r=await api('preview',{text:$('input').value,language:$('language').value});$('output').value=r.text;$('status').textContent=labels.matches+': '+r.matches.length;});
run(async()=>{const p=await api('policy');revision=p.revision;$('enabled').checked=p.enabled;p.rules.forEach(row);});
