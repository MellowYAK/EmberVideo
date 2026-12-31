"""Optional public reference voices and original starter music. No private voice data."""
import subprocess,time,hashlib,io,json,math,os,tempfile,wave,struct
from pathlib import Path

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def voice_entries(root,packs):
    manifest=json.loads((root/'assets/local_voices/manifest.json').read_text(encoding='utf-8'))
    allowed={'CC0-1.0','CC-BY-4.0','CC-BY-SA-4.0'}
    for entry in manifest:
        ident=entry.get('id','');name=entry.get('file','');src=entry.get('source','')
        if 'voices-'+entry.get('language','') not in packs or entry.get('license') not in allowed:continue
        if not ident.startswith('library_') or 'mike' in json.dumps(entry,ensure_ascii=False).casefold() or Path(name).name!=name:continue
        if not entry.get('sha256') or not src.startswith('https://'):continue
        # Only precise direct files or the documented exact FLEURS rows can be reconstructed.
        # Other recorded/extracted references require the owner-approved, hash-verified source files.
        if not (src.lower().endswith(('.wav','.mp3')) or ('/datasets/google/fleurs/' in src and 'source_row' in entry)):continue
        yield entry

def publish(staged,dest):
    # Python creates TemporaryDirectory with a private Windows ACL that a move keeps.
    # A file created in the destination folder inherits that folder's access instead.
    import shutil
    pending=dest.with_name(dest.name+'.ember-new')
    try:
        shutil.copyfile(staged,pending)
        os.replace(pending,dest)
    finally:pending.unlink(missing_ok=True)

def inherit_access(path):
    """Restore inherited access on one installer-owned file. Never changes folders."""
    if os.name!='nt':return True
    icacls=Path(os.environ.get('WINDIR',r'C:\Windows'))/'System32/icacls.exe'
    try:
        return subprocess.run([str(icacls),str(path),'/reset','/Q'],stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).returncode==0
    except (OSError,subprocess.SubprocessError):return False

def install_voice(root,entry,fetch,pip,run,env):
    dest=root/'assets/local_voices'/entry['file']
    expected=entry['sha256']
    if dest.is_file() and digest(dest)==expected:
        print('Reusing '+entry['file'],flush=True);return
    dest.parent.mkdir(parents=True,exist_ok=True)
    url=entry['source']
    # Stage on the destination volume; leave the existing reference intact on failure.
    with tempfile.TemporaryDirectory(prefix='ember-reference-',dir=dest.parent) as tmp:
        staged=Path(tmp)/dest.name
        if url.lower().endswith(('.wav','.mp3')):
            fetch(url,staged,expected)
        else:
            py=env(root/'.tools/setup/reference-venv')
            source=root/'.tools/cache/public-voices'/(hashlib.sha256(url.encode()).hexdigest()+'.parquet')
            fetch(url,source)
            pip(py,'pyarrow==20.0.0',limit=1800)
            pip(py,'soundfile==0.13.1',limit=1800)
            for attempt in range(2):
                try:
                    run(py,Path(__file__).resolve(),'--fleurs',source,str(entry['source_row']),entry['source_path'],staged,expected)
                    if digest(staged)!=expected:raise ValueError('Reference digest mismatch')
                    break
                except (ValueError,subprocess.CalledProcessError):
                    if attempt:raise
                    print('Repairing cached reference source: '+entry['file'],flush=True)
                    source.rename(source.with_name(source.name+'.rejected-'+str(time.time_ns())))
                    fetch(url,source)
        if digest(staged)!=expected:
            raise ValueError('Public reference reconstruction hash mismatch: '+entry['file'])
        if dest.is_file():
            old_hash=digest(dest)
            backup=dest.with_name(dest.name+'.damaged-'+old_hash)
            if not backup.exists():
                publish(dest,backup)
            elif not backup.is_file() or digest(backup)!=old_hash:
                raise ValueError('Existing reference backup does not match: '+entry['file'])
        publish(staged,dest)
    print('Installed '+entry['file'],flush=True)

def normalize(staged,expected):
    import soundfile as sf
    samples,rate=sf.read(str(staged),dtype='int16',always_2d=True)
    sf.write(str(staged),samples,rate,subtype='PCM_16')
    if digest(staged)!=expected:
        with wave.open(str(staged),'wb') as wav:
            wav.setnchannels(samples.shape[1]);wav.setsampwidth(2);wav.setframerate(rate)
            wav.writeframes(samples.astype('<i2').tobytes())

