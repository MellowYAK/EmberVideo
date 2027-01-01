"""Restore the spelling of the script in captions, never alter word times."""
import re
from difflib import SequenceMatcher
from .voice_pronunciation import apply


def tokens(text):
    return re.findall(r"\S+", re.sub(r"\[[^\]]*\]", " ", text))


def normal(text):
    return ''.join(c for c in text.casefold() if c.isalnum())


def restore(words, text, rules, letters=None):
    original=tokens(text)
    spoken=tokens(apply(re.sub(r"\[[^\]]*\]", " ", text),rules,letters))
    affected=set()
    for tag,a,b,c,d in SequenceMatcher(None,list(map(normal,original)),list(map(normal,spoken)),autojunk=False).get_opcodes():
        if tag!='equal':affected.update(range(a,b))
    result=[dict(w) for w in words]
    for tag,a,b,c,d in SequenceMatcher(None,list(map(normal,original)),[normal(w['text']) for w in words],autojunk=False).get_opcodes():
        # Only equal-length substitutions can retain measured per-word times.
        # Missing/extra recognized words remain available for manual review.
        if tag=='replace' and b-a==d-c:
            for i,j in zip(range(a,b),range(c,d)):
                if i in affected:
                    result[j].update(text=original[i],recognized_text=words[j]['text'],spelling_source='script_pronunciation')
    return result


def plain(text):
    """Reading marks (niqqud, Russian stress) guide the voice and are not shown in captions."""
    return re.sub('[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7\u0301]','',text)


def from_script(words,text):
    """Correct misheard words of a narration that was generated from this very text."""
    script=[w for w in tokens(text) if normal(plain(w))]
    heard=[normal(plain(w['text'])) for w in words]
    steps=SequenceMatcher(None,[normal(plain(w)) for w in script],heard,autojunk=False).get_opcodes()
    # Without broad agreement this is not a reading of the text, so nothing is certain.
    if sum(d-c for tag,a,b,c,d in steps if tag=='equal')<len(words)/2:return words
    result=[dict(w) for w in words]
    for tag,a,b,c,d in steps:
        # The same number of words keeps every measured time. A long garbled part is left for review.
        if tag=='replace' and b-a==d-c<=3:
            for i,j in zip(range(a,b),range(c,d)):result[j].update(text=plain(script[i]),recognized_text=words[j].get('recognized_text') or words[j]['text'],spelling_source=words[j].get('spelling_source') or 'script')
    return result


def for_audio(words,ident,text=None):
    import json
    from .media import AUDIO_HOME
    path=AUDIO_HOME/'jobs'/ident/'spec.json'
    if not path.is_file():return words
    spec=json.loads(path.read_text(encoding='utf-8'))
    words=restore(words,text if text is not None else spec.get('text',''),spec.get('pronunciations',{}),spec.get('letter_rules',{}))
    # Uploaded and recorded audio has no script of its own, so its captions stay as heard.
    return from_script(words,spec.get('text','')) if spec.get('mode')=='tts' else words


def for_project(words,project,scenes):
    if project.get('audio_job_id'):
        return for_audio(words,project['audio_job_id'],' '.join(s.get('script','') for s in project['scenes']))
    result=[dict(w) for w in words]
    for scene in scenes:
        if not scene.get('audio_job_id'):continue
        indexes=[i for i,w in enumerate(result) if scene['start']<=(w['start']+w['end'])/2<scene['start']+scene['duration']]
        restored=for_audio([result[i] for i in indexes],scene['audio_job_id'],scene.get('script',''))
        for i,w in zip(indexes,restored):result[i]=w
    return result
