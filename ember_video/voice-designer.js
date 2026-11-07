// A small guided workbench; all display text comes from the shared catalogs.
const favoriteFilter=document.createElement('label');
favoriteFilter.innerHTML='<input id="favorite-only" type="checkbox"><span data-t="favorite_only"></span>';
$('.voice-filters').append(favoriteFilter);
const favoriteLibraryRender=renderLibrary;
renderLibrary=function(){favoriteLibraryRender();if($('#favorite-only').checked){let count=0;const rows=voices.filter(v=>($('#library-language').value==='all'||v.language===$('#library-language').value)&&($('#library-gender').value==='all'||voiceGender(v)===$('#library-gender').value));rows.forEach((v,i)=>{const c=$('#voice-cards').children[i];if(c){c.hidden=c.hidden||!v.favorite;if(!c.hidden)count++;}});$('#library-count').textContent=t('library_count').replace('{count}',count);}};
$('#favorite-only').onchange=()=>renderLibrary();
// Existing handlers captured the earlier function; rebind them to the wrapper.
for(const id of ['library-language','library-gender','voice-category-filter'])$('#'+id).onchange=()=>renderLibrary();
$('#voice-search').oninput=()=>renderLibrary();
const createFavorite=document.createElement('label');createFavorite.innerHTML='<input id="create-favorite-only" type="checkbox"><span data-t="favorite_only"></span>';
$('#voice').parentElement.after(createFavorite);
const allVoiceRender=renderVoices;
renderVoices=function(){allVoiceRender();if($('#create-favorite-only').checked){for(const o of [...$('#voice').options])if(!voices.find(v=>v.id===o.value)?.favorite)o.remove();previewVoice();$('#create button[type=submit]').disabled=!$('#voice').options.length;}};
$('#create-favorite-only').onchange=()=>renderVoices();
$('#create-gender').onchange=()=>renderVoices();$('#cross-language').onchange=()=>renderVoices();
$('#create').elements.namedItem('language').removeEventListener('change',allVoiceRender);
$('#create').elements.namedItem('language').addEventListener('change',()=>renderVoices());

