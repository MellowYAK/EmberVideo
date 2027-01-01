let uiLanguage=(document.cookie.match(/(?:^|; )ember_language=(en|ru|he)/)||[])[1]||'en';
let catalog={},voices=[],recording=null,recorded=null,stream=null,jobId=null;

const $=s=>document.querySelector(s),t=k=>catalog['ui.local_voice.'+k]||catalog['server.video.'+k]||k;

async function api(path,data){const options=data?{method:'POST',headers:{'x-ember-request':'1'},body:data instanceof FormData?data:JSON.stringify(data)}:{};if(data&&!(data instanceof FormData))options.headers['content-type']='application/json';options.headers={...options.headers,'x-ember-language':uiLanguage};const r=await fetch(path,options);if(!r.ok){let body;try{body=await r.json();}catch{}throw Error(typeof body?.detail==='string'?body.detail:t('error'));}return r.json();}

function voiceLabel(v){const name=(v.favorite?'★ ':'')+(v.name||catalog[v.label_key]||v.id);return v.source_voice_id?name+' ("'+v.source_name+'")':name;}

function option(id,name){const o=document.createElement('option');o.value=id;o.textContent=name;return o;}

let noticeTimer;function notice(value){const el=$('#status');el.textContent=value;el.hidden=!value;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>el.hidden=true,7000);}

function renderVoices(){
 const select=$('#voice'),previous=select.value,language=$('#create').elements.namedItem('language').value;
 select.replaceChildren();
 const folders=new Map();
 for(const v of voices.filter(v=>(select.form.elements.mode.value==='convert'||!v.language||v.language===language||$('#cross-language').checked)&&($('#create-gender').value==='all'||voiceGender(v)===$('#create-gender').value))){let place=select;if(v.group){place=folders.get(v.group);if(!place){place=document.createElement('optgroup');place.label=v.group.split('/').join(' / ');folders.set(v.group,place);select.append(place);}}place.append(option(v.id,(v.variation?variationName(v)+' \u00b7 ':'')+(voiceLabel(v))+' \u00b7 '+(catalog['ui.voice.'+v.category]||'')));}
 if([...select.options].some(v=>v.value===previous))select.value=previous;
 previewVoice();
 $('#create button[type=submit]').disabled=!select.options.length;
}
// Known moods are shown in the interface language; other variation names stay as written.
function variationName(v){return catalog['ui.local_voice.cosy_style_'+(v.variation||'').toLowerCase()]||v.variation||'';}
function voiceGender(v){return v.gender||(['adult_female','young_female','elder_female'].includes(v.category)?'female':['adult_male','young_male','elder_male'].includes(v.category)?'male':'unknown');}
// Stored names end with a language mark (ru, en, heb, with f for a trained voice). It is shown apart, never removed.
function voiceTitle(target,v){
 const full=voiceLabel(v),mark=full.match(/^(.*?[^\s])(ru|en|heb|ar)(f?)$/);
 const name=document.createElement('bdi');name.textContent=mark?mark[1]:full;target.replaceChildren(name);
 if(mark){const code=document.createElement('small');code.textContent=mark[2]+mark[3];target.append(' ',code);}
}
const player=document.createElement('div');player.className='library-player';player.hidden=true;
player.innerHTML='<strong></strong><audio controls></audio><button type="button">✕</button>';
function playVoice(v){
 const audio=player.querySelector('audio'),same=player.dataset.voice===v.id;
 if(same&&!audio.paused){audio.pause();return;}
 if(!same){player.dataset.voice=v.id;player.querySelector('strong').textContent=voiceLabel(v);audio.src='/voices/'+v.id+'/reference';}
 player.hidden=false;audio.play().catch(()=>notice(t('error')));
}
function markPlaying(){const audio=player.querySelector('audio');for(const b of document.querySelectorAll('.voice-play')){const on=!audio.paused&&b.closest('article').dataset.voice===player.dataset.voice;b.textContent=on?'❚❚':'▶';b.closest('article').classList.toggle('playing',on);}}
for(const name of ['play','pause','ended'])player.querySelector('audio').addEventListener(name,markPlaying);
player.querySelector('button').onclick=()=>{player.querySelector('audio').pause();player.hidden=true;};
$('[data-view=library]').append(player);
// Every filter and every refresh goes through this one function; voice-library.js draws the cards.
function renderLibrary(){globalThis.paintLibrary?.();}
$('#library-language').onchange=renderLibrary;$('#library-gender').onchange=renderLibrary;
$('#create-gender').onchange=renderVoices;$('#cross-language').onchange=renderVoices;
function previewVoice(){const v=voices.find(v=>v.id===$('#voice').value);const audio=$('#voice-reference');audio.pause();audio.hidden=!v;if(!audio.hidden)audio.src='/voices/'+v.id+'/reference';else audio.removeAttribute('src');if(typeof processingData!=='undefined')updateEffective();}
async function loadVoices(){
 voices=await api('/voices');$('#dialogue-speaker').replaceChildren(...voices.map(v=>option(v.id,voiceLabel(v))));renderVoices();renderLibrary();$('#edit-voice').replaceChildren();
 for(const v of voices.filter(v=>v.id!=='general'))$('#edit-voice').append(option(v.id,voiceLabel(v)));
 const categories=await api('/voice-categories');
 for(const select of document.querySelectorAll('.categories')){select.replaceChildren();for(const v of categories)select.append(option(v.id,catalog[v.label_key]));}editSelection();if(typeof processingData!=='undefined')await loadProcessing();syncApiVoices();
}
$('#voice').onchange=previewVoice;
$('#create').elements.namedItem('language').addEventListener('change',renderVoices);

