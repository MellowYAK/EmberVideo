// Named settings of the chosen model, shared by "Text to image" and "Image to video".
// The page keeps its own fields for shape, quality, length and seed; the rest is built here from the rules the server sends.
window.EmberProfiles=({api,t,node,refresh,problem})=>{
const $=s=>document.querySelector(s),own=['orientation','quality','frames','seed'];
let data=null,active='recommended',model='',turn=0;
const box=$('#profiles'),tuning=$('#tuning'),field=k=>own.includes(k)?$('#'+k):tuning.querySelector('[name="'+k+'"]');
const name=p=>p.id==='recommended'?t('visual_profile_recommended'):p.name;
const current=()=>data?.profiles.find(p=>p.id===active)||data?.profiles[0];
function values(){const result={};if(!data)return result;for(const [k,rule] of Object.entries(data.settings)){const e=field(k);if(!e||e.value==='')continue;result[k]=rule.type==='choice'&&typeof rule.choices[0]==='string'?e.value:Number(e.value);}return result;}
function changed(){const p=current(),now=values();return p?Object.keys(now).filter(k=>now[k]!==p.settings[k]&&!(k==='seed'&&now.seed_mode==='random')):[];}
function apply(settings){if(settings.orientation)$('#orientation').value=settings.orientation;refresh();for(const [k,v] of Object.entries(settings)){const e=field(k);if(e)e.value=v;}state();}
const button=(key,action,kind)=>{const b=node('button',t(key));b.type='button';if(kind)b.className=kind;b.onclick=action;return b;};
async function send(path,body){try{const next=await api(path,body);if(body.model!==model)return;data=next;if(data.saved)active=data.saved;if(!data.profiles.some(p=>p.id===active)){active=(data.profiles.find(p=>p.default)||data.profiles[0]).id;apply(current().settings);}problem('');draw();}catch(e){problem(e.message);}}
// One small panel under the buttons: a name to type, or a question before deleting.
function ask(content,key,action){const panel=box.querySelector('.ask');panel.replaceChildren(content,button(key,action),button('confirm_no',()=>{panel.hidden=true;}));panel.hidden=false;content.querySelector?.('input')?.focus();}
function named(key,value,action){const label=node('label'),input=node('input');input.maxLength=100;input.value=value;label.append(node('span',t('profile_name')),input);const go=()=>{if(input.value.trim())action(input.value.trim());else input.focus();};input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();go();}};ask(label,key,go);}
const change=(action,more={})=>send('/visual-profiles/change',{model,profile:active,action,...more});
function state(){if(!data)return;const p=current(),diff=changed(),seed=field('seed');seed.disabled=field('seed_mode')?.value==='random';
 box.querySelector('.state').textContent=(diff.length?t('visual_profile_differs').replace('{list}',diff.map(k=>t('visual_set_'+k)).join(', ')):t('visual_profile_same')).replace('{name}','\u2068'+name(p)+'\u2069');
 box.querySelector('.state').classList.toggle('differs',!!diff.length);box.querySelector('.back').hidden=!diff.length;box.querySelector('.update').hidden=!diff.length||p.builtin;}
function draw(){const p=current(),label=node('label'),select=node('select'),line=node('p'),actions=node('div'),panel=node('div'),more=node('details');
 for(const row of data.profiles){const o=node('option',name(row)+(row.default?' · '+t('visual_default'):''));o.value=row.id;select.append(o);}
 select.value=p.id;select.id='profile';select.onchange=()=>{active=select.value;apply(current().settings);draw();};label.append(node('span',t('visual_profile')),select);
 line.className='state hint';line.setAttribute('role','status');actions.className='actions';panel.className='ask';panel.hidden=true;
 const back=button('visual_profile_back',()=>apply(current().settings),'back');
 const update=button('visual_profile_update',()=>change('update',{settings:values()}),'update');
 const reset=button('visual_profile_reset',()=>{active='recommended';apply(current().settings);draw();});reset.hidden=p.builtin;
 const standard=button('visual_make_default',()=>change('default'));standard.hidden=p.default;
 actions.append(button('profile_save',()=>named('profile_save','',n=>send('/visual-profiles',{model,name:n,settings:values(),based_on:active}))),back,update,reset,standard);
 const other=node('div');other.className='actions';
 if(!p.builtin)other.append(button('visual_profile_rename',()=>named('visual_profile_rename',p.name,n=>change('rename',{name:n}))));
 other.append(button('visual_profile_copy',()=>named('visual_profile_copy','',n=>change('copy',{name:n}))));
 if(!p.builtin)other.append(button('profile_delete',()=>ask(node('p',t('visual_profile_delete_ask').replace('{name}','\u2068'+p.name+'\u2069')),'profile_delete',()=>change('delete'))));
 more.append(node('summary',t('visual_profile_manage')),other);
 const tips=node('p',data.tips);tips.className='hint';tips.hidden=!data.tips;
 box.replaceChildren(tips,label,line,actions,more,panel);state();}
function fields(){const row=node('div');row.className='row';
 for(const [k,rule] of Object.entries(data.settings)){if(own.includes(k))continue;const label=node('label');let e;
  if(rule.type==='choice'){e=node('select');for(const c of rule.choices){const o=node('option',k==='seed_mode'?t('visual_seed_'+c):String(c));o.value=c;e.append(o);}}
  else{e=node('input');e.type='number';e.min=rule.min;e.max=rule.max;e.step=rule.step;e.required=true;}
  e.name=k;label.append(node('span',t('visual_set_'+k)+(rule.type==='choice'?'':' · '+rule.min+'–'+rule.max)),e);row.append(label);}
 tuning.replaceChildren(row);}
// Show a model with its default profile, or with the exact values of an earlier job.
async function load(id,profile='',settings=null){if(!id)return;const mine=++turn,next=await api('/visual-profiles/'+encodeURIComponent(id));if(mine!==turn)return;
 model=id;data=next;active=(data.profiles.find(p=>p.id===profile)||data.profiles.find(p=>p.default)||data.profiles[0]).id;fields();draw();
 const wanted={...current().settings};for(const [k,v] of Object.entries(settings||{}))if(k in data.settings)wanted[k]=v;
 // The stored seed is the one that was really used, so it is kept instead of drawing a new one.
 if(settings)wanted.seed_mode='fixed';apply(wanted);}
document.querySelector('#create').addEventListener('input',e=>{if(!box.contains(e.target))state();});
document.querySelector('#create').addEventListener('change',e=>{if(!box.contains(e.target))state();});
return {load,values,state,active:()=>data?active:'',ready:id=>model===id,
 label:r=>r.profile_id||r.profile_name?(r.profile_id==='recommended'?t('visual_profile_recommended'):r.profile_name)+(r.changed?' ('+t('visual_profile_changed')+')':''):''};
};
