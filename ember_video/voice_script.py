"""Bounded declarative speech transformations; no eval, regex, files or network."""
import json,re

def parse(source):
    if not source.strip():return []
    if len(source)>16000:raise ValueError('voice_script_invalid')
    try:data=json.loads(source)
    except ValueError:raise ValueError('voice_script_invalid') from None
    if not isinstance(data,dict) or set(data)!={'version','rules'} or data['version']!=1:raise ValueError('voice_script_invalid')
    rules=data['rules']
    if not isinstance(rules,list) or len(rules)>32:raise ValueError('voice_script_invalid')
    for r in rules:
        if not isinstance(r,dict) or set(r)!={'scope','when','value','action','text'}:raise ValueError('voice_script_invalid')
        if not all(isinstance(v,str) for v in r.values()):raise ValueError('voice_script_invalid')
        if r['scope'] not in ('word','sentence','text') or r['when'] not in ('equals','starts_with','ends_with','contains'):raise ValueError('voice_script_invalid')
        if r['action'] not in ('replace','prepend','append','replace_match'):raise ValueError('voice_script_invalid')
        if not all(isinstance(r[k],str) and 0<len(r[k])<=500 for k in ('value','text')):raise ValueError('voice_script_invalid')
        if '[' in r['value'] or ']' in r['value']:raise ValueError('voice_script_invalid')
        # Validate inserted tags with the same grammar as synthesis.
        from scripts.speech_director import parse as markup
        try:markup(r['text'])
        except ValueError:raise ValueError('voice_script_invalid') from None
    return rules

def apply(text,source):
    for rule in parse(source):
        def change(match):
            unit=match[0] if hasattr(match,'group') else match
            leading=unit[:len(unit)-len(unit.lstrip())]
            trailing=unit[len(unit.rstrip()):]
            original=unit
            unit=unit.strip()
            value=rule['value']
            yes={'equals':lambda:unit==value,'starts_with':lambda:unit.startswith(value),'ends_with':lambda:unit.endswith(value),'contains':lambda:value in unit}[rule['when']]()
            if not yes:return original
            payload=rule['text']
            # Only this literal placeholder is expanded. No expressions execute.
            if rule['action']=='replace':result=payload.replace('{match}',unit)
            elif rule['action']=='prepend':result=payload+unit
            elif rule['action']=='append':result=unit+payload
            else:result=unit.replace(value,payload)
            return leading+result+trailing
        # Existing delivery tags are protected from word/sentence replacements.
        if rule['scope']=='text':text=change(text)
        else:
            pieces=re.split(r'(\[[^\]]*\])',text)
            pattern=r'[^\W_]+(?:[\u0300-\u036f\u0591-\u05c7][^\W_]*)*' if rule['scope']=='word' else r'[^.!?\n]+[.!?]?'
            text=''.join(p if p.startswith('[') else re.sub(pattern,change,p) for p in pieces)
        if len(text)>200000:raise ValueError('voice_script_invalid')
    return text

def prepare(spec):
    text=apply(spec.get('text',''),spec.get('voice_script',''))
    if spec.get('mode','tts')=='tts':
        from ember_video.word_avoidance import transform
        result=transform(text,spec.get('language','ru'))
        text=result['text']
        if result['matches'] and not re.search(r'\w',re.sub(r'\[[^\]]*\]','',text)):
            raise ValueError('text_invalid')
    return {**spec,'text':text}
