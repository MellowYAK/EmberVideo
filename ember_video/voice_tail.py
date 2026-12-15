"""Conservative post-speech cleanup; uncertain alignment never removes audio."""
import re
import unicodedata


def tokens(text):
    text=unicodedata.normalize('NFC',text.lower()).replace('\u0301','').replace('ё','е')
    return re.findall(r'[а-яa-z0-9]+',text)


def clean_tail(wav, sr, expected, words):
    import numpy as np
    original=np.asarray(wav).reshape(-1)
    report=dict(action='kept',reason='text_mismatch',original_samples=len(original),removed_samples=0)
    wanted=tokens(expected)
    observed=[];ends=[];confidence=[]
    for word in words:
        parts=tokens(word['word'])
        observed.extend(parts);ends.extend([word['end']]*len(parts));confidence.extend([word['probability']]*len(parts))
    # Every expected token must be present in order, including the final word.
    if not wanted or observed[:len(wanted)]!=wanted:return original,report
    if min(confidence[max(0,len(wanted)-3):len(wanted)])<.8:
        report['reason']='uncertain_final_words';return original,report
    end=float(ends[len(wanted)-1]);report['last_word_end']=end
    if not np.isfinite(end) or end<=0 or end>=len(original)/sr:
        report['reason']='invalid_boundary';return original,report
    # Require 160 ms of actual quiet AFTER a 200 ms speech safety margin.
    # Do not rely on ASR timestamps alone, or silence within the sentence.
    frame=max(1,int(sr*.01));n=len(original)//frame
    if not n:return original,report
    rms=np.sqrt(np.mean(original[:n*frame].reshape(n,frame).astype('float64')**2,axis=1))
    threshold=min(.001,float(np.max(rms))*.01)
    quiet=rms<=threshold
    start=int(np.ceil((end+.2)*sr/frame))
    report['reason']='no_safe_silence'
    for i in range(start,min(n-15,start+100)):
        if not quiet[i:i+16].all():continue
        cut=(i+12)*frame
        removed=len(original)-cut
        if removed<int(sr*.2) or removed>min(sr*3,len(original)*.35):continue
        cleaned=original[:cut].copy()
        fade=min(int(sr*.01),len(cleaned))
        cleaned[-fade:]*=np.linspace(1,0,fade)
        report.update(action='trimmed',reason='verified_post_speech_gap',removed_samples=removed,cut_seconds=cut/sr)
        return cleaned,report
    return original,report


def inspect_tail(wav,sr,expected,recognizer):
    import numpy as np
    import librosa
    original=np.asarray(wav).reshape(-1)
    try:
        audio=librosa.resample(original.astype('float32'),orig_sr=sr,target_sr=16000)
        segments,_=recognizer.transcribe(audio,language='ru',word_timestamps=True,beam_size=5,condition_on_previous_text=False)
        words=[dict(word=w.word,end=w.end,probability=w.probability) for s in segments for w in s.words]
        result,report=clean_tail(original,sr,expected,words)
        report['recognized_words']=words
        return result,report
    except Exception as error:
        # Cleanup is optional. An ASR failure must not lose a finished recording.
        return original,dict(action='kept',reason='inspection_failed',error_type=type(error).__name__,removed_samples=0)
