"""Bounded, multilingual delivery markup. Same parser for game and studio."""
import json,re
from pathlib import Path
from functools import lru_cache
STYLES={
 'neutral':(.5,1,.35),'surprised':(.65,1,.55),'angry':(.65,1,.45),
 'sad':(.35,1,.6),'happy':(.6,1,.4),'curious':(.55,1,.55),
 'calm':(.35,1,.5),'storytelling':(.5,1,.5),'punchline':(.4,1,.6),
}
# Keep authored delivery dry: automatic phase-vocoder stretching can smear speech.
# Only the user's explicit speed setting may enable time stretching.
@lru_cache(maxsize=1)
def aliases():
    catalog=json.loads((Path(__file__).resolve().parents[1]/'app/locales/ru.json').read_text(encoding='utf-8'))
    return {alias.casefold():style for style in (*STYLES,'pause') for alias in catalog['server.speech.tag_aliases.'+style].split('|')}

def parse(text):
    spans=[];style=None;position=0;pending=0;marked=False
    for match in re.finditer(r'\[([^\[\]\n]+)\]',text):
        fragment=text[position:match.start()].strip()
        if fragment:spans.append(dict(text=fragment,style=style,pause_after=None,pause_before=pending));pending=0
        raw=match[1].strip();name,sep,value=raw.partition('=')
        tag=aliases().get(name.strip().casefold())
        if tag is None:raise ValueError('speech_markup_invalid')
        marked=True
        if tag=='pause':
            try:seconds=float(value) if sep else .6
            except ValueError:raise ValueError('speech_markup_invalid')
            if not 0<=seconds<=2:raise ValueError('speech_markup_invalid')
            if spans:spans[-1]['pause_after']=min(2,(spans[-1]['pause_after'] or 0)+seconds)
            else:pending=min(2,pending+seconds)
        else:
            if sep:raise ValueError('speech_markup_invalid')
            style=tag
        position=match.end()
    fragment=text[position:].strip()
    if fragment:spans.append(dict(text=fragment,style=style,pause_after=None,pause_before=pending))
    if (marked and not spans) or '[' in ''.join(s['text'] for s in spans) or ']' in ''.join(s['text'] for s in spans):raise ValueError('speech_markup_invalid')
    return dict(marked=marked,text=' '.join(s['text'] for s in spans) if marked else text,spans=spans)


def render_plan(spec,chunker):
    try:
        from voice_processing import phrases,narrative_phrases
    except ImportError:
        from scripts.voice_processing import phrases,narrative_phrases
    parsed=parse(spec['text']);segments=[]
    builder=narrative_phrases if spec.get('phrasing')=='narrative' else phrases
    if not parsed['marked']:
        kwargs=dict(paragraph_pause=spec.get('paragraph_pause',.8),question_pause=spec.get('question_pause',.6)) if spec.get('phrasing')=='narrative' else {}
        return [dict(text=t,pause_after=min(2,p*spec.get('auto_pause_scale',1)),pause_before=0,expression=spec.get('expression',.5),speed=spec.get('speed',1)) for t,p in builder(spec['text'],spec.get('sentence_pause',.16),spec.get('comma_pause',0),chunker,**kwargs)]
    for span in parsed['spans']:
        expression,rate,pause=STYLES.get(span['style'],(spec.get('expression',.5),1,.35))
        # Explicit direction boundaries are the author's performance beats.
        pieces=chunker(span['text'])
        for index,piece in enumerate(pieces):
            segments.append(dict(text=piece,expression=expression,speed=max(.7,min(1.5,spec.get('speed',1)*rate)),pause_before=span['pause_before'] if index==0 else 0,pause_after=(span['pause_after'] if span['pause_after'] is not None else min(2,pause*spec.get('auto_pause_scale',1))) if index==len(pieces)-1 else .25*spec.get('auto_pause_scale',1)))
    if len(segments)>256:raise ValueError('speech_markup_invalid')
    return segments
