// Splits the long studio screens into sub-tabs. It only moves existing fields; their IDs and scripts are unchanged.
window.studioTabs=(()=>{'use strict';
const view=name=>document.querySelector('[data-view="'+name+'"]'),make=(tag,cls)=>{const e=document.createElement(tag);if(cls)e.className=cls;return e;};
const words=(tag,key,cls)=>{const e=make(tag,cls);e.dataset.t=key;e.textContent=t(key);return e;};
const direct=(parent,selector)=>[...parent.children].filter(e=>e.matches(selector));

const fold=(key,...nodes)=>{const box=make('details');box.append(words('summary',key),...nodes.filter(Boolean));return box;};
const go=(key,action,cls)=>{const b=words('button',key,cls);b.type='button';b.onclick=action;return b;};
function studio(){
 const side=$('.voice-settings'),label=e=>e.closest('label'),saved=$('#create').elements.use_saved;
 const favorite=label($('#create-favorite-only')),filters=direct(side,'details').find(d=>d.querySelector('#create-gender'));
 const settings=go('nav_processing',()=>{const id=$('#voice').value;if([...$('#processing-scope').options].some(o=>o.value===id)){$('#processing-scope').value=id;$('#processing-scope').dispatchEvent(new Event('change'));}showView('processing');},'text-button');
 const cleanup=label($('#create').elements.cleanup_override),help=side.querySelector('p[data-t=enhance_help]');
 side.append(fold('advanced',favorite,...direct(filters,'label,p'),label(saved),$('#manual-settings'),cleanup,help),settings);filters.remove();
 const card=$('.result-card'),row=$('#result-history').closest('.row');
 // The newest recording stays in sight; older ones open on request.
 card.append(fold('recent_recordings',row));card.querySelector('.section-title span').remove();
}
function library(){
 const root=view('library'),heading=root.querySelector('.page-heading'),packs=$('#voice-packs'),first=$('.voice-filters'),second=$('#library-language').closest('.row'),label=id=>$('#'+id).closest('label');
 const bar=make('div','hub-actions'),create=heading.querySelector('[data-go=clone]');
 packs.classList.add('packs');bar.append(go('packs_title',()=>{packs.open=!packs.open;}),create);heading.append(bar);
 const extra=[...first.querySelectorAll('button')];
 first.append(label('library-language'),label('favorite-only'));
 const more=fold('shell_more_filters',label('library-gender'),label('voice-category-filter'),label('voice-kind-filter'));more.className='more-filters';first.after(more);second.remove();
 return extra;
}
function clone(extra){
 const form=$('#enroll'),label=name=>form.elements.namedItem(name).closest('label'),upload=form.querySelector('.upload-zone'),submit=form.querySelector('button.primary');
 const sources=make('div','source-pair'),mic=make('div','source-box');mic.append(words('strong','shell_or_record'),$('#record'),$('#record-preview'));sources.append(upload,mic);
 const names=make('div','field-grid');names.append(label('name'),label('language'));
 form.prepend(words('h2','shell_step_recording'),sources,words('h2','shell_step_name'),names,fold('shell_more_options',label('gender'),label('category'),label('mode'),...form.querySelectorAll('details>p')));
 for(const old of direct(form,'details'))if(old.querySelector('summary[data-t=clone_details]'))old.remove();form.append(submit);
 const other=make('div','card other-ways');other.append(words('h2','shell_other_ways'));
 for(const [button,note] of [[extra[0],'shell_mix_note'],[extra[1],'shell_train_note']])if(button){const line=make('div','way');line.append(words('p',note),button);other.append(line);}
 $('.clone-guide').append(other);
}
function rules(area){
 // Word and wanted reading side by side; the text form stays for long lists.
 const box=make('div','rule-table'),rows=make('div','rule-rows'),add=go('shell_rule_add',()=>{line('','');rows.lastChild.querySelector('input').focus();});
 function line(from,to){
  const row=make('div','rule-row');
  for(const [value,key] of [[from,'shell_rule_from'],[to,'shell_rule_to']]){const i=make('input');i.value=value;i.maxLength=100;i.dir='auto';i.setAttribute('aria-label',t(key));i.placeholder=t(key);i.oninput=write;row.append(i);}
  const x=make('button');x.type='button';x.textContent='✕';x.setAttribute('aria-label',t('samples_remove'));x.onclick=()=>{row.remove();write();};row.append(x);rows.append(row);
 }
 function write(){area.value=[...rows.children].map(row=>[...row.querySelectorAll('input')].map(i=>i.value.trim())).filter(([a,b])=>a||b).map(([a,b])=>a+' = '+b).join('\n');area.dispatchEvent(new Event('input',{bubbles:true}));}
 function read(){rows.replaceChildren();for(const text of area.value.split('\n').filter(x=>x.trim())){const at=text.indexOf('=');line(at<0?text:text.slice(0,at).trim(),at<0?'':text.slice(at+1).trim());}if(!rows.children.length)line('','');}
 area.addEventListener('change',read);box.append(rows,add);return {box,read};
}
function slider(field){
 const range=make('input');range.type='range';for(const k of ['min','max','step'])range[k]=field[k];range.setAttribute('aria-hidden','true');range.tabIndex=-1;
 const pair=make('span','slider');field.before(pair);pair.append(range,field);
 range.oninput=()=>{field.value=range.value;field.dispatchEvent(new Event('input',{bubbles:true}));};field.addEventListener('input',()=>range.value=field.value);
 return ()=>range.value=field.value;
}
function processing(){
 const scopeSelect=$('#processing-scope');
 const root=view('processing'),card=direct(root,'.card')[0],form=$('#processing');
 const field=name=>form.elements.namedItem(name).closest('label'),note=key=>form.querySelector('p[data-t="'+key+'"]'),button=key=>form.querySelector('button[data-t="'+key+'"]');
 const group=(...nodes)=>{const box=make('div','field-grid');box.append(...nodes.filter(Boolean));return box;};
 const more=(key,...nodes)=>{const box=make('details');box.append(words('summary',key),...nodes.filter(Boolean));return box;};
 const scope=make('div','card scope-bar');scope.append(scopeSelect.closest('label'));
 const general=make('details');general.append(words('summary','shell_how_it_works'),...direct(card,'p'));scope.append(general);
 const sound=make('div','card'),pauses=make('div','card'),speech=make('div','card'),save=make('div','card save-bar');
 sound.append(group(field('model'),field('quality'),field('speed'),field('expression'),field('cleanup')),more('advanced',group(field('pitch'),field('gain'),field('echo'),field('seed')),note('take_number_note')),more('shell_engine_notes',note('model_note'),note('cosy_note')));
 pauses.append(group(field('phrasing'),field('sentence_pause'),field('comma_pause'),field('paragraph_pause'),field('question_pause'),field('auto_pause_scale')),more('shell_how_it_works',note('phrasing_note'),note('automatic_delivery_note')));
 const script=more('voice_script');for(const e of [...form.children])if(e.matches('#script-example,#script-download,#script-preview,#script-preview-output,p[data-t="voice_script_help"]')||e.querySelector('[name=voice_script],#script-upload,#script-test-text'))script.append(e);
 const words1=rules(form.elements.pronunciations),avoid=make('div','link-line'),avoidLink=$('#processing a[href="/word-avoidance"]'),oldAvoid=avoidLink.closest('p');avoidLink.className='button';
 avoid.append(words('p','shell_avoid_note'),avoidLink);oldAvoid.remove();
 speech.append(field('hebrew_frontend'),words('h3','voice_words'),words1.box,fold('shell_rules_text',field('pronunciations'),field('letter_rules'),note('voice_rules_note')),avoid,fold('voice_instructions',field('instructions'),note('voice_instructions_note'),$('#copy-voice-instructions')),script);

 button('save_processing').classList.add('primary');const unsaved=words('span','shell_unsaved','unsaved'),others=fold('shell_actions',$('#inherit-processing'),$('#restore-baseline'));unsaved.hidden=true;others.className='up-menu';save.append(button('save_processing'),unsaved,others);
 let sliders=[];const refreshForm=()=>{unsaved.hidden=true;sliders.forEach(f=>f());words1.read();};document.addEventListener('ember-processing',refreshForm);form.addEventListener('input',()=>unsaved.hidden=false);form.addEventListener('change',()=>unsaved.hidden=false);
 form.prepend(sound,pauses,speech);form.append(save);
 sliders=['speed','expression','pitch','gain','echo'].map(name=>slider(form.elements[name]));for(const row of direct(form,'.row'))if(!row.children.length)row.remove();
 const profiles=make('div','card'),old=$('#voice-profiles'),pick=key=>old.querySelector('[data-t="'+key+'"]')?.closest('label')||old.querySelector('[data-t="'+key+'"]');
 const make1=fold('shell_profile_new',group(pick('profile_name'),pick('profile_note')),$('#profile-save')),move=fold('shell_voice_move',pick('voice_file_note'),$('#voice-file-save'),pick('voice_file_open'));
 const variant=fold('shell_voice_copy',card.querySelector(':scope>p[data-t="variant_note"]')||general.querySelector('p[data-t="variant_note"]'),$('#variant-name').closest('label'),$('#save-variant'));
 profiles.append(pick('profiles_title'),pick('profiles_intro'),$('#profiles-voice'),$('#profile-list'),$('#profiles-state'),make1,variant,move);old.remove();
 // Without a chosen voice there is nothing to save, so only the file import stays.
 const chosen=()=>{const none=scopeSelect.value==='global';make1.hidden=variant.hidden=none;$('#voice-file-save').hidden=none;};scopeSelect.addEventListener('change',chosen);document.addEventListener('ember-processing',chosen);
 sound.append(fold('edit_recording',general.querySelector('p[data-t="edit_recording_note"]'),$('#recording-history'),$('#process-recording'),$('#refresh-history')));card.querySelector(':scope>h3[data-t="edit_recording"]')?.remove();
 const engine=make('div','card');engine.append($('#engine-control'));
 card.before(scope);root.append(form,profiles,engine);card.remove();
 // The save buttons belong to the three form tabs, so they follow whichever one is open.
 const control=emberShell.tabs(root,'processing',[['shell_tab_sound',[sound]],['shell_tab_pauses',[pauses]],['shell_tab_speech',[speech]],['profiles_title',[profiles]],['engine_control_title',[engine]]],form);
 const follow=()=>save.classList.toggle('shell-off',[sound,pauses,speech].every(e=>e.classList.contains('shell-off')));
 control.bar.addEventListener('click',follow);control.bar.addEventListener('keydown',()=>setTimeout(follow));follow();
 return control;
}
function video(){
 const root=view('video'),[format,timing,captions]=direct(root,'.card'),panel=$('#media-words-panel'),result=$('#media-result');
 const empty=make('div','card empty-step');empty.append(words('p','shell_words_first'));panel.before(empty);
 const control=emberShell.tabs(root,'video',[['shell_step_format',[format]],['shell_step_timing',[timing]],['shell_step_captions',[captions]],['shell_step_produce',[empty,panel,result]]],format);
 const check=()=>{empty.hidden=!panel.hidden||!result.hidden;};check();
 new MutationObserver(changes=>{check();if(changes.some(c=>!c.target.hidden))control.show('shell_step_produce');}).observe(panel,{attributes:true,attributeFilter:['hidden']});
 new MutationObserver(changes=>{check();if(changes.some(c=>!c.target.hidden))control.show('shell_step_produce');}).observe(result,{attributes:true,attributeFilter:['hidden']});
 return control;
}
function social(){
 const root=view('social'),connections=$('#social-connections'),form=$('#social-form'),cards=direct(root,'.card').filter(e=>e!==form),published=$('#social-publications').closest('.card');
 return emberShell.tabs(root,'social',[['social_draft',[form]],['social_projects',[published]],['youtube_manage_title',cards.filter(e=>e!==published)],['shell_tab_accounts',[connections]]],connections);
}
function sounds(){
 const root=view('sounds'),[library,timeline]=direct(root,'.card'),recording=timeline.querySelector('.card');timeline.after(recording);
 return emberShell.tabs(root,'sounds',[['sfx_library',[library]],['sfx_timeline',[timeline]],['sfx_audio_only',[recording]]],library);
}
function tools(){
 // The menu already lists the other tools, so this screen opens the downloader itself.
 toolChooser.hidden=true;youtubeTool.hidden=false;toolBack.hidden=true;
 const [find,form,assets,editor]=direct(youtubeTool,'.card');
 const control=emberShell.tabs(youtubeTool,'tools',[['download_find',[find,form]],['download_assets',[assets,editor]]],find);
 $('#download-form').addEventListener('submit',()=>control.show('download_assets'));
 return control;
}
function connections(){const box=view('connections').querySelector('details');if(box)box.open=true;}
connections();studio();clone(library());applyLanguage();
return {processing:processing(),video:video(),social:social(),sounds:sounds(),tools:tools()};
})();