function editSelection(){const v=voices.find(v=>v.id===$('#edit-voice').value);$('#edit-name').value=v?.name||catalog[v?.label_key]||'';$('#edit-category').value=v?.category||'general';$('#edit-language').value=v?.language||'he';$('#edit-gender').value=v?voiceGender(v):'unknown';}

$('#edit-voice').onchange=editSelection;

$('#edit').onsubmit=async e=>{e.preventDefault();try{await api('/voices/'+$('#edit-voice').value,{name:$('#edit-name').value,category:$('#edit-category').value,language:$('#edit-language').value,gender:$('#edit-gender').value});await loadVoices();notice(t('saved'));}catch(err){notice(err.message);}};

$('#record').onclick=async()=>{if(recording?.state==='recording'){recording.stop();return;}try{stream=await navigator.mediaDevices.getUserMedia({audio:true});const parts=[];recording=new MediaRecorder(stream);recording.ondataavailable=e=>parts.push(e.data);recording.onstop=()=>{recorded=new Blob(parts,{type:recording.mimeType});$('#record-preview').src=URL.createObjectURL(recorded);$('#record-preview').hidden=false;stream.getTracks().forEach(t=>t.stop());$('#record').textContent=t('record');notice(t('recorded'));};recording.start();$('#record').textContent=t('stop_record');notice(t('recording'));}catch{notice(t('mic_error'));}};

$('#enroll').onsubmit=async e=>{e.preventDefault();const button=e.target.querySelector('button:not([type])'),f=new FormData(e.target),files=[...$('#reference').files];if(!files.length&&recorded)files.push(recorded);if(!files.length){notice(t('empty'));return;}if(files.length>20){notice(t('reference_count'));return;}for(const file of files)f.append('file',file,file.name||'reference.webm');button.disabled=true;notice(t('clone_busy'));try{const v=await api('/voices',f);await api('/processing',{scope:v.id,settings:{quality:'quality'}});await loadVoices();$('#create').elements.language.value=v.language;$('#create-gender').value='all';renderVoices();$('#voice').value=v.id;previewVoice();showView('studio');notice(t('clone_ready'));}catch(err){notice(err.message);}finally{button.disabled=false;}};

$('#create').onsubmit=async e=>{e.preventDefault();if(activeStatus&&['queued','running','cancelling'].includes(activeStatus.status))return;activeStatus={status:'queued'};$('#job-progress').hidden=true;const values=Object.fromEntries(new FormData(e.target));for(const k of ['speed','pitch','expression'])values[k]=Number(values[k]);values.use_saved=e.target.elements.use_saved.checked;if(!values.cleanup_override)delete values.cleanup_override;if(values.hebrew_profile===hebrewPreset)delete values.hebrew_profile; // Unchanged: the voice settings apply.
try{values.pronunciations=pronunciationRules();}catch(err){activeStatus=null;$('#result-status').textContent=err.message;$('#result-status').classList.add('result-error');notice(err.message);return;}const file=values.file;delete values.file;const data=new FormData();data.append('spec',JSON.stringify(values));if(file?.size)data.append('file',file);try{const r=await api('/jobs',data);jobId=r.id;sessionStorage.setItem('ember-voice-job',jobId);activeStatus={status:'queued'};notice(t('queued'));$('#result').hidden=true;$('#download').hidden=true;$('#transcript').hidden=true;$('#empty-result').hidden=true;poll();}catch(err){activeStatus=null;$('#create button[type=submit]').disabled=false;$('#result-status').textContent=err.message;$('#result-status').classList.add('result-error');notice(err.message);}};

