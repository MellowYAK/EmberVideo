const animationBox=document.createElement('section');animationBox.className='card';
animationBox.innerHTML='<h2 data-t="anim_title"></h2><p data-t="anim_help"></p><div id="animation-layers"></div><button type="button" id="animation-add" data-t="anim_add"></button><button type="button" id="animation-review" data-t="anim_review"></button><p data-t="anim_review_note"></p><img id="animation-sheet" hidden><h3 data-t="anim_cutout"></h3><div id="animation-cutout-fields" class="row"></div><button type="button" id="animation-cutout" data-t="anim_cutout_run"></button><p id="animation-state" role="status"></p>';
$('#scene-fields').append(animationBox);
function animationInput(parent,key,value,choices,change){
 const label=document.createElement('label'),title=document.createElement('span');title.textContent=t('anim_'+key);label.append(title);
 if(typeof value==='boolean'){const input=document.createElement('input');input.type='checkbox';input.checked=value;input.onchange=()=>change(input.checked);label.append(input);parent.append(label);return input;}
 const input=document.createElement(choices?'select':key==='text'?'textarea':'input');
 if(choices)input.append(...choices.map(v=>option(v,t(key==='sound_mode'&&v==='none'?'anim_no_sound':'anim_'+v))));
 else if(['color','stroke_color'].includes(key))input.type='color';
 else if(typeof value==='number'){input.type='number';input.step='0.01';}
 input.value=value;input.onchange=()=>change(typeof value==='number'?Number(input.value):input.value);label.append(input);parent.append(label);return input;
}
const originalRenderMediaFieldsAnimation=renderMediaFields;
renderMediaFields=function(){originalRenderMediaFieldsAnimation();renderAnimation();};
function renderAnimation(){
 const scene=currentScene(),box=$('#animation-layers');box.replaceChildren();if(!scene)return;
 animationInput(box,'subtitle_mode',scene.subtitle_mode||'smart',['smart','manual'],v=>{scene.subtitle_mode=v;dirty();});
 const smart=document.createElement('button');smart.type='button';smart.textContent=t('anim_smart_all');smart.onclick=()=>{for(const s of project.scenes){s.subtitle_mode='smart';for(const l of s.layers||[]){if(l.kind==='text'&&l.text_role!=='decorative'&&l.font_size>=40){l.subtitle_policy='auto';l.hide_subtitles=false;l.sound_mode='auto';}}}dirty();renderAnimation();};box.append(smart);
 const heading=document.createElement('h3');heading.textContent=t('anim_subtitle_ranges');box.append(heading);
 const note=document.createElement('p');note.textContent=t('anim_subtitle_help');box.append(note);
 (scene.subtitle_hidden_ranges||[]).forEach((range,index)=>{
  const row=document.createElement('div');row.className='row';
  for(const key of ['start','end'])animationInput(row,key,range[key],null,v=>{range[key]=v;dirty();});
  const remove=document.createElement('button');remove.type='button';remove.textContent=t('voice_delete');remove.onclick=()=>{scene.subtitle_hidden_ranges.splice(index,1);dirty();renderAnimation();};row.append(remove);box.append(row);
 });
 const add=document.createElement('button');add.type='button';add.textContent=t('anim_subtitle_add');add.onclick=()=>{scene.subtitle_hidden_ranges||=[];if(scene.subtitle_hidden_ranges.length>=64)return;scene.subtitle_hidden_ranges.push({start:0,end:scene.duration||5});dirty();renderAnimation();};box.append(add);
 (scene.layers||[]).forEach((layer,index)=>{
  const row=document.createElement('details');row.className='card';const heading=document.createElement('summary');heading.textContent=(index+1)+' · '+t('anim_'+layer.kind)+' · '+(layer.text||'');row.append(heading);
  const fields=document.createElement('div');fields.className='row';row.append(fields);
  const set=(key,value)=>{layer[key]=value;dirty();};
  animationInput(fields,'kind',layer.kind,['text','image','ring','lightning','smoke','sparks'],v=>{set('kind',v);renderAnimation();});
  if(layer.kind==='text')animationInput(fields,'text',layer.text,null,v=>set('text',v));
  if(layer.kind==='image'){
   const label=document.createElement('label');label.textContent=t('anim_image');const select=document.createElement('select');select.append(option('',t('media_new')),...mediaAssets.map(a=>option(a.id,a.name)));select.value=layer.image_id;select.onchange=()=>set('image_id',select.value);label.append(select);fields.append(label);
  }
  animationInput(fields,'subtitle_policy',layer.subtitle_policy||(layer.hide_subtitles?'hide':'auto'),['auto','show','hide'],v=>{set('subtitle_policy',v);set('hide_subtitles',false);});
  if(layer.kind==='text')animationInput(fields,'text_role',layer.text_role||'auto',['auto','main','decorative'],v=>set('text_role',v));
  animationInput(fields,'sound_mode',layer.sound_mode||'none',['none','auto','custom'],v=>{set('sound_mode',v);renderAnimation();});
  if(layer.sound_mode==='custom'){
   const label=document.createElement('label');label.textContent=t('anim_sound_id');const select=document.createElement('select');select.append(option('',t('media_new')));label.append(select);fields.append(label);
   api('/sounds').then(rows=>{select.append(...rows.map(r=>option(r.id,r.name)));select.value=layer.sound_id||'';}).catch(e=>notice(e.message));select.onchange=()=>set('sound_id',select.value);
  }
  if(layer.sound_mode&&layer.sound_mode!=='none')for(const key of ['sound_gain','sound_duration'])animationInput(fields,key,layer[key]??(key==='sound_gain'?.12:.45),null,v=>set(key,v));
  animationInput(fields,'motion',layer.motion,['none','fade','pop','slide_left','slide_up','pulse','shake','typewriter','word_stack'],v=>set('motion',v));
  // Timing, placement and look are separate groups, each with its own heading.
  const group=name=>{const title=document.createElement('h4'),box=document.createElement('div');title.textContent=t('anim_group_'+name);box.className='row';row.append(title,box);return box;};
  const inputs=(box,keys)=>{for(const key of keys)animationInput(box,key,layer[key]??1,null,v=>set(key,v));};
  inputs(group('timing'),['start','end','speed']);inputs(group('place'),['x','y','width','rotation']);
  const look=group('look');inputs(look,['opacity','font_size','stroke_width','color','stroke_color','intensity','end_scale']);animationInput(look,'font',layer.font,['sans','serif','mono','impact'],v=>set('font',v));
  for(const [key,delta] of [['back',-1],['front',1]]){const b=document.createElement('button');b.type='button';b.textContent=t('anim_'+key);b.disabled=index+delta<0||index+delta>=scene.layers.length;b.onclick=()=>{[scene.layers[index],scene.layers[index+delta]]=[scene.layers[index+delta],scene.layers[index]];dirty();renderAnimation();};row.append(b);}
  const remove=document.createElement('button');remove.type='button';remove.textContent=t('voice_delete');remove.onclick=()=>{scene.layers.splice(index,1);dirty();renderAnimation();};row.append(remove);box.append(row);
 });
 const fields=$('#animation-cutout-fields');fields.replaceChildren();
 const select=document.createElement('select');select.id='animation-source';select.append(...mediaAssets.map(a=>option(a.id,a.name)));fields.append(select);
 animationInput(fields,'name','',null,()=>{}).id='animation-cutout-name';
 for(const [key,value] of [['left',0],['top',0],['right',1],['bottom',1]])animationInput(fields,key,value,null,()=>{}).id='animation-crop-'+key;
 const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.checked=true;check.id='animation-remove-bg';label.append(check,document.createTextNode(t('anim_remove_background')));fields.append(label);
}
$('#animation-add').onclick=()=>{const scene=currentScene();if(!scene)return;scene.layers||=[];if(scene.layers.length>=16)return;scene.layers.push({kind:'text',text:t('anim_default_text'),image_id:'',start:0,end:scene.duration||5,x:.5,y:.25,width:.7,rotation:0,opacity:1,color:'#FFFFFF',stroke_color:'#000000',font:'impact',font_size:80,stroke_width:3,motion:'pop'});dirty();renderAnimation();};
$('#animation-review').onclick=async()=>{
 try{syncProject();const {id,...body}=project;project=await api('/projects'+(id?'/'+id:''),body);projectDirty=false;projects=await api('/projects');renderProject();const img=$('#animation-sheet');img.src='/animation/'+project.id+'/'+currentScene().id+'/review?v='+Date.now()+(mediaAlignment?'&alignment_id='+encodeURIComponent(mediaAlignment):'');img.hidden=false;img.onerror=()=>notice(t('error'));}catch(e){notice(e.message);}
};
$('#animation-cutout').onclick=async()=>{
 const button=$('#animation-cutout');button.disabled=true;$('#animation-state').textContent=t('anim_working');
 try{
  const source=$('#animation-source').value;const body={image_id:source,name:$('#animation-cutout-name').value||t('anim_cutout'),project_id:project?.id||'',remove_background:$('#animation-remove-bg').checked};
  for(const key of ['left','top','right','bottom'])body[key]=Number($('#animation-crop-'+key).value);
  const result=await api('/animation/cutout',body);await refreshMedia();$('#animation-state').textContent=t('anim_cutout_ready')+' '+result.name;
 }catch(e){$('#animation-state').textContent=e.message;}finally{button.disabled=false;}
};

animationBox.querySelectorAll('[data-t]').forEach(el=>el.textContent=t(el.dataset.t));

const visualBuilderLink=document.createElement("a");visualBuilderLink.dataset.t="builder_title";visualBuilderLink.textContent=t("builder_title");visualBuilderLink.href="/scene-builder";visualBuilderLink.onclick=()=>{visualBuilderLink.href="/scene-builder"+(project?.id?"?project="+project.id:"");};animationBox.prepend(visualBuilderLink);
