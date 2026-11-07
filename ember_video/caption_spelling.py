"""Restore source spelling at pronunciation-rule positions, never alter word times."""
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


def for_audio(words,ident,text=None):
    import json
    from .media import AUDIO_HOME
    path=AUDIO_HOME/'jobs'/ident/'spec.json'
    if not path.is_file():return words
    spec=json.loads(path.read_text(encoding='utf-8'))
    return restore(words,text if text is not None else spec.get('text',''),spec.get('pronunciations',{}),spec.get('letter_rules',{}))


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
