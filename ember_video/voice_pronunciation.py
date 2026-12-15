"""Literal pronunciation aliases, independent of voice and displayed text."""
import re

def validate(rules):
    if len(rules)>32:raise ValueError('pronunciation_invalid')
    for source,target in rules.items():
        if not source.strip() or not target.strip() or len(source)>100 or len(target)>100 or any(c in source+target for c in '\n\r[]'):
            raise ValueError('pronunciation_invalid')
    return rules

def apply(text,rules,letters=None):
    validate(rules)
    letters=letters or {}
    validate(letters)
    if not rules and not letters:return text
    # One pass prevents replacements from triggering other replacements.
    keys=sorted(rules,key=len,reverse=True)
    alternatives=[]
    if keys:alternatives.append(r'(?<!\w)(?P<word>'+ '|'.join(re.escape(k) for k in keys)+r')(?!\w)')
    if letters:alternatives.append(r'(?P<letter>'+ '|'.join(re.escape(k) for k in sorted(letters,key=len,reverse=True))+r')')
    return ''.join(piece if piece.startswith('[') else re.sub('|'.join(alternatives),lambda match:rules[match[0]] if match.lastgroup=='word' else letters[match[0]],piece) for piece in re.split(r'(\[[^\]]*\])',text))
