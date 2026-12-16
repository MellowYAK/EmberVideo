"""Optional public reference voices and original starter music. No private voice data."""
import hashlib,io,json,math,os,tempfile,wave,struct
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

def install_voice(root,entry,fetch,pip,run):
    import shutil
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
            py=root/'.venv/Scripts/python.exe'
            source=root/'.tools/cache/public-voices'/(hashlib.sha256(url.encode()).hexdigest()+'.parquet')
            fetch(url,source)
            pip(py,'pyarrow==20.0.0',limit=1800)
            pip(py,'soundfile==0.13.1',limit=1800)
            run(py,Path(__file__).resolve(),'--fleurs',source,str(entry['source_row']),entry['source_path'],staged)
            if digest(staged)!=expected:
                run(py,Path(__file__).resolve(),'--normalize',staged,expected)
        if digest(staged)!=expected:
            raise ValueError('Public reference reconstruction hash mismatch: '+entry['file'])
        if dest.is_file():
            old_hash=digest(dest)
            backup=dest.with_name(dest.name+'.damaged-'+old_hash)
            if not backup.exists():
                pending=Path(tmp)/'previous-reference'
                shutil.copyfile(dest,pending)
                os.replace(pending,backup)
            elif not backup.is_file() or digest(backup)!=old_hash:
                raise ValueError('Existing reference backup does not match: '+entry['file'])
        os.replace(staged,dest)
    print('Installed '+entry['file'],flush=True)

def normalize(staged,expected):
    import soundfile as sf
    samples,rate=sf.read(str(staged),dtype='int16',always_2d=True)
    sf.write(str(staged),samples,rate,subtype='PCM_16')
    if digest(staged)!=expected:
        with wave.open(str(staged),'wb') as wav:
            wav.setnchannels(samples.shape[1]);wav.setsampwidth(2);wav.setframerate(rate)
            wav.writeframes(samples.astype('<i2').tobytes())

def fleurs(source,row_no,source_path,target):
    import pyarrow.parquet as pq
    import soundfile as sf
    table=pq.ParquetFile(source)
    offset=0
    for batch in table.iter_batches(batch_size=32,columns=['audio']):
        if offset+len(batch)<=row_no:offset+=len(batch);continue
        data=batch.column(0)[row_no-offset].as_py()
        if Path(data.get('path') or '').name!=Path(source_path).name:raise ValueError('FLEURS source identity mismatch')
        samples,rate=sf.read(io.BytesIO(data['bytes']),dtype='int16',always_2d=True)
        if samples.shape[1]!=1:raise ValueError('Expected mono FLEURS reference')
        raw=data['bytes']
        if raw[:4]==b'RIFF' and raw[8:12]==b'WAVE':
            target.write_bytes(raw)
        else:
            sf.write(str(target),samples,rate,subtype='PCM_16')
        return
    raise ValueError('FLEURS source row missing')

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
        if (folder/'meta.json').is_file() and (folder/'audio.wav').is_file():continue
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
        os.replace(pending,folder/'audio.wav')
        import shutil
        shutil.copyfile(folder/'audio.wav',folder/'original')
        data=dict(id=ident,name=title,description='Original Ember Video starter instrumental loop',tags=['starter','instrumental'],genre=genre,category='Ember starter music',favorite=False,culture='',mood=mood,occasion='',pace='slow' if bpm<85 else 'medium',bpm=bpm,source='Ember Video original procedural composition',license_note='Original starter track; CC0-1.0',trim_start=0,trim_end=None,revision=1,duration=seconds,original_name=title+'.wav',archived=False)
        pending=folder/'meta.json.part';pending.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(pending,folder/'meta.json')
        print('Installed music: '+title,flush=True)

if __name__=='__main__':
    import sys
    if len(sys.argv)==4 and sys.argv[1]=='--normalize':
        normalize(Path(sys.argv[2]),sys.argv[3]);raise SystemExit(0)
    if len(sys.argv)!=6 or sys.argv[1]!='--fleurs':raise SystemExit('Invalid arguments')
    fleurs(Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4],Path(sys.argv[5]))