let activeStatus=null;
function renderProgress(){
 const r=activeStatus;if(!r)return;$('#create button[type=submit]').disabled=['queued','running','cancelling'].includes(r.status);
 $('#job-progress').hidden=false;$('#cancel-job').hidden=!['queued','running','cancelling'].includes(r.status);$('#cancel-job').disabled=r.status==='cancelling';
 const bar=$('#progress-bar');bar.hidden=['failed','cancelled'].includes(r.status);if(Number.isFinite(r.fraction))bar.value=r.fraction;else bar.removeAttribute('value');
 const elapsed=['ready','failed','cancelled'].includes(r.status)?(r.elapsed||0):r.started_at?Date.now()/1000-r.started_at:0;
 const eta=Number.isFinite(r.eta_seconds)?Math.max(0,r.eta_seconds-(Date.now()/1000-(r.updated_at||Date.now()/1000))):null;
 const pieces=[t('elapsed').replace('{seconds}',Math.max(0,Math.round(elapsed)))];
 if(r.status==='running')pieces.push(eta!==null&&eta>0?t('eta').replace('{seconds}',Math.ceil(eta)):t('estimating'));
 if(r.status==='running'&&Number.isFinite(r.fraction))pieces.push(t('progress').replace('{percent}',Math.round(r.fraction*100)));
 if(r.total)pieces.push(t('chunks').replace('{done}',r.completed||0).replace('{total}',r.total));
 if(r.tokens)pieces.push(t('tokens').replace('{count}',r.tokens));
 $('#result-status').textContent=r.status==='failed'?(catalog[r.error_key]||t('failed')):t(r.status);$('#result-status').classList.toggle('result-error',r.status==='failed');
 $('#progress-details').textContent=pieces.join(' \u00b7 ');
 notice(r.status==='running'?t('stage_'+(r.stage||'loading_runtime')):t(r.status));
}
setInterval(()=>{if(activeStatus&&['queued','running','cancelling'].includes(activeStatus.status))renderProgress();},500);
async function poll(){const requestedId=jobId;try{const result=await api('/jobs/'+requestedId);if(requestedId!==jobId)return;$('#retry-status').hidden=true;activeStatus=result;renderProgress();$('#download-original').hidden=!result.original_audio;if(result.original_audio)$('#download-original').href='/jobs/'+requestedId+'/original';if(result.status==='ready'){$('#empty-result').hidden=true;loadHistory();if(result.audio){$('#result').src='/jobs/'+requestedId+'/audio';$('#result').hidden=false;$('#download').href=$('#result').src;$('#download').hidden=false;}else{$('#transcript').value=result.text;$('#transcript').hidden=false;}return;}if(['failed','cancelled'].includes(result.status))return;setTimeout(poll,500);}catch(err){if(requestedId!==jobId)return;$('#result-status').textContent=t('status_unavailable');$('#result-status').classList.add('result-error');$('#retry-status').hidden=false;}}

async function services(){const state=await api('/services');$('#services').replaceChildren();for(const [name,value] of Object.entries(state)){const row=document.createElement('div'),label=document.createElement('span');label.textContent=t(name)+': '+t(value.running?'running_service':'stopped_service');row.append(label);for(const action of (name==='voice_service'?[]:[value.running?'stop':'start'])){const b=document.createElement('button');b.textContent=t(action);b.onclick=async()=>{try{await api('/services/'+name+'/'+action,{});await services();}catch(err){notice(err.message);}};row.append(b);}$('#services').append(row);}}

$('#refresh').onclick=()=>services().catch(e=>notice(e.message));

