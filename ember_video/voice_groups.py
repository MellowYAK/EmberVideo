"""Folders for voices: one person, several variations.

A folder is only a name kept in Ember's own data. Voice files and voice IDs stay as they are,
so projects, profiles and other programs keep finding every voice.
"""
import json
from pathlib import Path

LIMITS={'group':60,'variation':40}

def clean(field,value):
    value=' '.join(str(value or '').split())
    if len(value)>LIMITS[field]:raise ValueError(field)
    return value

def path(home):return Path(home)/'voice-groups.json'

def load(home):
    file=path(home)
    return json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}

def write(home,data):
    file=path(home);file.parent.mkdir(parents=True,exist_ok=True);part=file.with_suffix('.tmp')
    part.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf-8');part.replace(file)

def existing(data,name):
    """The same folder name in other letter case is the same folder."""
    return next((v['group'] for v in data.values() if v.get('group','').casefold()==name.casefold()),name)

def change(data,ident,**fields):
    row={**data.get(ident,{}),**{k:clean(k,v) for k,v in fields.items() if v is not None}}
    if row.get('group'):row['group']=existing({k:v for k,v in data.items() if k!=ident},row['group'])
    # An empty folder name is kept: it says that a copy was taken out of its source's folder.
    data[ident]={k:v for k,v in row.items() if v or k=='group'}

def assign(home,ident,**fields):
    data=load(home);change(data,ident,**fields);write(home,data)

def save(home,name,voices,previous=''):
    """Put voices in a folder. With previous, the folder is renamed and holds exactly these voices."""
    name=clean('group',name)
    if not name:raise ValueError('group')
    data=load(home);keep={v['id'] for v in voices}
    if previous:
        for ident,row in data.items():
            if row.get('group')==previous and ident not in keep:row['group']=''
        # A rename that only changes letter case must not find the old spelling.
        for ident in keep:
            if data.get(ident,{}).get('group')==previous:data[ident]['group']=''
    for row in voices:change(data,row['id'],group=name,variation=row.get('variation'))
    write(home,data);return name

def remove(home,name):
    data=load(home)
    for row in data.values():
        if row.get('group')==name:row['group']=''
    write(home,data)

def merge(home,rows):
    """Add group and variation to voices. A copy of a voice starts in the folder of its source."""
    data=load(home);result=[]
    for row in rows:
        own=data.get(row['id'],{});group=own.get('group')
        if group is None:group=data.get(row.get('source_voice_id') or '',{}).get('group')
        extra={k:v for k,v in (('group',group),('variation',own.get('variation'))) if v}
        result.append({**{k:v for k,v in row.items() if k not in LIMITS},**extra})
    return result
