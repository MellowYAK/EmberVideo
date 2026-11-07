"""Optional platform caption evidence; never substitutes unreviewed text for ASR."""
import hashlib
import html
import json
import re
from urllib.parse import urlsplit,parse_qs
from .voice_job_io import write_json,read_json

LIMIT=4*1024*1024

def clean(text):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>','',text)).split())[:2000]

def parse(raw,ext):
    cues=[]
    if ext=='json3':
        for e in json.loads(raw).get('events',[]):
            start=float(e.get('tStartMs',0))/1000
            end=start+float(e.get('dDurationMs',0))/1000
            text=clean(''.join(s.get('utf8','') for s in e.get('segs',[])))
            if text and 0<=start<end<=3600:cues.append(dict(start=start,end=end,text=text))
    else:
        def seconds(value):
            parts=value.replace(',','.').split(':');return sum(float(x)*60**i for i,x in enumerate(reversed(parts)))
        for block in re.split(r'\n\s*\n',raw.replace('\r','')):
            lines=block.splitlines()
            for i,line in enumerate(lines):
                m=re.match(r'((?:\d+:)?\d{2}:\d{2}[.,]\d+)\s+-->\s+((?:\d+:)?\d{2}:\d{2}[.,]\d+)',line)
                if m:
                    start,end=map(seconds,m.groups());text=clean(' '.join(lines[i+1:]))
                    if text and 0<=start<end<=3600:cues.append(dict(start=start,end=end,text=text))
                    break
    result=[]
    for cue in sorted(cues,key=lambda x:x['start'])[:4000]:
        if result and cue['text']==result[-1]['text'] and cue['start']<result[-1]['end']:
            result[-1]['end']=max(result[-1]['end'],cue['end'])
        else:result.append(cue)
    return result

def candidates(info):
    tracks=[]
    for field,kind in [('subtitles','platform'),('automatic_captions','automatic')]:
        for language,formats in (info.get(field) or {}).items():
            base=language.split('-')[0]
            if base not in ('he','iw','ru','ar','en'):continue
            formats=[f for f in formats if f.get('ext') in ('json3','vtt','srt') and not parse_qs(urlsplit(f.get('url','')).query).get('tlang')]
            if not formats:continue
            fmt=min(formats,key=lambda x:('json3','vtt','srt').index(x['ext']))
            tracks.append(dict(language='he' if base=='iw' else base,language_tag=language,kind=kind,format=fmt))
    preferred=(info.get('language') or '').split('-')[0]
    result=[];seen=set()
    for track in sorted(tracks,key=lambda x:(x['language']!=preferred,x['kind']!='platform',not x['language_tag'].endswith('-orig'))):
        key=(track['language'],track['kind'])
        if key not in seen:result.append(track);seen.add(key)
    return result[:4]

def collect(info,client,folder,check=lambda:None):
    folder.mkdir(parents=True,exist_ok=True)
    result=dict(status='unavailable',tracks=[],errors=[])
    for index,track in enumerate(candidates(info)):
        check();fmt=track.pop('format')
        try:
            if 'data' in fmt:raw=fmt['data'].encode('utf-8')
            else:
                url=fmt.get('url','')
                if urlsplit(url).scheme not in ('https','http'):continue
                with client.urlopen(url) as response:raw=response.read(LIMIT+1)
            if len(raw)>LIMIT:raise ValueError('caption_limit')
            cues=parse(raw.decode('utf-8-sig'),fmt['ext'])
            if not cues:continue
            name=f'caption-{index}.{fmt["ext"]}';folder.mkdir(parents=True,exist_ok=True);(folder/name).write_bytes(raw)
            result['tracks'].append(dict(track,id=f'caption-{index}',format=fmt['ext'],sha256=hashlib.sha256(raw).hexdigest(),raw_file=name,cues=cues))
        except Exception as error:result['errors'].append(dict(language=track['language'],type=type(error).__name__))
    result['status']='available' if result['tracks'] else 'failed' if result['errors'] else 'unavailable'
    write_json(folder/'source-captions.json',result)
    return result

def evidence(row,manifest):
    matches={}
    for segment in row.get('segments',[]):
        language=segment.get('language') or row.get('source_language')
        items=[]
        for track in manifest.get('tracks',[]):
            if track['language']!=language:continue
            for cue in track['cues']:
                if cue['start']<segment['end'] and cue['end']>segment['start']:
                    items.append(dict(track_id=track['id'],kind=track['kind'],language=track['language'],**cue))
                    if len(items)>=4:break
            if len(items)>=4:break
        if items:matches[segment['id']]=items
    return matches
