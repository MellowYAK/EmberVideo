"""Ordered speaker turns, resolved once before queuing; no overlapping playback."""
import re,json,time,math

TAG=re.compile(r'\[voice=([^\[\]\r\n]{1,150})\]')

def speaker_tag(value,resolve):
    # Keep exact legacy voice names (including pipes) valid.
    try:return resolve(value.strip()),{}
    except ValueError:pass
    parts=value.split('|');voice=resolve(parts[0].strip());options={}
    for part in parts[1:]:
        key,sep,raw=part.strip().partition('=')
        if not sep or key not in ('speed','volume') or key in options:raise ValueError('dialogue_settings_invalid')
        try:number=float(raw)
        except ValueError:raise ValueError('dialogue_settings_invalid') from None
        low,high=(.7,1.5) if key=='speed' else (0,2)
        if not math.isfinite(number) or not low<=number<=high:raise ValueError('dialogue_settings_invalid')
        options[key]=number
    return voice,options

def plan(spec,voices,settings):
    matches=list(TAG.finditer(spec['text']))
    if not matches:return None
    if len(matches)>64:raise ValueError('dialogue_invalid')
    def resolve(value):
        exact=[v for v in voices if v['id']==value]
        found=exact or [v for v in voices if v.get('name')==value]
        if len(found)!=1:raise ValueError('dialogue_voice_invalid')
        return found[0]['id']
    turns=[];voice=spec['voice'];position=0;options={}
    for match in matches+[None]:
        fragment=spec['text'][position:match.start() if match else len(spec['text'])].strip()
        if fragment:
            resolved=resolve(voice)
            saved=settings(resolved)
            turns.append({**spec,**saved,'text':fragment,'voice':resolved,'use_saved':False,
                          'pronunciations':{**saved.get('pronunciations',{}),**spec.get('pronunciations',{})},
                          'letter_rules':{**saved.get('letter_rules',{}),**spec.get('letter_rules',{})}})
            if spec.get('speed_override') is not None:turns[-1]['speed']=spec['speed_override']
            if 'speed' in options:turns[-1].update(speed=options['speed'],speed_override=options['speed'])
            turns[-1]['dialogue_volume']=options.get('volume',1)
        if match:voice,options=speaker_tag(match[1],resolve);position=match.end()
    if not turns or len(turns)>64:raise ValueError('dialogue_invalid')
    return turns

def render(engine,turns,folder,progress):
    import soundfile as sf
    import numpy as np
    began=time.perf_counter();sr=24000
    with sf.SoundFile(folder/'output.wav','w',samplerate=sr,channels=1,subtype='PCM_16') as stream:
        for i,turn in enumerate(turns):
            progress(stage='synthesizing',speaker_id=turn['voice'],completed=i,total=len(turns),fraction=i/len(turns),eta_seconds=None)
            child=folder/f'turn-{i:03d}';child.mkdir(exist_ok=True)
            (child/'spec.json').write_text(json.dumps(turn,ensure_ascii=False),encoding='utf-8')
            def advance(**values):
                fraction=values.get('fraction')
                values.update(completed=i,total=len(turns),speaker_id=turn['voice'],eta_seconds=None,
                              fraction=(i+(fraction or 0))/len(turns))
                progress(**values)
            engine.run(turn,child,advance)
            progress(stage='finishing')
            audio,rate=sf.read(child/'output.wav',dtype='float32')
            if audio.ndim>1:audio=audio.mean(axis=1)
            if rate!=sr:
                import librosa
                audio=librosa.resample(audio,orig_sr=rate,target_sr=sr)
            if i:stream.write(np.zeros(int(sr*.15),dtype=np.float32))
            # Apply gain after inference, once per turn, without normalizing it away.
            stream.write(np.clip(audio*turn.get('dialogue_volume',1),-1,1))
    return dict(audio='output.wav',duration=sf.info(folder/'output.wav').duration,elapsed=time.perf_counter()-began,speakers=list(dict.fromkeys(t['voice'] for t in turns)))
