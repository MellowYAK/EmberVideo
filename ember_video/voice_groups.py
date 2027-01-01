"""Folders for voices: one person, several variations, with folders inside folders.

A folder is only a name kept in Ember's own data. Voice files and voice IDs stay as they are,
so projects, profiles and other programs keep finding every voice. A folder inside another one
is written as a path: "Mike/Expressive/Angry".
"""
import hashlib,json
from pathlib import Path

LIMITS={'group':300,'variation':40}
NAME,DEPTH=60,5

def clean(field,value):
    if field=='group':
        parts=[' '.join(p.split()) for p in str(value or '').split('/')];parts=[p for p in parts if p]
        if len(parts)>DEPTH or any(len(p)>NAME for p in parts):raise ValueError(field)
        return '/'.join(parts)
    value=' '.join(str(value or '').split())
    if len(value)>LIMITS[field]:raise ValueError(field)
    return value

def path(home):return Path(home)/'voice-groups.json'
def before(home):return Path(home)/'voice-groups.before.json'

def load(home):
    file=path(home)
    return json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}

def put(file,text):
    file.parent.mkdir(parents=True,exist_ok=True);part=file.with_suffix('.tmp');part.write_text(text,encoding='utf-8');part.replace(file)

def write(home,data):
    """Save, and keep the former state so that the last change can be undone. Returns a mark of the new state."""
    put(before(home),json.dumps(load(home),ensure_ascii=False,indent=1))
    put(path(home),json.dumps(data,ensure_ascii=False,indent=1));return mark(home)

def mark(home):return hashlib.sha256(json.dumps(load(home),sort_keys=True).encode()).hexdigest()[:24]

def undo(home,expected):
    """Take back the last change, only if nothing was changed after it."""
    if mark(home)!=expected or not before(home).is_file():raise ValueError('changed')
    write(home,json.loads(before(home).read_text(encoding='utf-8')))

def inside(group,folder):
    """True for the folder itself and everything below it. The top level holds everything."""
    return not folder or group==folder or group.startswith(folder+'/')

def parent(folder):return folder.rpartition('/')[0]
def join(*parts):return '/'.join(p for p in parts if p)

def existing(data,name):
    """The same folder name in other letter case is the same folder, at every level."""
    groups=[v['group'] for v in data.values() if v.get('group')];found=''
    for part in name.split('/') if name else []:
        wanted=join(found,part);depth=wanted.count('/')+1
        found=next((known for known in ('/'.join(g.split('/')[:depth]) for g in groups if g.count('/')+1>=depth) if known.casefold()==wanted.casefold()),wanted)
    return found

def change(data,ident,**fields):
    row={**data.get(ident,{}),**{k:clean(k,v) for k,v in fields.items() if v is not None}}
    if row.get('group'):row['group']=existing({k:v for k,v in data.items() if k!=ident},row['group'])
    # An empty folder name is kept: it says that a copy was taken out of its source's folder.
    data[ident]={k:v for k,v in row.items() if v or k=='group'}

def assign(home,ident,**fields):
    data=load(home);change(data,ident,**fields);write(home,data)

def relocate(data,source,target):
    """Everything in source, with its subfolders, goes to target. What is already in target stays."""
    own=source!=target and inside(target,source)
    for row in data.values():
        group=row.get('group') or ''
        if group and inside(group,source) and not (own and inside(group,target)):row['group']=clean('group',target+group[len(source):])

def move(home,source,target='',contents=False):
    """Move a folder into another one, or only what it holds. An empty target is the top level."""
    data=load(home);source=existing(data,clean('group',source));target=existing(data,clean('group',target))
    if not source or not any(inside(v.get('group') or '',source) and v.get('group') for v in data.values()):raise KeyError(source)
    if not contents:
        if inside(target,source):raise ValueError('inside')
        target=existing({k:v for k,v in data.items() if not inside(v.get('group') or '',source)},join(target,source.rpartition('/')[2]))
    if target==source:return source,mark(home)
    if target:relocate(data,source,target)
    else:
        # To the top level: voices leave their folder, and subfolders become main folders.
        for row in data.values():
            group=row.get('group') or ''
            if group and inside(group,source):row['group']=existing({},group[len(source)+1:])
    return target,write(home,data)

def save(home,name,voices,previous=''):
    """Put voices in a folder. With previous, the folder is renamed or moved with its subfolders and directly holds exactly these voices."""
    name=clean('group',name);previous=clean('group',previous)
    if not name:raise ValueError('group')
    data=load(home);keep={v['id'] for v in voices}
    if previous:
        previous=existing(data,previous)
        if name!=previous and name.startswith(previous+'/'):raise ValueError('inside')
        for ident,row in data.items():
            if row.get('group')==previous and ident not in keep:row['group']=''
        # A rename that only changes letter case must not find the old spelling.
        name=existing({k:v for k,v in data.items() if not inside(v.get('group') or '',previous)},name)
        if name!=previous:relocate(data,previous,name)
    else:name=existing(data,name)
    for row in voices:
        change(data,row['id'],variation=row.get('variation'));data[row['id']]['group']=name
    write(home,data);return name

def remove(home,name):
    """The folder goes. What it holds moves one level up."""
    data=load(home);name=existing(data,clean('group',name))
    if name and parent(name):relocate(data,name,parent(name))
    elif name:
        for row in data.values():
            group=row.get('group') or ''
            if group and inside(group,name):row['group']=group[len(name)+1:]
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