(async()=>{catalog=await api('/catalog');applyLanguage();showView(location.hash.slice(1)||'home');$('#create textarea').value=localStorage.getItem('ember-voice-draft')||'';$('#pronunciation-rules').value=localStorage.getItem('ember-voice-pronunciations')||'';await loadVoices();await loadProcessing();await loadHistory();try{const saved=JSON.parse(localStorage.getItem('ember-voice-defaults')||'{}');if(saved.language)$('#create').elements.namedItem('language').value=saved.language;renderVoices();for(const key of preferenceKeys){if(saved[key]!==undefined&&key!=='language')$('#create').elements.namedItem(key).value=saved[key];}}catch{}renderVoices();updateMode();updateEffective();updateCharCount();await initWorkspace();if(location.hash==='#tools')await loadDownloadTools();await services();jobId=sessionStorage.getItem('ember-voice-job');if(jobId)poll();})().catch(e=>notice(e.message));




const preferenceKeys=['model','language','voice','quality','speed','pitch','expression'];
$('#create').addEventListener('change',()=>{const values={};for(const key of preferenceKeys)values[key]=$('#create').elements.namedItem(key).value;localStorage.setItem('ember-voice-defaults',JSON.stringify(values));});


let processingData={global:{},voices:{}};
const processingKeys=['cleanup','voice_script','instructions','pronunciations','letter_rules','model','hebrew_frontend','phrasing','quality','speed','pitch','expression','gain','echo','sentence_pause','comma_pause','auto_pause_scale','paragraph_pause','question_pause','seed'];
const processingDefaults={cleanup:'off',voice_script:'',instructions:'',pronunciations:{},letter_rules:{},model:'chatterbox',hebrew_frontend:'dicta',phrasing:'legacy',quality:'fast',speed:1,pitch:0,expression:.5,gain:1,echo:0,sentence_pause:.16,comma_pause:0,auto_pause_scale:1,paragraph_pause:.8,question_pause:.6,seed:0};
function processingValues(){const form=$('#processing');return Object.fromEntries(processingKeys.map(k=>[k,['pronunciations','letter_rules'].includes(k)?parseVoiceRules(form.elements[k].value):['cleanup','voice_script','instructions','model','quality','hebrew_frontend','phrasing'].includes(k)?form.elements[k].value:Number(form.elements[k].value)]));}
function showProcessing(){const id=$('#processing-scope').value,values={...processingDefaults,...processingData.global,...processingData.voices?.[id]};for(const k of processingKeys)$('#processing').elements[k].value=['pronunciations','letter_rules'].includes(k)?Object.entries(values[k]||{}).map(([a,b])=>a+' = '+b).join('\n'):values[k];$('#inherit-processing').disabled=id==='global';showHebrewProcessing();document.dispatchEvent(new Event('ember-processing'));}
async function loadProcessing(){processingData=await api('/processing');const scope=$('#processing-scope'),previous=scope.value;scope.replaceChildren(option('global',t('all_audio')));for(const v of voices)scope.append(option(v.id,voiceLabel(v)));if([...scope.options].some(o=>o.value===previous))scope.value=previous;showProcessing();updateEffective();}
$('#processing-scope').onchange=showProcessing;
$('#processing').onsubmit=async e=>{e.preventDefault();try{processingData=await api('/processing',{scope:$('#processing-scope').value,settings:processingValues()});showProcessing();notice(t('saved'));await loadProfiles();}catch(e){notice(e.message);}};
$('#inherit-processing').onclick=async()=>{try{processingData=await api('/processing',{scope:$('#processing-scope').value,settings:null});showProcessing();notice(t('saved'));await loadProfiles();}catch(e){notice(e.message);}};
const shortName=r=>{const name=(r.name||r.id).replace(/\s+/g,' ');return (name.length>60?name.slice(0,60)+'…':name)+(r.duration?' · '+Math.round(r.duration)+'″':'');};
async function loadHistory(){const rows=await api('/jobs');$('#recording-history').replaceChildren(...rows.map(r=>option(r.id,shortName(r))));$('#process-recording').disabled=!rows.length;const previous=$('#result-history').value;$('#result-history').replaceChildren(...rows.map(r=>option(r.id,shortName(r))));if(rows.some(r=>r.id===previous))$('#result-history').value=previous;$('#open-recording').disabled=!rows.length;}
$('#refresh-history').onclick=()=>loadHistory().catch(e=>notice(e.message));
$('#process-recording').onclick=async()=>{try{const id=$('#recording-history').value;if(!id)return;const r=await api('/jobs/'+id+'/edit',processingValues());jobId=r.id;sessionStorage.setItem('ember-voice-job',jobId);activeStatus={status:'queued'};$('#result').hidden=true;poll();}catch(e){notice(e.message);}};

