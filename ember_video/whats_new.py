"""What is new in each version: one text file and one picture for every feature.

assets/whats-new/<id>.json holds the version, the date, the kind and the text in three languages;
<id>.webp is its picture. A new feature is written with version "next", and
scripts/stamp_whats_new.py writes the real version when a release is made.
"""
import html,json,re
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from .i18n import ROOT

router=APIRouter()
FOLDER=ROOT/'assets/whats-new'
LANGUAGES=('en','ru','he')
KINDS=('new','better','fixed')
ID=re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
VERSION=re.compile(r'next|\d+\.\d+\.\d+(?:-rc\d+)?')
LINK=re.compile(r'/(?![/\\])[^\s"<>\\]*')

def checked(value):
    """One feature with known fields only. A bad file is an error, so a release cannot go out with it."""
    row={k:value[k] for k in ('id','version','kind')}
    if not ID.fullmatch(row['id']) or row['kind'] not in KINDS or not VERSION.fullmatch(row['version']):raise ValueError('whats_new')
    for key,limit in (('title',60),('text',300)):
        row[key]={lang:value[key][lang] for lang in LANGUAGES}
        if not all(isinstance(v,str) and 0<len(v.strip())<=limit for v in row[key].values()):raise ValueError('whats_new '+row['id']+' '+key)
    row.update(order=int(value.get('order',50)),date=str(value.get('date','')),link=value.get('link',''),picture=bool(value.get('picture')))
    if row['link'] and not LINK.fullmatch(row['link']):raise ValueError('whats_new '+row['id']+' link')
    return row

def features():
    return [checked({**json.loads(file.read_text(encoding='utf-8')),'picture':file.with_suffix('.webp').is_file()}) for file in sorted(FOLDER.glob('*.json'))]

def order(version):return tuple(map(int,re.findall(r'\d+',version)))

def versions():
    """Newest version first; inside a version, pictures first and then by order."""
    current=(ROOT/'VERSION').read_text(encoding='utf-8-sig').strip();found={}
    for row in features():found.setdefault(current if row['version']=='next' else row['version'],[]).append(row)
    return [(v,sorted(found[v],key=lambda r:(not r['picture'],r['order'],r['id']))) for v in sorted(found,key=order,reverse=True)]

def render(lang,tr):
    """Version history for the About page. tr gives an escaped interface text."""
    body=''
    for number,(version,rows) in enumerate(versions()):
        cards=''
        for row in rows:
            title,text=html.escape(row['title'][lang]),html.escape(row['text'][lang])
            picture=f'<a class="shot" href="/whats-new/{row["id"]}.webp"><img src="/whats-new/{row["id"]}.webp" width="1280" height="720" loading="lazy" alt="{title}"></a>' if row['picture'] else ''
            link=f'<a href="{html.escape(row["link"])}">{tr("ui.local_voice.docs_open")}</a>' if row['link'] else ''
            cards+=f'<article class="feature{"" if picture else " plain"}">{picture}<div><span class="kind {row["kind"]}">{tr("ui.local_voice.whats_new_"+row["kind"])}</span><h3>{title}</h3><p>{text}</p>{link}</div></article>'
        date=max(row['date'] for row in rows)
        when=f'<time datetime="{html.escape(date)}">{html.escape(".".join(reversed(date.split("-"))))}</time>' if date else ''
        body+=f'<details class="release" id="new-{version}"{" open" if number<2 else ""}><summary><span>{tr("ui.local_voice.whats_new_version")} <bdi>{version}</bdi></span>{when}</summary><div class="features">{cards}</div></details>'
    return body

@router.get('/whats-new/{ident}.webp')
def picture(ident:str):
    file=FOLDER/(ident+'.webp')
    if not ID.fullmatch(ident) or not file.is_file():raise HTTPException(404)
    return FileResponse(file,media_type='image/webp')
