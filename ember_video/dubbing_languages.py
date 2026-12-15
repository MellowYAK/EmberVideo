"""Per-window language identification, with advisory user hints."""
import math
SOURCE_LANGUAGES=('ru','he','en','ar')

def windows(turns,duration,max_seconds=4):
    intervals=[]
    for turn in sorted(turns,key=lambda t:t['start']):
        a=max(0,float(turn['start']));b=min(duration,float(turn['end']))
        if b<=a:continue
        if intervals and a<=intervals[-1][1]+.15:intervals[-1][1]=max(b,intervals[-1][1])
        else:intervals.append([a,b])
    if not intervals:intervals=[[0,duration]]
    result=[]
    for a,b in intervals:
        count=max(1,math.ceil((b-a)/max_seconds))
        for i in range(count):result.append((a+(b-a)*i/count,a+(b-a)*(i+1)/count))
    return result

def choose_language(detected,probability,probabilities,hints):
    scores=dict(probabilities)
    candidates=[(scores.get(code,0),code) for code in hints if code in SOURCE_LANGUAGES]
    if candidates:
        score,code=max(candidates)
        # Hints are advisory: a confidently detected different language is retained.
        if code!=detected and probability<.65 and score>=.1:
            return code,score,True
    return detected,probability,probability<.65

def transcribe_windows(model,wave,turns,hints,check,report,language=None):
    words=[];detections=[];sr=16000;duration=len(wave)/sr
    for start,end in windows(turns,duration):
        check();left=max(0,start-.25);right=min(duration,end+.25);chunk=wave[round(left*sr):round(right*sr)]
        if language:
            detected=None;chosen=language;confidence=None;uncertain=False
        else:
            detected,probability,probabilities=model.detect_language(audio=chunk)
            chosen,confidence,uncertain=choose_language(detected,probability,probabilities,hints)
        detections.append(dict(start=start,end=end,language=chosen,confidence=confidence,uncertain=uncertain,detected=detected,language_source='user' if language else 'detected'))
        segments,_=model.transcribe(chunk,language=chosen,word_timestamps=True,vad_filter=False,condition_on_previous_text=False,beam_size=5)
        for seg in segments:
            if seg.no_speech_prob>.7:continue
            for w in seg.words or []:
                a=max(0,left+float(w.start));b=min(duration,left+float(w.end))
                if b>a and start<=(a+b)/2<end:words.append(dict(start=a,end=b,text=w.word,probability=float(w.probability),language=chosen,language_uncertain=uncertain))
        report(end/duration)
    return (words if language else repair_language_outliers(model,wave,words,detections,check)),detections


def repair_language_outliers(model,wave,words,detections,check):
    sr=16000;duration=len(wave)/sr
    # Isolated weak language flips on shared loanwords should not create a new language.
    for i in range(1,len(detections)-1):
        item=detections[i];before=detections[i-1];after=detections[i+1]
        check()
        contextual=False;replacement=before['language']
        if item['language'] not in SOURCE_LANGUAGES:
            left=max(0,item['start']-10);right=min(duration,item['end']+10)
            context,confidence,_=model.detect_language(audio=wave[round(left*sr):round(right*sr)])
            anchored=before['language']==after['language']==context and min(before['confidence'],after['confidence'])>.85
            contextual=context in SOURCE_LANGUAGES and confidence>.85 and (item['uncertain'] or anchored)
            if contextual:replacement=context
        isolated=item['uncertain'] and before['language']==after['language']!=item['language'] and item['start']-before['end']<.5 and after['start']-item['end']<.5
        if contextual or isolated:
            item['language']=replacement;item['context_corrected']=True
            # Recognition is repeated in the corrected language, never relabel text alone.
            start,end=item['start'],item['end'];left=max(0,start-.25);right=min(duration,end+.25)
            words=[w for w in words if not start<=(w['start']+w['end'])/2<end]
            parts,_=model.transcribe(wave[round(left*sr):round(right*sr)],language=item['language'],word_timestamps=True,vad_filter=False,condition_on_previous_text=False,beam_size=5)
            for part in parts:
                if part.no_speech_prob>.7:continue
                for w in part.words or []:
                    a=left+float(w.start);b=left+float(w.end)
                    if b>a and start<=(a+b)/2<end:words.append(dict(start=a,end=b,text=w.word,probability=float(w.probability),language=item['language'],language_uncertain=True))
    return sorted(words,key=lambda w:w['start'])


def language_regions(detections,code,max_gap=.5):
    regions=[]
    for item in detections:
        if item['language']!=code:continue
        if regions and item['start']-regions[-1][1]<=max_gap:regions[-1][1]=item['end']
        else:regions.append([item['start'],item['end']])
    return regions
