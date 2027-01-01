"""CPU analysis/translation and cached per-turn synthesis using the existing queue."""
import os,sys,json,time,uuid,hashlib,subprocess,shutil,re
from pathlib import Path
import numpy as np,soundfile as sf,httpx
from . import dubbing as d
from . import media
from .dubbing import write_json
from .voice_job_io import read_json
from .library_paths import folder as library_folder
MODELS=library_folder(media.AUDIO_HOME,'dubbing')
def ffmpeg(args):
 import imageio_ffmpeg
 subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=3600)
def check(p):
 if (p/'cancel').exists():raise InterruptedError()
def progress(row,stage,value,**extra):
 check(d.folder(row['id']));d.state(row['id'],status='running',stage=stage,progress=value,**extra)
def source(row,p):
 from . import download_tools
 if (p/'source.mp4').exists():return
 if row['youtube_url']:
  receipt=p/'source-download.json'
  if receipt.exists():ident=json.loads(receipt.read_text())['id']
  else:
   data=download_tools.start(download_tools.Batch(urls=[row['youtube_url']],mode='video'))
   ident=data['items'][0]['id'];write_json(receipt,{'id':ident})
  while True:
   check(p);r=download_tools.read(ident)
   if r['status']=='ready':break
   if r['status'] in ('failed','cancelled'):raise RuntimeError('download_failed')
   time.sleep(1)
  row['source_clip_id']=ident
  src=media.item('clips',ident)/'video.mp4'
 elif row['clip_id']:
  row['source_clip_id']=row['clip_id'];src=media.item('clips',row['clip_id'])/'video.mp4'
 else:
  src=p/'source.upload'
  if (p/'download.json').exists() and not src.exists():
   from .media_download import download
   download(json.loads((p/'download.json').read_text())['url'],destination=src,limit=512*1024*1024)
 import av
 with av.open(str(src)) as c:
  if not c.streams.video or not c.streams.audio or not c.duration or not 0<c.duration/av.time_base<=1800:raise ValueError('duration_limit')
 ffmpeg(['-i',src,'-map','0:v:0','-map','0:a:0','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-movflags','+faststart',p/'source.mp4'])

def assign_words(words,turns):
 """Assign by greatest overlap, retain uncertainty for human correction."""
 rows=[];current=None
 for w in words:
  if not w['text'].strip() or w['end']<=w['start']:continue
  overlaps=[(max(0,min(w['end'],r['end'])-max(w['start'],r['start'])),r['speaker']) for r in turns]
  ranked=sorted(overlaps,reverse=True);speaker=ranked[0][1] if ranked and ranked[0][0]>0 else 'speaker_0'
  uncertain=w.get('language_uncertain',False) or w.get('recovered',False) or w.get('probability',1)<.65 or not ranked or ranked[0][0]<=0 or (len(ranked)>1 and ranked[1][0]>0 and ranked[1][1]!=speaker)
  if current is None or current['speaker']!=speaker or current.get('language','')!=w.get('language','') or w['start']-current['end']>.3 or re.search(r'[.!?…][\"\”\’]*$',current['text']) or w['end']-current['start']>5:
   current=dict(id=uuid.uuid4().hex,start=w['start'],end=w['end'],speaker=speaker,text=w['text'].strip(),translation='',uncertain=uncertain,language=w.get('language',''));rows.append(current)
  else:current.update(end=w['end'],text=current['text']+' '+w['text'].strip(),uncertain=current['uncertain'] or uncertain)
 return rows