def fleurs(source,row_no,source_path,target,expected):
    import pyarrow.parquet as pq
    import soundfile as sf
    import numpy as np
    table=pq.ParquetFile(source)
    # Prefer the recorded row. Converted Parquet revisions can reorder rows.
    def candidates():
        for direct in (True,False):
            offset=0
            for batch in table.iter_batches(batch_size=16,columns=['audio']):
                if direct and offset>row_no:break
                for index in range(len(batch)):
                    if (offset+index==row_no)!=direct:continue
                    data=batch.column(0)[index].as_py()
                    if data and Path(data.get('path') or '').name==Path(source_path).name:
                        yield data['bytes']
                offset+=len(batch)
    for raw in candidates():
        if hashlib.sha256(raw).hexdigest()==expected:
            target.write_bytes(raw)
            return
        samples,rate=sf.read(io.BytesIO(raw),dtype='float32',always_2d=True)
        if samples.shape[1]!=1:continue
        scaled=np.clip(samples,-1,1)
        for pcm in (samples,scaled*32767,np.rint(scaled*32767),np.clip(scaled*32768,-32768,32767)):
            if pcm is not samples:pcm=pcm.astype('<i2')
            sf.write(str(target),pcm,rate,subtype='PCM_16')
            if digest(target)==expected:return
            normalize(target,expected)
            if digest(target)==expected:return
    raise ValueError('No matching FLEURS reference identity and SHA-256')

def install_music(root):
    # Deterministic original instrumental loops, not imported commercial or Mixkit tracks.
    rate=24000
    tracks=[('Copper Ambient', (130.813,164.814,195.998), 16, 'ambient','calm',75),
            ('Studio Pulse', (110,164.814,220), 12, 'electronic','energetic',110),
            ('Opening Light',(146.832,184.997,220),16,'cinematic','hopeful',90),
            ('Quiet Focus',(98,146.832,196),20,'ambient','focused',60)]
    for title,notes,seconds,genre,mood,bpm in tracks:
        ident=hashlib.sha256(('ember-original-music-v1:'+title).encode()).hexdigest()[:32]
        folder=root/'.tools/ember-video/media/music'/ident
        audio=folder/'audio.wav'
        valid=False
        if audio.exists():
            try:
                with wave.open(str(audio),'rb') as f:
                    valid=(f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes())==(2,2,rate,seconds*rate) and len(f.readframes(seconds*rate))==seconds*rate*4
            except (EOFError,OSError,wave.Error):pass
        if valid and (folder/'meta.json').is_file():continue
        if audio.exists() and not valid:audio.rename(audio.with_name('audio.saved-'+str(time.time_ns())))
        folder.mkdir(parents=True,exist_ok=True)
        pending=folder/'audio.wav.part'
        with wave.open(str(pending),'wb') as wav:
            wav.setnchannels(2);wav.setsampwidth(2);wav.setframerate(rate)
            for second in range(seconds):
                buf=bytearray()
                for j in range(rate):
                    t=second+j/rate
                    env=min(1,t/0.3,(seconds-t)/0.4)
                    pulse=.55+.45*math.sin(2*math.pi*(bpm/60)*t)**2
                    v=sum(math.sin(2*math.pi*f*t)*.07 for f in notes)*env*pulse
                    q=int(max(-1,min(1,v))*32767)
                    buf.extend(struct.pack('<hh',q,q))
                wav.writeframes(buf)
        if valid:pending.unlink()
        else:os.replace(pending,audio)
        import shutil
        if not (folder/'original').exists():shutil.copyfile(audio,folder/'original')
        if (folder/'meta.json').exists():continue
        data=dict(id=ident,name=title,description='Original Ember Video starter instrumental loop',tags=['starter','instrumental'],genre=genre,category='Ember starter music',favorite=False,culture='',mood=mood,occasion='',pace='slow' if bpm<85 else 'medium',bpm=bpm,source='Ember Video original procedural composition',license_note='Original starter track; CC0-1.0',trim_start=0,trim_end=None,revision=1,duration=seconds,original_name=title+'.wav',archived=False)
        pending=folder/'meta.json.part';pending.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(pending,folder/'meta.json')
        print('Installed music: '+title,flush=True)

if __name__=='__main__':
    import sys
    if len(sys.argv)==4 and sys.argv[1]=='--normalize':
        normalize(Path(sys.argv[2]),sys.argv[3]);raise SystemExit(0)
    if len(sys.argv)!=7 or sys.argv[1]!='--fleurs':raise SystemExit('Invalid arguments')
    fleurs(Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4],Path(sys.argv[5]),sys.argv[6])
