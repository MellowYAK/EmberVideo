"""Replay a saved failed dubbing run locally without changing its project."""
import sys,json,copy,shutil,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from ember_video import dubbing_worker as w,media

def main():
 ident,run_id=sys.argv[1:3]
 assert len(ident)==32 and all(c in '0123456789abcdef' for c in ident+run_id)
 original=media.item('dubbing',ident)
 row=json.loads((original/'runs'/(run_id+'.json')).read_text(encoding='utf-8'))['project']
 target=ROOT/'.tools/evidence/dubbing'/('replay-'+run_id);target.mkdir(parents=True,exist_ok=True)
 shutil.copy2(original/'source.mp4',target/'source.mp4')
 saved=[];w.d.save=lambda r:saved.append(copy.deepcopy(r));w.progress=lambda *a,**k:None
 if '--analysis' in sys.argv:
  w.analyze(row,target)
  print('analysis',len(saved[-1]['segments']),flush=True)
  (target/'analysis-result.json').write_text(json.dumps(saved[-1],ensure_ascii=False),encoding='utf-8')
  return
 by_text={}
 for f in original.glob('audio-cache/*/job.json'):
  job=media.AUDIO_HOME/'jobs'/json.loads(f.read_text())['id']
  if (job/'output.wav').exists():by_text[json.loads((job/'spec.json').read_text(encoding='utf-8'))['text']]=job/'output.wav'
 results=[(s,by_text[s['translation']]) for s in row['segments'] if s['translation'].strip()]
 run=uuid.uuid4().hex;w.mix(row,target,run,results)
 assert saved[-1]['status']=='ready' and not saved[-1]['error_key']
 manifest=json.loads((target/'exports'/run/'manifest.json').read_text(encoding='utf-8'))
 assert len(manifest['timings'])==len(results)
 assert manifest['automatic_fit']['video_stretch']==1
 assert min(t['speed'] for t in manifest['timings'])>=row.get('min_speed_percent',105)/100
 print(json.dumps(dict(status='ready',segments=len(results),max_speed=max(t['speed'] for t in manifest['timings']),duration=saved[-1]['output_duration'],output=str(target/'exports'/run/'output.mp4'))))
if __name__=='__main__':main()
