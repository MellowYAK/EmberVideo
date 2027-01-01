"""Read-only product documentation and shared release history."""
import html,json,re
from fastapi import APIRouter,Query
from fastapi.responses import HTMLResponse,FileResponse
from .i18n import ROOT,CATALOGS,ENGLISH,language,selected
from . import whats_new

router=APIRouter()
router.include_router(whats_new.router)
SECTIONS=('start','projects','voice','training','editing','captions','images','motion','assets','music','sounds','publishing','tracking','chat','troubleshooting','dubbing','recovery','avoid','enhance')
LINKS=('/','/#home','/#studio','/#clone','/scene-builder','/#video','/text-image','/image-video','/#tools','/#music','/#sounds','/#social','/activity','/#api','http://127.0.0.1:8892','/dubbing-studio','/recovery','/word-avoidance','/enhance')

def render(page,lang):
    lang=selected(lang or language.get());cat=CATALOGS[lang]
    def tr(key):return html.escape(cat.get(key,CATALOGS['ru'].get(key,key)))
    def t(key):return tr('ui.local_voice.docs_'+key)
    def short(key):
        # Two sentences on the card; the rest opens on request.
        parts=re.split(r'(?<=[.!?]) ',t(key+'_body'));lead,rest=' '.join(parts[:2]),' '.join(parts[2:])
        return f'<p>{lead}</p>'+(f'<details class="more"><summary>{tr("ui.local_voice.shell_more")}</summary><p>{rest}</p></details>' if rest else '')
    releases=json.loads((ROOT/'app/guide_releases.json').read_text(encoding='utf-8'))
    body=f'<p class="lead">{t(page+"_intro")}</p>'
    if page=='help':
        body+='<div class="grid">'+''.join(f'<article id="{key}"><h2>{t(key+"_title")}</h2>{short(key)}<a href="{url}">{t("open")}</a></article>' for key,url in zip(SECTIONS,LINKS))+'</div>'
    else:
        body+=f'<article><h2>{t("version")} <bdi>{html.escape((ROOT/"VERSION").read_text().strip())}</bdi></h2><p>{t("about_body")}</p><a href="/help/readme">{t("archive")}</a></article>{whats_new.render(lang,tr)}<details class="history"><summary>{t("history")} ({len(releases)})</summary><p>{t("history_note")}</p>'
        def written(row):return all(row[k] in (ENGLISH if lang=='en' else cat) for k in ('added','changed','compatibility'))
        # Notes that exist only in Russian stay available, in one group after the translated ones.
        older=[row for row in releases if not written(row)]
        for row in [r for r in releases if written(r)]+older:
            if older and row is older[0]:body+=f'<details class="history"><summary>{t("older")} ({len(older)})</summary>'
            body+=f'<details id="v{row["version"]}"'+f'><summary><bdi>{row["version"]}</bdi> · <time>{row["date"]}</time></summary>'
            for kind in ('added','changed','compatibility'):
                key=row[kind];fallback=key not in cat or lang=='en' and key not in ENGLISH
                body+=f'<h3>{t(kind)}</h3>'+(f'<small>{t("legacy")}</small>' if fallback else '')+f'<p lang="{"ru" if fallback else lang}" dir="{"ltr" if fallback else "auto"}">{tr(key)}</p>'
            body+='</details>'
        body+='</details>'*(2 if older else 1)
    return f'''<!doctype html><html lang="{lang}" dir="{'rtl' if lang=='he' else 'ltr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t(page)}</title><link rel="stylesheet" href="/help/style.css"><link rel="stylesheet" href="/shell.css"></head><body><script src="/shell.js"></script><main><header><h1>{t(page)}</h1></header>{body}</main></body></html>'''

@router.get('/help',response_class=HTMLResponse)
def help_page(lang:str|None=Query(None,pattern='^(en|ru|he)$')):return render('help',lang)

@router.get('/about',response_class=HTMLResponse)
def about_page(lang:str|None=Query(None,pattern='^(en|ru|he)$')):return render('about',lang)

@router.get('/help/style.css')
def stylesheet():return FileResponse(ROOT/'ember_video/help_pages.css')

@router.get('/help/readme')
def readme():return FileResponse(ROOT/'docs/archive/README_HISTORY.md',media_type='text/plain; charset=utf-8')
