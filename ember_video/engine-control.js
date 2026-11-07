(() => {
 const choice=document.querySelector('#engine-choice'),keep=document.querySelector('#engine-keep'),state=document.querySelector('#engine-state');
 const multiple=document.querySelector('#engine-multiple');
 let loaded=false,working=false;
 async function refresh(){
  if(working||!Object.keys(catalog).length)return;
  try{
   const data=await api('/engines/control');
   if(!loaded){const v=document.querySelector('#engine-voice'),old=v.value;v.replaceChildren(option('',t('engine_base')),...voices.map(x=>option(x.id,voiceLabel(x))));v.value=old;choice.replaceChildren(...data.models.map(m=>{const o=option(m.id,catalog[m.label_key]||m.id);o.disabled=!m.available;return o;}));choice.value=data.default_model;keep.checked=data.keep_warm;multiple.checked=data.allow_multiple;loaded=true;}
   const names=data.cached_models.map(id=>catalog[data.models.find(m=>m.id===id)?.label_key]||id);
   state.textContent=t(data.state==='failed'?'engine_load_failed':data.state==='loading'?'engine_loading':data.pending?'engine_pending':data.busy?'engine_busy':names.length?'engine_cached':'engine_empty').replace('{models}',names.join(', '));
  }catch(error){state.textContent=error.message;}
 }
 async function change(action){working=true;try{await api('/engines/control',{action,model:choice.value,keep_warm:keep.checked,allow_multiple:multiple.checked,voice_id:document.querySelector('#engine-voice').value||null,language:voices.find(v=>v.id===document.querySelector('#engine-voice').value)?.language||'he'});loaded=false;}catch(error){notice(error.message);}finally{working=false;await refresh();}}
 document.querySelector('#engine-load').onclick=()=>change('load');
 document.querySelector('#engine-select').onclick=()=>change('select');
 document.querySelector('#engine-release').onclick=()=>change('release');
 multiple.onchange=()=>change('configure');
 keep.onchange=()=>change('configure');
 setInterval(()=>{if(!document.hidden&&location.hash==='#processing')refresh();},3000);
 window.addEventListener('hashchange',refresh);refresh();
})();
