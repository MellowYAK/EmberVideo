function youtubeLocalTime(value){
  if(!value)return '';
  const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Jerusalem',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(value));
  const p=Object.fromEntries(parts.map(x=>[x.type,x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}
(()=>{
  function node(tag,key){const el=document.createElement(tag);if(key){el.dataset.t=key;el.textContent=t(key);}return el;}
  function field(parent,id,key,type){const label=node('label'),span=node('span',key),el=node(type==='select'?'select':'input');el.id=id;if(type!=='select')el.type=type;label.append(span,el);parent.append(label);return el;}
  function aiOptions(el){for(const [value,key] of [['','youtube_ai_unknown'],['true','youtube_ai_yes'],['false','youtube_ai_no']]){const o=node('option',key);o.value=value;el.append(o);}}
  const draft=$('#social-form'),draftExtra=node('div');draftExtra.className='row';
  const draftChannel=field(draftExtra,'social-channel','youtube_channel','select');
  aiOptions(field(draftExtra,'social-ai','youtube_ai','select'));
  const mode=field(draftExtra,'social-publish-mode','social_publish_mode','select');
  for(const [value,key] of [['now','social_publish_now'],['scheduled','social_publish_scheduled']]){const o=node('option',key);o.value=value;mode.append(o);}
  const inbox=node('option','tiktok_inbox_only');inbox.value='inbox';mode.append(inbox);
  mode.value='now';
  mode.onchange=()=>{const date=$('#social-schedule');date.disabled=mode.value!=='scheduled';date.required=mode.value==='scheduled';if(mode.value!=='scheduled')date.value='';updateSocialChannelPicker();};
  field(draftExtra,'social-schedule','youtube_schedule_time','datetime-local');draft.prepend(draftExtra);mode.onchange();
  const section=$('[data-view="social"]'),card=node('div');card.className='card';
  card.append(node('h2','youtube_manage_title'),node('p','youtube_manage_help'));
  const channelSelect=field(card,'youtube-channel','youtube_channel','select');
  window.updateYoutubeChannels=rows=>{for(const select of [draftChannel,channelSelect]){const previous=select.value;select.replaceChildren();const empty=node('option','youtube_choose_channel');empty.value='';select.append(empty);for(const channel of rows){const option=node('option');option.value=channel.id;option.textContent=channel.title+' '+channel.handle;select.append(option);}select.value=rows.some(c=>c.id===previous)?previous:rows.length===1?rows[0].id:'';}};
  const channelQuery=()=>'?'+new URLSearchParams({channel_id:channelSelect.value});
  const refresh=node('button','youtube_load'),list=node('div'),more=node('button','youtube_more'),message=node('p');message.setAttribute('role','status');more.hidden=true;
  card.append(refresh,list,more,message);section.append(card);
  const form=node('form');form.hidden=true;form.className='card';
  const heading=node('h3');form.append(heading);
  const title=field(form,'youtube-edit-title','youtube_video_title','text');title.maxLength=100;title.required=true;
  const descriptionLabel=node('label'),description=node('textarea');description.id='youtube-edit-description';description.rows=6;description.maxLength=5000;descriptionLabel.append(node('span','youtube_description'),description);form.append(descriptionLabel);
  const tags=field(form,'youtube-edit-tags','youtube_tags','text');
  const privacy=field(form,'youtube-edit-privacy','youtube_privacy','select');for(const value of ['private','unlisted','public']){const o=node('option','privacy_'+value);o.value=value;privacy.append(o);}
  const ai=field(form,'youtube-edit-ai','youtube_ai','select');aiOptions(ai);
  const date=field(form,'youtube-edit-date','youtube_schedule_time','datetime-local');
  const cancel=field(form,'youtube-edit-cancel','youtube_cancel_schedule','checkbox');
  const save=node('button','youtube_save');save.type='submit';form.append(save);card.append(form);
  let cursor='',selected=null,originalDate='';
  function select(video){selected=video;heading.textContent=video.id;title.value=video.snippet.title;description.value=video.snippet.description||'';tags.value=(video.snippet.tags||[]).join(', ');privacy.value=video.status.privacyStatus;ai.value=video.status.containsSyntheticMedia==null?'':String(video.status.containsSyntheticMedia);originalDate=youtubeLocalTime(video.status.publishAt);date.value=originalDate;date.disabled=video.status.privacyStatus!=='private';cancel.checked=false;cancel.disabled=!video.status.publishAt;form.hidden=false;}
  async function load(append=false){const requestedChannel=channelSelect.value;refresh.disabled=true;more.disabled=true;message.textContent='';try{
    const result=await api('/social/youtube/videos?'+new URLSearchParams({cursor:append?cursor:'',channel_id:channelSelect.value}));
    if(channelSelect.value!==requestedChannel)return;
    if(!append)list.replaceChildren();
    for(const video of result.videos){const row=node('article');row.className='social-record';const name=node('h3');name.textContent=video.snippet.title;const details=node('p');details.textContent=video.id+' · '+t('privacy_'+video.status.privacyStatus)+(video.status.publishAt?' · '+youtubeLocalTime(video.status.publishAt).replace('T',' '):'');const edit=node('button','music_edit');edit.onclick=async()=>{try{const row=await api('/social/youtube/videos/'+encodeURIComponent(video.id)+'?'+new URLSearchParams({channel_id:requestedChannel}));if(channelSelect.value===requestedChannel)select(row);}catch(e){message.textContent=e.message;}};row.append(name,details,edit);list.append(row);}
    cursor=result.cursor||'';more.hidden=!cursor;
  }catch(e){message.textContent=e.message;}finally{refresh.disabled=false;more.disabled=false;}}
  channelSelect.onchange=()=>{selected=null;cursor='';form.hidden=true;list.replaceChildren();more.hidden=true;};
  refresh.onclick=()=>load();more.onclick=()=>load(true);
  cancel.onchange=()=>{date.disabled=cancel.checked||selected?.status.privacyStatus!=='private';};
  form.onsubmit=async event=>{event.preventDefault();if(!selected)return;save.disabled=true;try{
    const changes={};
    if(title.value!==selected.snippet.title)changes.title=title.value;
    if(description.value!==(selected.snippet.description||''))changes.description=description.value;
    const tagValues=tags.value.split(',').map(x=>x.trim()).filter(Boolean);if(JSON.stringify(tagValues)!==JSON.stringify(selected.snippet.tags||[]))changes.tags=tagValues;
    if(privacy.value!==selected.status.privacyStatus)changes.privacy=privacy.value;
    if(ai.value!==''&&ai.value!==(selected.status.containsSyntheticMedia==null?'':String(selected.status.containsSyntheticMedia)))changes.contains_synthetic_media=ai.value==='true';
    if(cancel.checked)changes.cancel_schedule=true;
    else if(date.value!==originalDate){if(!date.value)throw Error(t('youtube_clear_schedule'));changes.publish_at=date.value;changes.timezone='Asia/Jerusalem';}
    if(!Object.keys(changes).length){message.textContent=t('youtube_no_changes');return;}
    const result=await api('/social/youtube/videos/'+encodeURIComponent(selected.id)+'/edit'+channelQuery(),changes);select(result);await load();message.textContent=t('youtube_saved');
  }catch(e){message.textContent=e.message;}finally{save.disabled=false;}};
})();