def analyze(row,p):
 progress(row,'importing',.02);source(row,p)
 from . import download_tools
 clip=row.get('clip_id')
 if (p/'source-download.json').exists():clip=read_json(p/'source-download.json')['id']
 if clip:
  captions=download_tools.folder(clip)/'source-captions.json'
  if captions.exists():shutil.copy2(captions,p/'source-captions.json')
 ffmpeg(['-i',p/'source.mp4','-vn','-ar','16000','-ac','1',p/'analysis.wav'])
 wave,sr=sf.read(p/'analysis.wav',dtype='float32');row['duration']=len(wave)/sr
 progress(row,'diarizing',.12)
 import sherpa_onnx as s
 cfg=s.OfflineSpeakerDiarizationConfig(segmentation=s.OfflineSpeakerSegmentationModelConfig(pyannote=s.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(MODELS/'sherpa-onnx-pyannote-segmentation-3-0/model.onnx')),num_threads=2),embedding=s.SpeakerEmbeddingExtractorConfig(model=str(MODELS/'embedding.onnx'),num_threads=2),clustering=s.FastClusteringConfig(num_clusters=row['speaker_count'] or -1,threshold=.5),min_duration_on=.3,min_duration_off=.5)
 sd=s.OfflineSpeakerDiarization(cfg)
 result=sd.process(wave,callback=lambda done,total:(progress(row,'diarizing',.12+.23*done/max(total,1)) or 0)).sort_by_start_time()
 turns=[dict(start=x.start,end=x.end,speaker='speaker_'+str(x.speaker)) for x in result];del sd
 write_json(p/'diarization.json',turns)
 progress(row,'transcribing',.36)
 from faster_whisper import WhisperModel
 from .transcription import model_settings
 hints=row.get('source_languages',[]) or ([row['source_language']] if row['source_language']!='auto' else [])
 from .dubbing_languages import transcribe_windows
 name,_=model_settings(None)
 from .dubbing_asr import model as asr_model
 source_key=hashlib.sha256(json.dumps([name,hints,row['source_language'],turns,len(wave),(p/'source.mp4').stat().st_mtime_ns]).encode()).hexdigest()
 checkpoint=p/'multilingual-checkpoint.json'
 saved=read_json(checkpoint) if checkpoint.exists() else {}
 if saved.get('key')==source_key:
  words,detections=saved['words'],saved['detections']
 else:
  with asr_model(name,media.AUDIO_HOME,lambda:check(p),lambda device:progress(row,'transcribing',.36,asr_device=device)) as model:
   words,detections=transcribe_windows(model,wave,turns,hints,lambda:check(p),lambda fraction:progress(row,'transcribing',.36+.34*fraction),language=row['source_language'] if row['source_language']!='auto' else None)
  write_json(checkpoint,dict(key=source_key,words=words,detections=detections))
 words=refine_hebrew(row,p,wave,words,detections)
 write_json(p/'recognized-words.json',words);write_json(p/'language-detection.json',detections)
 row['detected_languages']=list(dict.fromkeys(w['language'] for w in words))
 row['detected_language']=row['detected_languages'][0] if len(row['detected_languages'])==1 else 'mixed'
 row['segments']=assign_words(words,turns)
 if not row['segments']:raise ValueError('no_speech')
 row['speakers']=[dict(id=speaker,name='',voice_id='') for speaker in dict.fromkeys(s['speaker'] for s in row['segments'])]
 if any(code not in ('ru','he','en','ar') for code in row['detected_languages']):raise ValueError('language_unsupported')
 write_json(p/'analysis-original.json',row)
 translate(row,p,[])


def refine_hebrew(row,p,wave,words,detections):
 from .transcription import model_settings
 from .dubbing_asr import model as asr_model,bounded_regions
 from .dubbing_languages import language_regions
 sr=16000
 regions=list(bounded_regions(language_regions(detections,'he')))
 if not regions:return words
 name,_=model_settings('he');refined=[];source=(p/'source.mp4').stat()
 cache=p/'hebrew-checkpoints';cache.mkdir(exist_ok=True)
 with asr_model(name,media.AUDIO_HOME,lambda:check(p),lambda device:progress(row,'transcribing',.70,asr_device=device)) as hebrew:
  for index,(begin,end) in enumerate(regions):
   check(p);left=max(0,begin-.25);right=min(row['duration'],end+.25)
   key=hashlib.sha256(json.dumps([name,source.st_size,source.st_mtime_ns,begin,end]).encode()).hexdigest()
   target=cache/(key+'.json')
   if target.exists():found=read_json(target)
   else:
    found=[]
    parts,_=hebrew.transcribe(wave[round(left*sr):round(right*sr)],language='he',word_timestamps=True,vad_filter=True,condition_on_previous_text=False,beam_size=5)
    for part in parts:
     check(p)
     for w in part.words or []:
      a=left+float(w.start);b=left+float(w.end)
      if b>a and begin<=(a+b)/2<end:found.append(dict(start=a,end=b,text=w.word,probability=float(w.probability),language='he'))
    write_json(target,found)
   # Do not silently erase preliminary speech when refinement returns no words.
   refined.extend(found or [w for w in words if w['language']=='he' and begin<=(w['start']+w['end'])/2<end])
   progress(row,'transcribing',.70+.10*(index+1)/len(regions),completed=index+1,total=len(regions),seconds=end)
 return sorted([w for w in words if w['language']!='he']+refined,key=lambda w:w['start'])


