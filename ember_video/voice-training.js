// Local training wizard; the server owns state, revisions and immutable checkpoints.
(()=>{
const dialog=document.createElement('dialog');dialog.id='voice-training';dialog.style.cssText='box-sizing:border-box;width:min(1000px,94vw);max-height:90vh;overflow:auto;border:0;border-radius:18px;padding:24px;box-shadow:0 16px 60px #0004';
dialog.innerHTML=`<div class="row"><h2 data-t="training_title"></h2><button id="vt-close" data-t="word_close"></button></div>
<p data-t="training_intro"></p><p data-t="training_hardware"></p>
<label><span data-t="training_sessions"></span><select id="vt-sessions"></select></label><button id="vt-refresh" data-t="training_refresh"></button>
<details id="vt-new" open><summary data-t="training_new"></summary><label><span data-t="voice_name"></span><input id="vt-name" maxlength="100"></label>
<div class="row"><label><span data-t="language"></span><select id="vt-language"><option value="he" data-t="he"></option><option value="ru" data-t="ru"></option></select></label>
<label><span data-t="model"></span><select id="vt-engine"><option value="auto" data-t="training_engine_auto"></option><option value="cosyvoice3" data-t="model_cosy"></option></select></label><label><span data-t="training_accent"></span><input id="vt-accent" maxlength="200"></label></div>
<label><span data-t="training_source"></span><select id="vt-source"></select></label><button id="vt-create" data-t="training_create"></button></details>
<div id="vt-active" hidden><h3 id="vt-heading"></h3><p id="vt-state" role="status"></p><progress id="vt-progress" max="1" value="0"></progress><p id="vt-error"></p>
<section id="vt-upload"><h3 data-t="training_step1"></h3><p data-t="training_recording_help"></p><input id="vt-files" type="file" accept="audio/*" multiple><button id="vt-add" data-t="samples_add"></button><ul id="vt-sources"></ul><button id="vt-prepare" data-t="training_prepare"></button></section>
<section id="vt-review" hidden><h3 data-t="training_step2"></h3><p data-t="training_review_help"></p><div id="vt-clips"></div><div class="row"><button id="vt-prev" data-t="training_previous"></button><span id="vt-page"></span><button id="vt-next" data-t="training_next"></button></div><button id="vt-save" data-t="training_save_review"></button></section>
<section id="vt-train" hidden><h3 data-t="training_step3"></h3><p data-t="training_train_help"></p><details><summary data-t="training_advanced"></summary><div class="row"><label><span data-t="training_steps"></span><input id="vt-steps" type="number" min="1" max="5000" value="500"></label><label><span data-t="training_minutes"></span><input id="vt-minutes" type="number" min="1" max="480" value="60"></label></div></details><button id="vt-start" data-t="training_start"></button></section>
<button id="vt-cancel" data-t="training_cancel" hidden></button><button id="vt-retry" data-t="training_retry" hidden></button>
<section id="vt-result" hidden><h3 data-t="training_step4"></h3><p data-t="training_result_help"></p><button id="vt-register" data-t="training_register"></button>
<label><span data-t="training_test_text"></span><textarea id="vt-text" rows="3" maxlength="1000"></textarea></label><div class="row"><button id="vt-baseline" data-t="training_baseline"></button><button id="vt-audition" data-t="training_audition"></button></div><p id="vt-audio-state"></p><label><span data-t="training_baseline"></span><audio id="vt-audio-base" controls></audio></label><label><span data-t="training_audition"></span><audio id="vt-audio-trained" controls></audio></label></section></div>`;
document.body.append(dialog);
const open=document.createElement('button');open.dataset.t='training_title';open.type='button';toolChooser.querySelector('.row').append(open);
const libraryOpen=open.cloneNode(true);$('.voice-filters').append(libraryOpen);
// The page may already be translated when this script arrives.
if(catalog&&Object.keys(catalog).length)applyLanguage();
let current=null,clips=[],page=0,timer=null,busy=false;
const path=s=>'/voice-training/sessions/'+current.id+(s?'/'+s:'');
async function task(fn){if(busy)return;busy=true;try{await fn();}catch(e){notice(e.message);}finally{busy=false;}}
async function list(){const rows=await api('/voice-training/sessions');$('#vt-sessions').replaceChildren(option('',t('training_choose')),...rows.map(x=>option(x.id,x.name+' · '+t('training_'+x.status))));if(current)$('#vt-sessions').value=current.id;}
function renderClips(){const box=$('#vt-clips');box.replaceChildren();for(const c of clips.slice(page*10,page*10+10)){
 const card=document.createElement('div');card.className='card';const label=document.createElement('label');const check=document.createElement('input');check.type='checkbox';check.checked=c.included;check.onchange=()=>{c.included=check.checked;current.reviewed=false;$('#vt-start').disabled=true;};label.append(check,document.createTextNode(t('training_include')));
 const audio=document.createElement('audio');audio.controls=true;audio.preload='none';audio.src=path('clips/'+c.id);const text=document.createElement('textarea');text.value=c.text;text.maxLength=1000;text.rows=2;text.setAttribute('aria-label',t('training_transcript'));text.oninput=()=>{c.text=text.value;current.reviewed=false;$('#vt-start').disabled=true;};card.append(label,audio,text);if(current.engine==='cosyvoice3'){const select=document.createElement('select');select.setAttribute('aria-label',t('cosy_style'));select.replaceChildren(...['neutral','happy','sad','angry','tired','bored','sarcastic','curious','surprised','whisper','calm','storytelling','punchline'].map(x=>option(x,t('cosy_style_'+x))));select.value=c.style||'neutral';select.onchange=()=>{c.style=select.value;current.reviewed=false;$('#vt-start').disabled=true;};card.append(select);}box.append(card);
}$('#vt-page').textContent=t('training_page').replace('{page}',page+1).replace('{total}',Math.max(1,Math.ceil(clips.length/10)));$('#vt-prev').disabled=page===0;$('#vt-next').disabled=(page+1)*10>=clips.length;}
function render(){
 $('#vt-active').hidden=false;$('#vt-heading').textContent=current.name;$('#vt-state').textContent=t('training_'+current.status);$('#vt-error').textContent=current.error_key?(catalog['server.video.'+current.error_key]||t('error')):'';
 const p=current.progress||{};$('#vt-progress').value=p.total?p.completed/p.total:0;
 if(p.total)$('#vt-state').textContent+=' · '+t('training_progress').replace('{done}',p.completed).replace('{total}',p.total);
 $('#vt-upload').hidden=current.status!=='draft';$('#vt-review').hidden=current.status!=='review';$('#vt-train').hidden=current.status!=='review';$('#vt-result').hidden=current.status!=='trained';
 $('#vt-start').disabled=!current.reviewed;$('#vt-cancel').hidden=!['preparing','training','queued'].includes(current.status);$('#vt-retry').hidden=!['failed','cancelled','interrupted'].includes(current.status);
 $('#vt-sources').replaceChildren(...current.sources.map(s=>{const li=document.createElement('li');li.textContent=s.name;return li;}));
 $('#vt-register').disabled=!!current.trained_voice_id;$('#vt-audition').disabled=!current.trained_voice_id;$('#vt-baseline').disabled=!current.voice_id;
 if(current.status==='review')renderClips();
}
async function refresh(){if(!current)return;current=await api(path());clips=current.clips||[];render();clearTimeout(timer);if(['preparing','training','queued'].includes(current.status)&&dialog.open)timer=setTimeout(()=>task(refresh),2500);}
async function show(){await loadVoices();$('#vt-source').replaceChildren(option('',t('training_upload_new')),...voices.filter(v=>v.id.startsWith('voice_')).map(v=>option(v.id,voiceLabel(v))));await list();applyLanguage();dialog.showModal();if(current)await refresh();}
open.onclick=libraryOpen.onclick=()=>task(show);$('#vt-close').onclick=()=>dialog.close();dialog.onclose=()=>{clearTimeout(timer);dialog.querySelectorAll('audio').forEach(a=>a.pause());};
$('#vt-refresh').onclick=()=>task(async()=>{await list();await refresh();});$('#vt-sessions').onchange=()=>task(async()=>{if(!$('#vt-sessions').value)return;current={id:$('#vt-sessions').value};page=0;await refresh();$('#vt-new').open=false;});
$('#vt-create').onclick=()=>task(async()=>{current=await api('/voice-training/sessions',{name:$('#vt-name').value,language:$('#vt-language').value,engine:$('#vt-engine').value,accent:$('#vt-accent').value,voice_id:$('#vt-source').value});page=0;await list();await refresh();$('#vt-new').open=false;});
$('#vt-add').onclick=()=>task(async()=>{const f=new FormData();for(const file of $('#vt-files').files)f.append('file',file);await api(path('sources'),f);$('#vt-files').value='';await refresh();});
for(const [id,action] of [['vt-prepare','prepare'],['vt-cancel','cancel'],['vt-retry','retry'],['vt-register','register']])$('#'+id).onclick=()=>task(async()=>{await api(path(action),{});await refresh();if(action==='register')await loadVoices();});
$('#vt-save').onclick=()=>task(async()=>{await api(path('review'),{revision:current.revision,clips:clips.map(c=>({id:c.id,text:c.text,included:c.included,style:c.style||null}))});await refresh();});
$('#vt-start').onclick=()=>task(async()=>{await api(path('train'),{revision:current.revision,steps:Number($('#vt-steps').value),max_minutes:Number($('#vt-minutes').value)});await refresh();});
$('#vt-prev').onclick=()=>{page--;renderClips();};$('#vt-next').onclick=()=>{page++;renderClips();};
async function audition(trained){const text=$('#vt-text').value.trim();if(!text)throw Error(t('empty'));const job=await api('/jobs',(()=>{const f=new FormData();f.append('spec',JSON.stringify({mode:'tts',text,language:current.language,voice:trained?current.trained_voice_id:current.voice_id,model:current.engine,quality:'quality',use_saved:false,speed:1}));return f;})());
 for(;;){await new Promise(r=>setTimeout(r,2000));const state=await api('/jobs/'+job.id);$('#vt-audio-state').textContent=t(state.status);if(state.status==='ready'){const audio=$('#vt-audio-'+(trained?'trained':'base'));audio.src='/jobs/'+job.id+'/audio';break;}if(state.status==='failed')throw Error(t('failed'));}
}
$('#vt-baseline').onclick=()=>task(()=>audition(false));$('#vt-audition').onclick=()=>task(()=>audition(true));
})();