const designOpen=document.createElement('button');designOpen.type='button';designOpen.dataset.t='design_open';
$('.voice-filters').append(designOpen);
const designDialog=document.createElement('dialog');designDialog.id='voice-designer';
designDialog.innerHTML='<div class="row"><h2 data-t="design_open"></h2><button id="design-close" type="button" data-t="word_close"></button></div><p data-t="design_help"></p><label><span data-t="voice_name"></span><input id="design-name" maxlength="100" required></label><div class="row"><label><span data-t="language"></span><select id="design-language"><option value="ru" data-t="ru"></option><option value="en" data-t="en"></option></select></label><label><span data-t="gender"></span><select id="design-gender"><option value="male" data-t="gender_male"></option><option value="female" data-t="gender_female"></option><option value="unknown" data-t="gender_unknown"></option></select></label></div><h3 data-t="design_sources"></h3><div id="design-sources"></div><button id="design-add" type="button" data-t="design_add"></button><details><summary data-t="design_import"></summary><label><span data-t="voice_name"></span><input id="design-source-name" maxlength="100"></label><label><span data-t="samples_add"></span><input id="design-upload" type="file" accept="audio/*" multiple></label><button id="design-upload-save" type="button" data-t="design_upload"></button><label><span data-t="design_youtube"></span><input id="design-url" type="url" dir="ltr"></label><button id="design-url-save" type="button" data-t="design_download"></button><p data-t="design_source_help"></p></details><h3 data-t="design_eq"></h3><div id="design-eq" class="row"></div><p data-t="design_eq_help"></p><button id="design-create" type="button" class="primary" data-t="design_create"></button><p id="design-state" role="status"></p><audio id="design-result" controls hidden></audio><a id="design-download" data-t="samples_download" hidden></a><button id="design-edit-result" type="button" data-t="edit" hidden></button>';
document.body.append(designDialog);
for(const band of ['bass','mid','treble']){const label=document.createElement('label');label.innerHTML='<span data-t="design_'+band+'"></span><input id="design-'+band+'" type="range" min="-12" max="12" step="1" value="0"><output></output>';label.querySelector('input').oninput=e=>label.querySelector('output').textContent=t('design_db').replace('{value}',e.target.value);$('#design-eq').append(label);}
let designBusy=false,designResult=null;
function designChoices(){return voices.filter(v=>v.id!=='general');}
function addDesignSource(id=''){
 if($('#design-sources').children.length>=4)return;
 const row=document.createElement('div');row.className='row design-source';
 const select=document.createElement('select');select.setAttribute('aria-label',t('choose_voice'));select.append(...designChoices().map(v=>option(v.id,voiceLabel(v))));if(id)select.value=id;else{const used=[...$('#design-sources').querySelectorAll('select')].map(x=>x.value);const next=designChoices().find(x=>!used.includes(x.id));if(next)select.value=next.id;}
 const weight=document.createElement('input');weight.type='number';weight.min=1;weight.max=100;weight.value=50;weight.setAttribute('aria-label',t('design_weight'));
 const label=document.createElement('label');label.textContent=t('design_weight');label.append(weight);
 const remove=document.createElement('button');remove.type='button';remove.textContent=t('samples_remove');remove.onclick=()=>row.remove();
 row.append(select,label,remove);$('#design-sources').append(row);
}
designOpen.onclick=()=>{if(!$('#design-sources').children.length)addDesignSource();applyLanguage();for(const band of ['bass','mid','treble'])$('#design-'+band).parentElement.querySelector('output').textContent=t('design_db').replace('{value}',$('#design-'+band).value);designDialog.showModal();};
$('#design-close').onclick=()=>designDialog.close();
$('#design-add').onclick=()=>addDesignSource();
designDialog.addEventListener('close',()=>$('#design-result').pause());
function designState(value){$('#design-state').textContent=value;}
async function designTask(fn){if(designBusy)return;designBusy=true;designDialog.querySelectorAll('button,input,select').forEach(x=>x.disabled=true);try{await fn();}catch(e){designState(e.message);}finally{designBusy=false;designDialog.querySelectorAll('button,input,select').forEach(x=>x.disabled=false);}}
async function addedSource(v){await loadVoices();addDesignSource(v.id);designState(t('saved'));}
function sourceName(){const name=$('#design-source-name').value.trim();if(!name)throw Error(t('empty'));return name;}
$('#design-upload-save').onclick=()=>designTask(async()=>{const name=sourceName(),files=[...$('#design-upload').files];if(!files.length)throw Error(t('empty'));const f=new FormData();for(const [k,v] of Object.entries({name,language:$('#design-language').value,gender:$('#design-gender').value,category:'general',mode:'extended'}))f.append(k,v);files.forEach(x=>f.append('file',x,x.name));designState(t('clone_busy'));await addedSource(await api('/voices',f));$('#design-upload').value='';});
$('#design-url-save').onclick=()=>designTask(async()=>{const name=sourceName();designState(t('queued'));const result=await api('/tools/youtube/import',{urls:[$('#design-url').value],mode:'audio',combine:false});const id=result.items[0].id;for(;;){await new Promise(r=>setTimeout(r,2000));const state=await api('/tools/youtube/assets/'+id);if(state.status==='ready')break;if(['failed','cancelled'].includes(state.status))throw Error(t('failed'));}await addedSource(await api('/voice-designer/downloads/'+id,{name,language:$('#design-language').value,gender:$('#design-gender').value}));});
async function pollDesign(id){
 for(;;){await new Promise(r=>setTimeout(r,2000));const state=await api('/voice-designer/jobs/'+id);designState(t(state.status));if(state.status==='failed'){sessionStorage.removeItem('ember-voice-design');throw Error(state.error||t('failed'));}if(state.status==='ready'){sessionStorage.removeItem('ember-voice-design');await loadVoices();designResult=voices.find(v=>v.id===state.voice_id);$('#design-result').src='/voice-designer/jobs/'+id+'/audio';$('#design-result').hidden=false;$('#design-download').href=$('#design-result').src;$('#design-download').hidden=false;$('#design-edit-result').hidden=false;designState(t('design_ready'));break;}}
}
$('#design-create').onclick=()=>designTask(async()=>{const spec={name:$('#design-name').value.trim(),language:$('#design-language').value,gender:$('#design-gender').value,sources:[...$('#design-sources').children].map(row=>({voice_id:row.querySelector('select').value,weight:Number(row.querySelector('input').value)}))};for(const band of ['bass','mid','treble'])spec[band]=Number($('#design-'+band).value);$('#design-result').hidden=true;$('#design-download').hidden=true;$('#design-edit-result').hidden=true;const job=await api('/voice-designer/jobs',spec);sessionStorage.setItem('ember-voice-design',job.id);designState(t('queued'));await pollDesign(job.id);});
$('#design-edit-result').onclick=()=>{if(designResult){designDialog.close();openVoiceEditor(designResult);}};
const pendingDesign=sessionStorage.getItem('ember-voice-design');if(pendingDesign)designTask(()=>pollDesign(pendingDesign));

// Tools landing page keeps the existing downloader intact behind a clear choice.
const toolsView=document.querySelector('[data-view="tools"]');
const youtubeTool=document.createElement('div');youtubeTool.id='youtube-tool';
while(toolsView.firstChild)youtubeTool.append(toolsView.firstChild);
const toolChooser=document.createElement('div');toolChooser.className='card';
toolChooser.innerHTML='<h1 data-t="choose_tool"></h1><div class="row"><button id="tool-youtube" type="button" data-t="tool_youtube"></button><button id="tool-voices" type="button" data-t="design_open"></button></div>';
const toolBack=document.createElement('button');toolBack.type='button';toolBack.dataset.t='tools_back';toolBack.onclick=()=>{youtubeTool.hidden=true;toolChooser.hidden=false;};
youtubeTool.prepend(toolBack);youtubeTool.hidden=true;toolsView.append(toolChooser,youtubeTool);
$('#tool-youtube').onclick=()=>{toolChooser.hidden=true;youtubeTool.hidden=false;};
$('#tool-voices').onclick=()=>designOpen.click();

const sceneBuilderLink=document.createElement("a");sceneBuilderLink.href="/scene-builder";sceneBuilderLink.dataset.t="builder_title";sceneBuilderLink.textContent=t("builder_title");toolChooser.querySelector(".row").append(sceneBuilderLink);

const i2vTool=document.createElement('a');i2vTool.href='/image-video';i2vTool.dataset.t='i2v_title';toolChooser.append(i2vTool);
const t2iTool=document.createElement('a');t2iTool.href='/text-image';t2iTool.dataset.t='t2i_title';toolChooser.append(t2iTool);
