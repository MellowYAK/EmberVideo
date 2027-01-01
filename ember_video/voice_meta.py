"""What a person reads before choosing a voice: short line, description, uses and tags."""
LANGUAGES=('he','ru','en')
USES=('story','podcast','ads','character','dialogue','learning','news','calm')
FIELDS=('tags','uses','tagline','description')
LIMITS={'tagline':120,'description':1000}

def clean_tags(value):
    """Up to 12 different tags of 30 characters, in the order they were given."""
    if not isinstance(value,(list,tuple)):raise ValueError('tags')
    found={}
    for tag in value:
        tag=' '.join(str(tag).split())
        if len(tag)>30:raise ValueError('tags')
        if tag:found.setdefault(tag.casefold(),tag)
    if len(found)>12:raise ValueError('tags')
    return list(found.values())

def clean_uses(value):
    if not isinstance(value,(list,tuple)) or any(use not in USES for use in value):raise ValueError('uses')
    return [use for use in USES if use in value]

def clean_text(field,value):
    """Text by interface language. An empty text removes that language."""
    if not isinstance(value,dict) or set(value)-set(LANGUAGES):raise ValueError(field)
    result={k:str(v or '').strip() for k,v in value.items()}
    if any(len(v)>LIMITS[field] for v in result.values()):raise ValueError(field)
    return result

def clean(row):
    """The valid part of details that came from a file or a catalog."""
    result={}
    for field in FIELDS:
        if not row.get(field):continue
        try:value=clean_tags(row[field]) if field=='tags' else clean_uses(row[field]) if field=='uses' else {k:v for k,v in clean_text(field,row[field]).items() if v}
        except ValueError:continue
        if value:result[field]=value
    return result

def missing(row):
    """Details a stranger needs, and this voice does not have yet."""
    result=[field for field in ('tagline','description') if not any((row.get(field) or {}).values())]
    result+=[field for field in ('uses','tags') if not row.get(field)]
    if row.get('language') not in LANGUAGES:result.append('language')
    if row.get('gender') not in ('male','female'):result.append('gender')
    return result