def translate_raw(texts,src,dst):
 if src==dst:return texts
 import ctranslate2,sentencepiece
 route=[(src,dst)] if 'en' in (src,dst) else [(src,'en'),('en',dst)]
 for a,b in route:
  base=MODELS/(a+'-'+b);model=next(base.rglob('model.bin')).parent;sp=sentencepiece.SentencePieceProcessor(model_file=str(next(base.rglob('sentencepiece.model'))))
  translator=ctranslate2.Translator(str(model),device='cpu',compute_type='int8',inter_threads=1,intra_threads=4)
  results=translator.translate_batch([sp.encode(x,out_type=str) for x in texts],beam_size=4,max_decoding_length=512)
  texts=[sp.decode(x.hypotheses[0]) for x in results];del translator
 return texts

def translate_texts(texts,src,dst):
 from .dubbing_coverage import repetition_parts
 if src==dst:return texts
 plans=[repetition_parts(text) for text in texts]
 flat=[part for plan in plans for part,count in plan]
 translated=iter(translate_raw(flat,src,dst));output=[]
 for plan in plans:
  pieces=[]
  for part,count in plan:
   value=next(translated)
   pieces.extend([value]*count)
  output.append(' '.join(pieces))
 return output
def translate(row,p,ids):
 chosen=[s for s in row['segments'] if not ids or s['id'] in ids]
 groups={}
 for seg in chosen:
  src=seg.get('language') or row.get('detected_language',row['source_language'])
  groups.setdefault(src,[]).append(seg)
 done=0
 for src,items in groups.items():
  for i in range(0,len(items),8):
   progress(row,'translating',.8+.18*done/max(1,len(chosen)))
   batch=items[i:i+8];translated=translate_texts([x['text'] for x in batch],src,row['target_language'])
   for seg,text in zip(batch,translated):seg['translation']=text
   done+=len(batch)
 row.update(status='review',stage='review',progress=1,revision=row['revision']+1,updated_at=time.time());d.save(row)

