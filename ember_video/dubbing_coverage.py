"""Coverage candidates and literal repetition preservation; no semantic guesses."""
import re

def uncovered(turns,words):
    spans=[]
    for turn in turns:
        pieces=[(turn['start'],turn['end'])]
        for w in words:
            left,right=w['start']-.2,w['end']+.2
            pieces=[part for a,b in pieces for part in ((a,min(b,left)),(max(a,right),b)) if part[1]-part[0]>=.8]
        spans.extend(pieces)
    merged=[]
    for a,b in sorted(spans):
        if merged and a<=merged[-1][1]+.2:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    return merged

def repetition_parts(text):
    parts=[];cursor=0
    for match in re.finditer(r'\b(\w+)(?:[\s,.!?;:]+\1\b)+',text,re.IGNORECASE):
        if match.start()>cursor:parts.append((text[cursor:match.start()],1))
        parts.append((match.group(1),len(re.findall(r'\w+',match.group(0)))))
        cursor=match.end()
    if cursor<len(text):parts.append((text[cursor:],1))
    return parts or [(text,1)]
