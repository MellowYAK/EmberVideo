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
 const group=make('div','field-grid');group.append(label('library-gender'),label('voice-category-filter'),label('voice-kind-filter'),label('voice-tag-filter'));const more=fold('shell_more_filters',group);more.className='more-filters';first.after(more);second.remove();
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
 const general=make('details');general.append(words('summary','shell_how_voice'),...direct(card,'p'));scope.append(general);
 const sound=make('div','card'),pauses=make('div','card'),speech=make('div','card'),save=make('div','card save-bar');
 sound.append($('#processing-hebrew'),group(field('model'),field('quality'),field('speed'),field('expression'),field('cleanup')),more('advanced',group(field('pitch'),field('gain'),field('echo'),field('seed')),note('take_number_note')),more('shell_engine_notes',note('model_note'),note('cosy_note')));
 pauses.append(group(field('phrasing'),field('sentence_pause'),field('comma_pause'),field('paragraph_pause'),field('question_pause'),field('auto_pause_scale')),more('shell_how_pauses',note('phrasing_note'),note('automatic_delivery_note')));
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
const field=id=>$('#'+id).closest('label'),row=(...nodes)=>{const box=make('div','row');box.append(...nodes.filter(Boolean));return box;};
const card=(key,...nodes)=>{const box=make('div','card');if(key)box.append(words('h2',key));box.append(...nodes.filter(Boolean));return box;};
// The note shows only while the list before it has nothing in it.
const none=(list,key)=>{const p=words('p',key,'empty-note');list.after(p);return p;};
const head=(box,...actions)=>{const line=make('div','card-head'),title=box.querySelector('h2');title.before(line);line.append(title,...actions);};
// Script, editor and export are three steps of one project.
function flow(root,current){
 const bar=make('nav','flow');
 for(const [key,action] of [['shell_flow_script',()=>showView('scenes')],['shell_flow_editor',()=>{location.href='/scene-builder'+(project?.id?'?project='+project.id:'');}],['shell_flow_export',()=>showView('video')]]){const b=go(key,action);if(key===current)b.setAttribute('aria-current','step');bar.append(b);}
 root.querySelector('.page-heading').after(bar);
}
function scenes(){
 const root=view('scenes'),heading=root.querySelector('.page-heading'),bar=root.querySelector('.project-toolbar'),info=bar.nextElementSibling,fields=$('#scene-fields');
 heading.querySelector('.eyebrow').remove();heading.querySelector('[data-t=media_scene_note]').remove();root.querySelector(':scope>p[data-t=media_storage]').remove();
 const panel=make('dialog');panel.id='project-panel';const close=go('project_close',()=>panel.close(),'primary'),tools=row(bar.querySelector('[data-manage-projects]'),$('#project-refresh'));
 const materials=info.querySelector('details'),outputs=info.querySelector('h3'),identity=field('project-identity'),note=info.querySelector('[data-t=project_shared_note]');
 info.className='';info.prepend(outputs,$('#project-outputs'),$('#project-approved-status'),materials);info.append(fold('shell_details',identity,note));
 panel.append(words('h2','shell_project_panel'),tools,info,close);document.body.append(panel);window.addEventListener('hashchange',()=>panel.close());
 bar.append($('#project-new'),go('shell_project_panel',()=>panel.showModal()),$('#project-save'));bar.querySelector('label').after(field('project-title'));
 flow(root,'shell_flow_script');
 const [text,picture,sound,motion,ideas]=['text','picture','sound','motion','ideas'].map(()=>make('div')),actions=$('#scene-up').closest('.row'),clip=[$('#scene-clip-start').closest('.row'),$('#scene-clip-end').closest('.row')];
 const layers=direct(fields,'section.card')[0],stock=$('#stock-query').closest('details'),caption=$('#scene-caption-style').closest('details'),review=fields.querySelector('[data-t=stock_review_note]');
 text.append(field('scene-title'),field('scene-script'),$('#scene-duration').closest('.row'));
 const shown=make('div','scene-shown');shown.append($('#scene-clip-preview'),$('#scene-preview'));
 const choose=make('div');choose.append(field('scene-asset'),field('scene-clip'),fold('shell_clip_settings',...clip,$('#stock-inspect'),review,$('#stock-sheet'),$('#stock-review-state')),stock);picture.className='scene-picture';picture.append(shown,choose);
 // All subtitle choices of a scene share one grid.
 const looks=make('div','field-grid'),choices=[...caption.querySelectorAll('label')].filter(e=>!e.parentElement.closest('label'));looks.append(...choices);caption.append(looks);for(const old of direct(caption,'div'))if(old!==looks&&!old.children.length)old.remove();
 sound.append($('#scene-audio-job').closest('.row'),caption);
 field('scene-effect').hidden=true;motion.append(words('h3','mv_effect'),$('#effect-previews'));if(layers){layers.className='';motion.append(fold('anim_title',layers));layers.querySelector('h2')?.remove();}
 ideas.append(field('scene-image'),field('scene-video'));
 fields.append(text,picture,sound,motion,ideas,actions);actions.classList.add('scene-actions');
 return emberShell.tabs(fields,'scene',[['shell_scene_text',[text]],['shell_scene_picture',[picture]],['shell_scene_sound',[sound]],['shell_scene_motion',[motion]],['shell_scene_ideas',[ideas]]],text);
}
function video(){
 const root=view('video'),[format,timing,captions]=direct(root,'.card'),panel=$('#media-words-panel'),result=$('#media-result');
 root.querySelector('[data-t=mv_intro]').remove();flow(root,'shell_flow_export');
 // One place for the frame shape: cards here, the old list stays only as their storage.
 const shapes=make('div','shape-cards'),preset=$('#media-preset'),orientation=$('#media-orientation');
 for(const [name,ratio] of [['landscape','16:9'],['portrait','9:16'],['square','1:1']]){const b=make('button');b.type='button';b.dataset.ratio=ratio;b.append(make('i','shape '+name),Object.assign(make('strong'),{textContent:ratio}),words('span','shell_'+name));
  b.onclick=()=>{preset.value='custom';orientation.disabled=false;orientation.value=name;orientation.dispatchEvent(new Event('change'));};shapes.append(b);}
 field('media-orientation').hidden=true;format.querySelector('h2').after(shapes);format.append(go('shell_next_timing',()=>control.show('shell_step_timing'),'primary'));
 const ratio=()=>{const text=$('#format-hint').textContent;for(const b of shapes.children)b.setAttribute('aria-pressed',String(text.includes(b.dataset.ratio)));};new MutationObserver(ratio).observe($('#format-hint'),{childList:true});ratio();
 // Timing: what is read, an optional check, then the run itself.
 const open=timing.querySelector('[data-go=scenes]'),source=card('shell_timing_source',$('#project-audio-job').closest('.row'),fold('shell_timing_scenes',$('#video-timeline'),open),$('#media-refresh'));
 const check=fold('shell_timing_check',field('review-mode'),timing.querySelector('[data-t=review_help]'),$('#review-open'),$('#review-materials'),$('#review-approve'),$('#review-state'));check.className='card';
 timing.prepend(words('h2','shell_timing_run'));timing.before(source);timing.after(check);
 // Captions: picture and styles on one side, settings on the other.
 const seen=make('div','caption-seen'),set=make('div','caption-set'),grid=make('div','caption-grid'),old=direct(captions,'.row');
 const advanced=fold('advanced',field('media-margin'),field('media-caption-weight'),field('media-caption-stroke'),field('media-caption-stroke-color'));field('media-caption-style').hidden=true;
 seen.append($('#typography-preview'),$('#caption-previews'));set.append(field('media-caption-style'),field('media-orientation'),row(field('media-subtitles'),field('media-position')),row(field('media-caption-font'),field('media-font')),row(field('media-caption-color'),field('media-highlight-color')),advanced,$('#typography-save'));
 old.forEach(e=>e.remove());captions.querySelector('.typography-controls')?.remove();grid.append(seen,set);captions.append(grid);
 const styles=()=>[...$('#caption-previews').children].forEach((b,i)=>b.setAttribute('aria-pressed',String($('#media-caption-style').options[i]?.value===$('#media-caption-style').value)));
 new MutationObserver(styles).observe($('#typography-preview'),{attributes:true,attributeFilter:['src']});new MutationObserver(styles).observe($('#caption-previews'),{childList:true});
 const empty=make('div','card empty-step');empty.append(words('h2','shell_step_produce'),words('p','shell_words_first'),go('shell_back_timing',()=>control.show('shell_step_timing'),'primary'));panel.before(empty);
 const music=[$('#media-music-gain'),$('#media-music-offset')].map(e=>e.closest('.row'));const spot=make('div');music[0].before(spot);spot.replaceWith(fold('shell_mix_levels',...music));
 const control=emberShell.tabs(root,'video',[['shell_step_format',[format]],['shell_step_timing',[source,check,timing]],['shell_step_captions',[captions]],['shell_step_produce',[empty,panel,result]]],format);
 const ready=()=>{empty.hidden=!panel.hidden||!result.hidden;};ready();
 for(const box of [panel,result])new MutationObserver(changes=>{ready();if(changes.some(c=>!c.target.hidden))control.show('shell_step_produce');}).observe(box,{attributes:true,attributeFilter:['hidden']});
 return control;
}
function music(){
 const pace=field('music-pace-filter'),archived=field('music-archived'),more=fold('shell_more_filters',pace,archived);more.id='music-more';
 $('#music-search').after(field('music-favorites'));$('#music-list').before(more);
 // A player shows its length only once the file was opened.
 document.addEventListener('loadedmetadata',e=>e.target.classList.add('loaded'),true);
}
function images(){
 const root=view('images'),help=root.querySelector('[data-t=mv_images_help]');$('#local-results').after(fold('shell_formats',help,$('#image-format-hint')));none($('#media-assets'),'shell_no_media');
}
function social(){
 const root=view('social'),connections=$('#social-connections'),form=$('#social-form'),cards=direct(root,'.card').filter(e=>e!==form),published=$('#social-publications').closest('.card'),managed=cards.filter(e=>e!==published);
 const save=form.querySelector('button.primary'),date=field('social-schedule'),mode=$('#social-publish-mode'),extra=mode.closest('.row'),pair=$('#social-platform').closest('.row');
 form.querySelector('h2').remove();save.remove();
 const publishing=make('div','form-group');publishing.append(words('h3','shell_social_publish'),row(field('social-privacy'),field('social-ai'),field('social-publish-mode'),date));
 form.append(row(field('social-platform'),field('social-channel')),row(field('social-project'),field('social-video')),field('social-name'),field('social-description'),publishing,fold('advanced',field('social-tags'),field('social-reply-guidance')),save);save.classList.add('form-save');extra.remove();pair.remove();
 const when=()=>{date.hidden=mode.value!=='scheduled';};mode.addEventListener('change',when);new MutationObserver(when).observe($('#social-schedule'),{attributes:true});when();
 head(published,$('#social-refresh'));none($('#social-publications'),'shell_no_posts');
 for(const box of managed){const help=direct(box,'p')[0];if(help?.dataset.t)help.replaceWith(fold('shell_what_editable',words('p',help.dataset.t)));const pick=box.querySelector('label'),load=pick?.nextElementSibling;if(load?.matches('button')){const spot=make('div');pick.before(spot);spot.replaceWith(row(pick,load));}}
 return emberShell.tabs(root,'social',[['social_draft',[form]],['social_projects',[published]],['shell_tab_youtube',managed],['shell_tab_accounts',[connections]]],connections);
}
function sounds(){
 const root=view('sounds'),[library,timeline]=direct(root,'.card'),recording=timeline.querySelector('.card'),form=$('#sfx-cue-form'),add=form.querySelector('button');timeline.after(recording);
 const help=root.querySelector('[data-t=sfx_help]');help.dataset.t='shell_sfx_help';help.textContent=t('shell_sfx_help');none($('#sfx-list'),'shell_no_sounds');
 const old=$('#sfx-phrase').closest('.row'),pick=field('sfx-selected');pick.classList.add('picked');form.prepend(pick,row(field('sfx-phrase'),field('sfx-gain'),field('sfx-duration')),fold('advanced',row(field('sfx-occurrence'),field('sfx-offset')),field('sfx-loop')),add);old.remove();add.dataset.t='shell_sfx_add';
 const save=$('#sfx-save');save.dataset.t='shell_sfx_save';none($('#sfx-cues'),'shell_no_cues');timeline.append(save);
 const first=make('section','sub-step'),second=make('section','sub-step');first.append(words('h3','shell_sfx_step1'),row(field('sfx-audio-job'),field('sfx-language')),$('#sfx-align'),$('#sfx-transcript'));
 const why=words('p','shell_sfx_first','empty-note always');second.append(words('h3','shell_sfx_step2'),field('sfx-narration-gain'),$('#sfx-mix'),why,$('#sfx-job-status'),$('#sfx-output-box'));recording.append(first,second);
 const blocked=()=>{why.hidden=!$('#sfx-mix').disabled;};new MutationObserver(blocked).observe($('#sfx-mix'),{attributes:true,attributeFilter:['disabled']});blocked();
 return emberShell.tabs(root,'sounds',[['shell_sfx_library',[library]],['shell_sfx_project',[timeline]],['shell_sfx_narration',[recording]]],library);
}
function tools(){
 // The menu already lists the other tools, so this screen opens the downloader itself.
 toolChooser.hidden=true;youtubeTool.hidden=false;toolBack.hidden=true;
 for(const h of view('tools').querySelectorAll('h1')){h.dataset.t='shell_downloads';h.textContent=t('shell_downloads');}
 const [find,form,assets,editor]=direct(youtubeTool,'.card');$('#download-query').closest('.row').classList.add('search-line');
 const limits=form.querySelector('[data-t=download_limits]');limits.replaceWith(fold('shell_formats',words('p','download_limits')));
 head(assets,$('#download-refresh'));none($('#download-assets'),'shell_no_downloads');
 const control=emberShell.tabs(youtubeTool,'tools',[['download_find',[find,form]],['shell_downloads_history',[assets,editor]]],find);
 $('#download-form').addEventListener('submit',()=>control.show('shell_downloads_history'));
 return control;
}
function connections(){const box=view('connections').querySelector('details');if(box)box.open=true;}
for(const [name,key] of [['connections','shell_connections'],['api','shell_api_title']]){const h=view(name).querySelector('h1');h.dataset.t=key;view(name).querySelector('.eyebrow')?.remove();}
connections();music();images();studio();clone(library());applyLanguage();
const built={processing:processing(),scenes:scenes(),video:video(),social:social(),sounds:sounds(),tools:tools()};applyLanguage();document.body.classList.add('laid-out');return built;
})();
