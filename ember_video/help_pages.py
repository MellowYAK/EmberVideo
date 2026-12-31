"""Read-only product documentation and shared release history."""
import html,json
from fastapi import APIRouter,Query
from fastapi.responses import HTMLResponse,FileResponse
from .i18n import ROOT,CATALOGS,language,selected

router=APIRouter()
SECTIONS=('start','projects','voice','training','editing','captions','images','motion','assets','music','sounds','publishing','tracking','chat','troubleshooting','dubbing','recovery','avoid','enhance')
LINKS=('/','/#home','/#studio','/#clone','/scene-builder','/#video','/text-image','/image-video','/#tools','/#music','/#sounds','/#social','/activity','/#api','http://127.0.0.1:8892','/dubbing-studio','/recovery','/word-avoidance','/enhance')

def render(page,lang):
    lang=selected(lang or language.get());cat=CATALOGS[lang]
    def tr(key):return html.escape(cat.get(key,CATALOGS['ru'].get(key,key)))
    def t(key):return tr('ui.local_voice.docs_'+key)
    releases=json.loads((ROOT/'app/guide_releases.json').read_text(encoding='utf-8'))
    nav=''.join(f'<a href="{url}?lang={lang}"'+(' aria-current="page"' if name==page else '')+f'>{t(name)}</a>' for name,url in [('help','/help'),('about','/about')])
    body=f'<p class="lead">{t(page+"_intro")}</p>'
    if page=='help':
        body+='<div class="grid">'+''.join(f'<article id="{key}"><h2>{t(key+"_title")}</h2><p>{t(key+"_body")}</p><a href="{url}">{t("open")}</a></article>' for key,url in zip(SECTIONS,LINKS))+'</div>'
    else:
        body+=f'<article><h2>{t("version")} <bdi>{html.escape((ROOT/"VERSION").read_text().strip())}</bdi></h2><p>{t("about_body")}</p><a href="/help/readme">{t("archive")}</a></article><h2>{t("history")}</h2><p>{t("history_note")}</p>'
        for i,row in enumerate(releases):
            body+=f'<details id="v{row["version"]}"'+(' open' if i==0 else '')+f'><summary><bdi>{row["version"]}</bdi> Â· <time>{row["date"]}</time></summary>'
            for kind in ('added','changed','compatibility'):
                key=row[kind];fallback=key not in cat
                body+=f'<h3>{t(kind)}</h3>'+(f'<small>{t("legacy")}</small>' if fallback else '')+f'<p lang="{"ru" if fallback else lang}" dir="{"ltr" if fallback else "auto"}">{tr(key)}</p>'
            body+='</details>'
    return f'''<!doctype html><html lang="{lang}" dir="{'rtl' if lang=='he' else 'ltr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t(page)}</title><link rel="stylesheet" href="/help/style.css"><link rel="stylesheet" href="/shell.css"></head><body><script src="/shell.js"></script><main><nav><a href="/">{t('home')}</a>{nav}<a href="/{page}?lang={'ru' if lang=='he' else 'he'}">{t('switch')}</a></nav><header><span>{tr('ui.local_voice.brand')}</span><h1>{t(page)}</h1></header>{body}</main></body></html>'''

@router.get('/help',response_class=HTMLResponse)
def help_page(lang:str|None=Query(None,pattern='^(ru|he)$')):return render('help',lang)

@router.get('/about',response_class=HTMLResponse)
def about_page(lang:str|None=Query(None,pattern='^(ru|he)$')):return render('about',lang)

@router.get('/help/style.css')
def stylesheet():return FileResponse(ROOT/'ember_video/help_pages.css')

@router.get('/help/readme')
def readme():return FileResponse(ROOT/'README.md',media_type='text/plain; charset=utf-8')