def cache_key(segment,voice,language,settings):
 return hashlib.sha256(json.dumps(dict(text=segment['translation'],voice=voice,language=language,settings=settings),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def synthesize(row,p):
 try:return synthesize_batch(row,p)
 finally:
  if (p/'cancel').exists():
   with httpx.Client(timeout=10) as client:
    for receipt in (p/'audio-cache').glob('*/job.json'):
     try:
      job=read_json(receipt)
      client.post('http://127.0.0.1:8890/jobs/'+job['id']+'/cancel',headers={'X-Ember-Request':'1'})
     except (OSError,ValueError,httpx.HTTPError):pass

def synthesize_batch(row,p):
 from .voice_processing import effective
 from .voice_engine import profiles
 available={v['id']:v for v in profiles()};voices={v['id']:v['voice_id'] for v in row['speakers']};results=[]
 pending=[]
 for seg in row['segments']:
  if not seg['translation'].strip():continue
  voice=voices[seg['speaker']]
  if voice not in available:raise ValueError('voice_missing')
  if available[voice].get('language') not in (row['target_language'],'all'):raise ValueError('voice_language')
  settings=effective(media.AUDIO_HOME,voice,row['target_language']);settings.update(voice_script='',cleanup='off')
  key=cache_key(seg,voice,row['target_language'],settings);cache=p/'audio-cache'/key;cache.mkdir(parents=True,exist_ok=True)
  spec=dict(settings,mode='tts',voice=voice,text=seg['translation'],language=row['target_language'],use_saved=False,cleanup_override='off')
  pending.append((seg,cache,spec))
 # Generate each voice together to avoid repeatedly loading different adapters.
 # Only execution order changes; mixing/subtitles retain original segment times.
 original_order={seg['id']:i for i,(seg,_,_) in enumerate(pending)}
 pending.sort(key=lambda item:(item[2].get('model',''),item[2]['voice']))
 with httpx.Client(timeout=40) as client:
  for first in range(0,len(pending),8):
   chunk=pending[first:first+8];missing=[item for item in chunk if not (item[1]/'job.json').exists()]
   if missing:
    request_id='dub-'+hashlib.sha256(json.dumps([(str(cache),len(list(cache.glob('failed-*.json')))) for _,cache,_ in missing]).encode()).hexdigest()[:40]
    deadline=time.monotonic()+7200
    while True:
     check(p)
     response=client.post('http://127.0.0.1:8890/jobs/batch',headers={'X-Ember-Request':'1'},json=dict(request_id=request_id,items=[spec for _,_,spec in missing]))
     if response.status_code!=429 or time.monotonic()>deadline:break
     time.sleep(2)
    response.raise_for_status()
    for (_,cache,_),job in zip(missing,response.json()['items']):write_json(cache/'job.json',job)
   for seg,cache,spec in chunk:
    progress(row,'synthesizing',.05+.75*len(results)/max(1,len(pending)),completed=len(results),total=len(pending))
    receipt=cache/'job.json';jid=json.loads(receipt.read_text())['id'];job=media.AUDIO_HOME/'jobs'/jid
    deadline=time.monotonic()+7200
    while True:
     check(p)
     status=read_json(job/'status.json')
     if time.monotonic()>deadline:raise TimeoutError('voice_timeout')
     if status['status']=='ready':break
     if status['status'] in ('failed','cancelled'):
      receipt.rename(cache/('failed-'+uuid.uuid4().hex+'.json'));raise ValueError('voice_failed')
     time.sleep(.25)
    results.append((seg,job/'output.wav'))
 return sorted(results,key=lambda item:original_order[item[0]['id']])

def mix(row,p,run_id,results):
 progress(row,'mixing',.82);out=p/'exports'/run_id;out.mkdir(parents=True,exist_ok=True)
 from .dubbing_timing import plan,tempo_filter
 fit=plan(row['duration'],[s for s,path in results],{s['id']:sf.info(path).duration for s,path in results},row.get('min_speed_percent',105))
 stretch=fit['video_stretch'];planned={r['segment_id']:r for r in fit['timings']}
 sr=24000;n=round(fit['duration']*sr);dub=np.zeros(n,dtype=np.float32);mask=np.zeros(n,dtype=np.float32)
 timings=[]
 for seg,path in results:
  check(p);wave,rate=sf.read(path,dtype='float32',always_2d=True);wave=wave.mean(axis=1)
  timing=planned[seg['id']];slot=timing['slot'];factor=timing['speed']
  temp=out/(seg['id']+'.wav');ffmpeg(['-i',path,'-af',tempo_filter(factor),'-ar',str(sr),'-ac','1',temp]);wave,_=sf.read(temp,dtype='float32')
  # Permit only filter rounding, never truncate spoken words to fit.
  start=round(timing['start']*sr);end=start+len(wave)
  if end>n:
   dub=np.pad(dub,(0,end-n));mask=np.pad(mask,(0,end-n));n=end
  ramp=min(120,len(wave)//2)
  if ramp:wave[:ramp]*=np.linspace(0,1,ramp);wave[-ramp:]*=np.linspace(1,0,ramp)
  dub[start:end]+=wave;mask[start:end]=1;timings.append(dict(segment_id=seg['id'],speed=factor,start=start/sr,end=end/sr))
 sf.write(out/'dub.wav',np.clip(dub*row['dub_gain'],-1,1),sr)
 ffmpeg(['-i',p/'source.mp4','-vn','-af',tempo_filter(1/stretch),'-ar',str(sr),'-ac','2',out/'original.wav'])
 original,_=sf.read(out/'original.wav',dtype='float32',always_2d=True);original=np.pad(original,((0,max(0,n-len(original))),(0,0)))[:n]
 # 50 ms duck ramps avoid level steps, including overlapped speakers.
 from scipy.ndimage import uniform_filter1d
 mask=uniform_filter1d(mask,size=1201,mode='constant')
 gain=row['original_gain']*(1-mask)+row['duck_gain']*mask
 mixed=original*gain[:,None]+dub[:,None]*row['dub_gain'];peak=float(np.max(np.abs(mixed)))
 if peak>1:mixed/=peak
 sf.write(out/'mix.wav',mixed,sr)
 ffmpeg(['-i',p/'source.mp4','-i',out/'mix.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-movflags','+faststart',out/'output.mp4'])
 from .media_worker import export_subtitles
 export_subtitles(out,[dict(start=planned[s['id']]['start'],end=next(t['end'] for t in timings if t['segment_id']==s['id']),text=s['translation']) for s in row['segments'] if s['translation'].strip()])
 write_json(out/'manifest.json',dict(project=row,timings=timings,automatic_fit=fit,mix_peak_before_limiting=peak))
 row['exports'].append(dict(run_id=run_id,revision=row['revision'],created_at=time.time()))
 row.update(status='ready',stage='ready',progress=1,error_key='',output_run=run_id,output_duration=n/sr,video_stretch=stretch,completed=len(row['segments']),updated_at=time.time());d.save(row)

def subtitles(row,p,run_id):
 progress(row,'subtitles',.5);out=p/'exports'/run_id;out.mkdir(parents=True,exist_ok=True)
 from .media_worker import export_subtitles
 export_subtitles(out,[dict(start=s['start'],end=s['end'],text=s['translation']) for s in row['segments']])
 ffmpeg(['-i',p/'source.mp4','-i',out/'subtitles.srt','-map','0:v:0','-map','0:a:0','-map','1:0','-c:v','copy','-c:a','copy','-c:s','mov_text','-metadata:s:s:0','language='+{'he':'heb','ru':'rus','en':'eng'}[row['target_language']],'-movflags','+faststart',out/'output.mp4'])
 write_json(out/'manifest.json',dict(project=row,mode='selectable_subtitles'))
 row['exports'].append(dict(run_id=run_id,revision=row['revision'],created_at=time.time(),mode='subtitles'))
 row.update(status='ready',stage='ready',progress=1,error_key='',output_run=run_id,output_duration=row['duration'],video_stretch=1,updated_at=time.time());d.save(row)

def run(ident,run_id):
 p=d.folder(ident);snapshot=json.loads((p/'runs'/(run_id+'.json')).read_text(encoding='utf-8'));row=snapshot['project'];action=snapshot['action']
 try:
  import psutil
  d.state(ident,worker_pid=os.getpid(),worker_created=psutil.Process().create_time(),status='running')
  if action['action']=='analyze':analyze(row,p)
  elif action['action']=='translate':translate(row,p,action['segment_ids'])
  elif action['action']=='subtitles':subtitles(row,p,run_id)
  else:mix(row,p,run_id,synthesize(row,p))
 except InterruptedError:d.state(ident,status='cancelled',error_key='')
 except Exception as error:
  import traceback;traceback.print_exc()
  key='dub_too_long' if str(error)=='dub_too_long' else 'dub_language' if str(error)=='language_unsupported' else 'dub_failed'
  # Keep successful analysis editable if automatic translation failed.
  if row.get('segments') and action['action']=='analyze':row.update(status='review',stage='review',progress=1,updated_at=time.time(),revision=row['revision']+1,error_key='server.video.'+key);d.save(row)
  else:d.state(ident,status='failed',error_key='server.video.'+key)
if __name__=='__main__':run(*sys.argv[1:])
