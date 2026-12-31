let stockClips=[];
async function refreshStock(){stockClips=await api('/stock/clips');renderStock();}
function renderStock(){
 const scene=currentScene();$('#scene-clip-speed').value=(scene?.clip_speed??1)*100;$('#scene-clip-volume').value=(scene?.clip_volume??0)*100;$('#scene-clip-end').value=scene?.clip_end??'';$('#stock-sheet').hidden=true;$('#stock-inspect').disabled=!scene?.clip_id;$('#stock-review-state').textContent='';if(scene?.clip_id){const id=scene.clip_id;api('/stock-review/'+id+'/feedback').then(rows=>{if(currentScene()?.clip_id===id&&rows.length)$('#stock-review-state').textContent=t('stock_decision_'+rows[0].decision)+' · '+rows[0].expected+' — '+rows[0].observed;}).catch(()=>{});}mediaSelect('#scene-clip',stockClips,scene?.clip_id);$('#scene-clip-start').closest('details')?.toggleAttribute('hidden',!scene?.clip_id);
 $('#scene-clip-start').value=scene?.clip_start||0;$('#scene-clip-loop').checked=!!scene?.clip_loop;
 $('#scene-preview').hidden=!!scene?.clip_id||!scene?.image_id;const player=$('#scene-clip-preview');player.playbackRate=scene?.clip_speed??1;player.muted=!(scene?.clip_volume>0);player.volume=Math.min(1,scene?.clip_volume??0);player.hidden=!scene?.clip_id;
 if(scene?.clip_id){const url='/stock/clips/'+scene.clip_id+'/video';if(player.getAttribute('src')!==url)player.src=url;}else{player.pause();player.removeAttribute('src');}
}
for(const id of ['scene-clip','scene-clip-start','scene-clip-loop','scene-clip-end','scene-clip-speed','scene-clip-volume'])$('#'+id).onchange=()=>{syncProject();dirty();renderStock();};
$('#stock-search').onclick=async()=>{
 const button=$('#stock-search');button.disabled=true;
 try{
  const result=await api('/stock/search?'+new URLSearchParams({query:$('#stock-query').value,orientation:$('#stock-orientation').value,page:$('#stock-page').value}));
  const box=$('#stock-results');box.replaceChildren();
  if(!result.results.length){box.textContent=t('stock_empty');return;}
  for(const row of result.results){
   const card=document.createElement('div'),link=document.createElement('a'),info=document.createElement('p'),add=document.createElement('button');
   link.href=row.source_url;link.target='_blank';link.rel='noopener noreferrer';link.textContent=t('stock_source')+' · '+row.author;
   info.textContent=row.width+' × '+row.height+' · '+row.duration+' '+t('media_seconds');
   add.textContent=t('stock_use');add.onclick=async()=>{add.disabled=true;try{
    if(!project?.id||!currentScene())throw Error(t('stock_save_first'));
    // Hold the selected scene identity across asynchronous download.
    const pid=project.id,sid=currentScene().id;
    const clip=await api('/stock/import',{provider_id:row.provider_id,project_id:pid});
    await refreshStock();if(project?.id!==pid||currentScene()?.id!==sid){notice(t('stock_imported'));return;}
    currentScene().clip_id=clip.id;currentScene().clip_start=0;currentScene().clip_end=null;currentScene().clip_loop=false;dirty();renderStock();notice(t('stock_imported'));
   }catch(e){notice(e.message);}finally{add.disabled=false;}};
   card.className='card';card.append(link,info,add);box.append(card);
  }
 }catch(e){notice(e.message);}finally{button.disabled=false;}
};

$('#stock-inspect').onclick=()=>{syncProject();const scene=currentScene();if(!scene?.clip_id)return;const params=new URLSearchParams({start:scene.clip_start||0});if(scene.clip_end)params.set('end',scene.clip_end);const image=$('#stock-sheet');image.alt=t('stock_review_note');image.src='/stock-review/'+scene.clip_id+'/sheet?'+params;image.hidden=false;image.onerror=()=>{image.hidden=true;notice(t('stock_review_failed'));};};