// Hebrew reading profiles: A reads every sentence alone, B (default) connects sentences.
const hebrewProfiles={B:{hebrew_frontend:'phonikud',phrasing:'narrative',quality:'quality'},A:{hebrew_frontend:'dicta',phrasing:'legacy',quality:'fast'}};
const hebrewProfileOf=values=>values.phrasing==='legacy'?'A':'B';
function showHebrewProcessing(){const id=$('#processing-scope').value,hebrew=voices.find(v=>v.id===id)?.language==='he',f=$('#processing').elements,select=$('#processing-hebrew-profile');$('#processing-hebrew').hidden=!(id==='global'||hebrew)||f.model.value!=='chatterbox';select.disabled=!hebrew;select.value=hebrew?hebrewProfileOf({phrasing:f.phrasing.value}):'B';$('#processing-hebrew [data-t=hebrew_profile_general]').hidden=hebrew;}
$('#processing-hebrew-profile').onchange=e=>{const f=$('#processing').elements;for(const [k,v] of Object.entries(hebrewProfiles[e.target.value]||{})){f[k].value=v;f[k].dispatchEvent(new Event('change',{bubbles:true}));}};
$('#processing').addEventListener('change',e=>{if(e.target!==$('#processing-hebrew-profile'))showHebrewProcessing();});
let hebrewChoice='',hebrewPreset='B';
// Follow the chosen voice until the user picks a profile for this recording.
function showHebrewCreate(values){const f=$('#create').elements,key=[f.voice.value,f.language.value,f.use_saved.checked,JSON.stringify(processingData)].join('|'),select=f.hebrew_profile,shown=f.language.value==='he'&&f.mode.value==='tts'&&(values.model||'chatterbox')==='chatterbox';$('#create-hebrew').hidden=!shown;select.disabled=!shown;if(key!==hebrewChoice){hebrewChoice=key;select.value=hebrewPreset=f.use_saved.checked&&processingData.voices?.[f.voice.value]?hebrewProfileOf(values):'B';}return shown&&f.use_saved.checked&&select.value!==hebrewPreset?hebrewProfiles[select.value]:{};}
$('#restore-baseline').onclick=async()=>{try{await api('/processing/restore-baseline',{});processingData=await api('/processing');showProcessing();notice(t('saved'));await loadProfiles();}catch(e){notice(e.message);}};

