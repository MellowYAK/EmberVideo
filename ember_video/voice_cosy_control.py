"""CosyVoice instructions and native event tokens, shared by training and inference."""
import re
from ember_video.i18n import translate

STYLES=('neutral','happy','sad','angry','tired','bored','sarcastic','curious','surprised','whisper','calm','storytelling','punchline')
EVENTS=('breath','noise','laughter','cough','clucking','accent','quick_breath','hissing','sigh','vocalized-noise','lipsmack','mn')

def instruction(style='neutral'):
    if style not in STYLES:raise ValueError('speech_markup_invalid')
    return translate('ui.local_voice.cosy_prompt_'+style)

def connected_chunks(text,limit=400):
    """Keep sentence context, with bounded fallback for a long single sentence."""
    result=[];current=''
    for sentence in re.split(r'(?<=[.!?…])\s+',text.strip()):
        sentence=' '.join(sentence.split())
        if not sentence:continue
        if len(sentence)>limit:
            if current:result.append(current);current=''
            for word in sentence.split():
                if len(word)>limit:raise ValueError('text_token_too_long')
                if current and len(current)+len(word)+1>limit:result.append(current);current=''
                current=(current+' '+word).strip()
        elif current and len(current)+len(sentence)+1>limit:
            result.append(current);current=sentence
        else:current=(current+' '+sentence).strip()
    if current:result.append(current)
    return result

def render_plan(spec,chunks=connected_chunks):
    style='neutral';pending=0.;parts=[];buf=''
    def flush():
        nonlocal buf,pending
        if buf.strip():
            for text in chunks(buf.strip()):
                parts.append(dict(text=text,style=style,instruction=instruction(style),speed=spec.get('speed',1),pause_before=pending,pause_after=0))
                pending=0.
        buf=''
    for token in re.split(r'(\[[^\]]*\])',spec.get('text','')):
        if not token.startswith('['):buf+=token;continue
        tag=token[1:-1].strip().lower()
        if tag in EVENTS:buf+='['+tag+']';continue
        if tag==style or (tag in ('reset','/style') and style=='neutral'):continue
        flush()
        if tag in STYLES:style=tag
        elif tag in ('reset','/style'):style='neutral'
        elif re.fullmatch(r'pause=(?:\d+(?:\.\d+)?|\.\d+)',tag):
            pause=float(tag.split('=')[1])
            if not 0<=pause<=10:raise ValueError('speech_markup_invalid')
            pending+=pause
        else:raise ValueError('speech_markup_invalid')
    flush()
    if not parts:raise ValueError('speech_markup_invalid')
    if pending:parts[-1]['pause_after']=pending
    return parts
