"""Opt-in local acceptance using existing voice references, never paid providers.

Run with the dubbing runtime. Saves evidence and a real editable studio project.
"""
import sys,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,soundfile as sf,httpx
from ember_video.dubbing_worker import ffmpeg
from ember_video.voice_engine import reference,load_audio

def main():
 evidence=ROOT/'.tools/evidence/dubbing';evidence.mkdir(parents=True,exist_ok=True)
 if len(sys.argv)>1:
  ident=sys.argv[1]
  if len(sys.argv)>2 and sys.argv[2]=='render':
   base='http://127.0.0.1:8890/dubbing/'+ident;headers={'X-Ember-Request':'1'}
   row=httpx.get(base).json()
   for i,s in enumerate(row['speakers']):s['voice_id']='voice_6111190ff112e8407ca9096c' if i==0 else 'library_fleurs_he_il_female'
   r=httpx.patch(base,json=dict(revision=row['revision'],speakers=row['speakers']),headers=headers);r.raise_for_status()
   r=httpx.post(base+'/actions',json=dict(revision=r.json()['revision'],action='render'),headers=headers);r.raise_for_status()
 else:
  pieces=[]
  for voice in ('voice_8e6ca490a714b798cd62c984','voice_f293df8f9414ce8f0b4df235'):
   wave,_=load_audio(reference(voice),sr=24000)
   pieces.extend([wave[:24000*12],np.zeros(24000,dtype=np.float32)])
  sf.write(evidence/'two-speakers.wav',np.concatenate(pieces),24000)
  ffmpeg(['-f','lavfi','-i','color=c=0x6357d8:s=640x360:r=25','-i',evidence/'two-speakers.wav','-c:v','libx264','-preset','fast','-c:a','aac','-shortest',evidence/'source.mp4'])
  spec=dict(name='Dubbing acceptance · RU → HE',source_language='ru',target_language='he',speaker_count=0)
  with (evidence/'source.mp4').open('rb') as stream:
   r=httpx.post('http://127.0.0.1:8890/dubbing/upload',data={'spec':json.dumps(spec)},files={'file':('source.mp4',stream,'video/mp4')},headers={'X-Ember-Request':'1'},timeout=60)
  r.raise_for_status();ident=r.json()['id'];(evidence/'project-id.txt').write_text(ident)
  print('project',ident,flush=True)
 last=None
 for _ in range(900):
  r=httpx.get('http://127.0.0.1:8890/dubbing/'+ident,timeout=20);r.raise_for_status();row=r.json()
  stage=(row['status'],row['stage'])
  if stage!=last:print(stage,flush=True);last=stage
  if row['status'] not in ('queued','running'):
   (evidence/'result.json').write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
   print(json.dumps({k:row.get(k) for k in ('status','error_key','duration','speakers','segments')},ensure_ascii=False),flush=True);return
  time.sleep(2)
 raise TimeoutError('acceptance_timeout')
if __name__=='__main__':main()