function showView(name){if(!document.querySelector('[data-view="'+name.replace(/[^a-z]/g,'')+'"]'))name='home';for(const view of document.querySelectorAll('[data-view]'))view.hidden=view.dataset.view!==name;for(const button of document.querySelectorAll('[data-route]')){if(button.dataset.route===name)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');}if(location.hash!=='#'+name)history[location.hash?'pushState':'replaceState'](null,'','#'+name);window.emberShell?.sync();window.scrollTo({top:0});}
document.querySelectorAll('[data-route],[data-go]').forEach(b=>b.onclick=()=>showView(b.dataset.route||b.dataset.go));window.addEventListener('hashchange',()=>showView(location.hash.slice(1)));
function updateMode(){renderVoices();const mode=$('#create').elements.mode.value;$('#text-input').hidden=mode!=='tts';$('#pronunciation-tools').hidden=mode!=='tts';$('#source-input').hidden=mode==='tts';$('#create').elements.file.required=mode!=='tts';$('#char-count').hidden=mode!=='tts';updateEffective();}
$('#create').elements.mode.addEventListener('change',updateMode);
function updateCharCount(){$('#char-count').textContent=t('chars').replace('{count}',$('#create').elements.text.value.length);}
$('#create').elements.text.addEventListener('input',()=>{updateCharCount();localStorage.setItem('ember-voice-draft',$('#create').elements.text.value);});
function updateEffective(){const saved=$('#create').elements.use_saved.checked;$('#manual-settings').hidden=saved;const values=saved?{...processingDefaults,...processingData.global,...processingData.voices?.[$('#voice').value]}:Object.fromEntries(new FormData($('#create')));Object.assign(values,showHebrewCreate(values));$('#effective-settings').textContent=t(({qwen3_1_7b:'model_qwen',espeech_ru:'model_espeech',cosyvoice3:'model_cosy'})[values.model]||'model_chatterbox')+' · '+t('settings_summary').replace('{quality}',t({quality:'quality_mode',fast:'fast',super_fast:'super_fast',ultra_fast:'ultra_fast'}[values.quality])).replace('{speed}',values.speed).replace('{echo}',values.echo||0);}
$('#create').addEventListener('change',updateEffective);
function pronunciationRules(){const rules={};for(const line of $('#pronunciation-rules').value.split('\n').filter(s=>s.trim())){const split=line.indexOf('=');if(split<1)throw Error(t('pronunciation_invalid'));const key=line.slice(0,split).trim(),value=line.slice(split+1).trim();if(!key||!value||key.length>100||value.length>100||/[\[\]]/.test(key+value))throw Error(t('pronunciation_invalid'));rules[key]=value;}if(Object.keys(rules).length>32)throw Error(t('pronunciation_invalid'));return rules;}
function syncApiVoices(){const previous=$('#api-voice').value;$('#api-voice').replaceChildren(...voices.map(v=>option(v.id,voiceLabel(v))));if(voices.some(v=>v.id===previous))$('#api-voice').value=previous;updateApi();}
function updateApi(){const id=$('#api-voice').value||'general',voice=voices.find(v=>v.id===id);const spec=JSON.stringify({text:t('sample_'+(voice?.language||'en')),language:voice?.language||'en',voice:id,use_saved:true});$('#api-example').textContent=String.raw`import json, time, urllib.request

base = "http://127.0.0.1:8890"
spec = json.loads(${JSON.stringify(spec)})
boundary = "EmberVoiceBoundary"
body = ("--" + boundary + "\r\n"
    + 'Content-Disposition: form-data; name="spec"\r\n\r\n'
    + json.dumps(spec) + "\r\n--" + boundary + "--\r\n").encode()
request = urllib.request.Request(base + "/jobs", data=body, headers={
    "Content-Type": "multipart/form-data; boundary=" + boundary,
    "x-ember-request": "1"
})
job = json.load(urllib.request.urlopen(request))["id"]
while True:
    state = json.load(urllib.request.urlopen(base + "/jobs/" + job))
    if state["status"] == "failed":
        raise RuntimeError(state.get("error", state["status"]))
    if state["status"] == "ready":
        break
    time.sleep(1)
with urllib.request.urlopen(base + "/jobs/" + job + "/audio") as response:
    with open("speech.wav", "wb") as output:
        output.write(response.read())`;}
$('#api-voice').onchange=updateApi;$('#copy-api').onclick=async()=>{try{await navigator.clipboard.writeText($('#api-example').textContent);notice(t('copied'));}catch{notice(t('error'));}};

$('#pronunciation-rules').addEventListener('input',()=>localStorage.setItem('ember-voice-pronunciations',$('#pronunciation-rules').value));
document.addEventListener('play',event=>{if(event.target.tagName==='AUDIO')for(const audio of document.querySelectorAll('audio'))if(audio!==event.target)audio.pause();},true);

function applyLanguage(){document.documentElement.lang=uiLanguage;document.documentElement.dir=uiLanguage==='he'?'rtl':'ltr';document.title=t('title');document.querySelectorAll('[data-t]').forEach(e=>e.textContent=t(e.dataset.t));document.querySelectorAll('[data-placeholder]').forEach(e=>e.placeholder=t(e.dataset.placeholder));document.querySelectorAll('[data-aria]').forEach(e=>e.setAttribute('aria-label',t(e.dataset.aria)));$('#ui-language').value=uiLanguage;}
$('#ui-language').onchange=async e=>{const next=e.target.value;const saved=[...document.querySelectorAll('input:not([type=file]),textarea,select:not(#ui-language)')].map(el=>({el,value:el.value,checked:el.checked}));syncProject();try{const nextCatalog=await api('/catalog?lang='+next);uiLanguage=next;catalog=nextCatalog;document.cookie='ember_language='+next+';path=/;max-age=31536000;SameSite=Strict';applyLanguage();await loadVoices();await loadHistory();renderProject();await services();for(const item of saved){item.el.value=item.value;if(item.checked!==undefined)item.el.checked=item.checked;}renderLibrary();updateEffective();updateCharCount();renderProgress();if(recording?.state==='recording')$('#record').textContent=t('stop_record');}catch(err){notice(err.message);}};

$('#retry-status').onclick=()=>poll();

$('#refresh-results').onclick=()=>loadHistory().catch(e=>notice(e.message));
$('#open-recording').onclick=()=>{const id=$('#result-history').value;if(!id)return;$('#empty-result').hidden=true;$('#transcript').hidden=true;$('#result').src='/jobs/'+id+'/audio';$('#result').hidden=false;$('#download').href=$('#result').src;$('#download').hidden=false;if(!activeStatus||!['running','queued'].includes(activeStatus.status)){jobId=id;sessionStorage.setItem('ember-voice-job',id);poll();}};

$('#cancel-job').onclick=async()=>{if(!jobId)return;$('#cancel-job').disabled=true;try{await api('/jobs/'+jobId+'/cancel',{});activeStatus={...activeStatus,status:'cancelling'};renderProgress();}catch(error){$('#cancel-job').disabled=false;notice(error.message);}};

function parseVoiceRules(value){const rules={};for(const line of value.split('\n').filter(x=>x.trim())){const at=line.indexOf('=');if(at<1)throw Error(t('pronunciation_invalid'));const a=line.slice(0,at).trim(),b=line.slice(at+1).trim();if(!a||!b||a.length>100||b.length>100||/[\[\]]/.test(a+b))throw Error(t('pronunciation_invalid'));rules[a]=b;}if(Object.keys(rules).length>32)throw Error(t('pronunciation_invalid'));return rules;}
$('#copy-voice-instructions').onclick=async()=>{try{const f=$('#processing');const text=[t('voice_instructions'),f.elements.instructions.value,t('voice_words'),f.elements.pronunciations.value,t('voice_letters'),f.elements.letter_rules.value,t('voice_script'),f.elements.voice_script.value,t('voice_script_help')].join('\n');await navigator.clipboard.writeText(text);notice(t('saved'));}catch(e){notice(e.message);}};
$('#save-variant').onclick=async()=>{const source=$('#processing-scope').value;if(source==='global'){notice(t('variant_choose'));return;}try{const name=$('#variant-name').value.trim();if(!name){notice(t('empty'));return;}const v=await api('/voices/'+source+'/variant',{name,settings:processingValues()});await loadVoices();$('#processing-scope').value=v.id;showProcessing();notice(t('saved'));}catch(e){notice(e.message);}};

$('#script-example').onclick=()=>{$('#processing').elements.voice_script.value=t('voice_script_example');};
$('#script-upload').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>64000)throw Error(t('voice_script_invalid'));const value=await f.text();if(value.length>16000)throw Error(t('voice_script_invalid'));JSON.parse(value);$('#processing').elements.voice_script.value=value;}catch(err){notice(t('voice_script_invalid'));}};
$('#script-download').onclick=()=>{const value=$('#processing').elements.voice_script.value;const url=URL.createObjectURL(new Blob([value],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='voice-script.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$('#script-preview').onclick=async()=>{try{const result=await api('/pronunciation/preview',{text:$('#script-test-text').value,settings:processingValues()});$('#script-preview-output').value=result.text;}catch(error){notice(error.message);}};

$('#insert-speaker').onclick=()=>{const voice=$('#dialogue-speaker').value;if(!voice)return;const speed=$('#dialogue-speed').value,volume=$('#dialogue-volume').value;if((speed!==''&&(!Number.isFinite(Number(speed))||Number(speed)<70||Number(speed)>150))||volume===''||!Number.isFinite(Number(volume))||Number(volume)<0||Number(volume)>200){notice(t('dialogue_settings_invalid'));return;}const tag='[voice='+voice+(speed===''?'':'|speed='+Number(speed)/100)+'|volume='+Number(volume)/100+']\n';const field=$('#create').elements.text;field.setRangeText(tag,field.selectionStart,field.selectionEnd,'end');field.dispatchEvent(new Event('input',{bubbles:true}));field.focus();};
