"""Local recording restoration interface."""
import html,json
from fastapi import APIRouter,HTTPException,Query,UploadFile
from fastapi.responses import HTMLResponse,FileResponse
from pydantic import Field
from .enhance_options import EnhanceOptions
from .config import ROOT,t
router=APIRouter(prefix='/enhance')

@router.get('/capabilities')
def capabilities():
    from .voice_enhance import available
    return dict(available=available(),methods=['denoise','enhance'],steps=[32,64,128],max_seconds=3600,local=True,output='wav',output_channels=1,language_conditioning=False,guide=t('enhance_studio_guide'))

class Retry(EnhanceOptions):
    job_id:str=Field(pattern='^[a-f0-9]{24}$')

@router.post('/reprocess')
async def reprocess(body:Retry):
    from . import voice_server as server
    folder=server.job_folder(body.job_id)
    if server.read_json(folder/'status.json').get('status')!='ready':raise HTTPException(409,t('enhance_studio_not_ready'))
    source=folder/'original.wav'
    if not source.exists():source=folder/'output.wav'
    if not source.exists():raise HTTPException(404,t('missing'))
    spec=dict(mode='enhance',use_saved=False,**body.model_dump(exclude={'job_id'}))
    with source.open('rb') as stream:
        return await server.submit(json.dumps(spec),UploadFile(file=stream,filename='source.wav'))

@router.get('',response_class=HTMLResponse)
def page(lang:str|None=Query(None,pattern='^(en|he|ru)$')):
    from .i18n import CATALOGS,language,selected
    lang=selected(lang or language.get())
    labels={k.split('enhance_studio_',1)[1]:v for k,v in CATALOGS[lang].items() if k.startswith('ui.local_voice.enhance_studio_')}
    def tr(k):return html.escape(labels[k])
    sliders=''.join(f'<label>{tr(k)}<input name="{k}" type="range" min="0" max="100" value="{value}"><output>{value}%</output></label>' for k,value in [('strength',65),('denoise',50)])
    data=json.dumps(labels,ensure_ascii=False).replace('<','\\u003c')
    return f'''<!doctype html><html lang="{lang}" dir="{'rtl' if lang=='he' else 'ltr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{tr('title')}</title><link rel="stylesheet" href="/enhance/style.css"><link rel="stylesheet" href="/shell.css"></head><body><script src="/shell.js"></script><header><a class="brand" href="/">◒ {tr('home')}</a><nav><a href="/activity">{tr('monitor')}</a><a href="/enhance?lang={'ru' if lang=='he' else 'he'}">{tr('language')}</a></nav></header><main><div class="heading"><p class="eyebrow">{tr('local')}</p><h1>{tr('title')}</h1><p>{tr('intro')}</p></div><form id="enhance-form"><div class="studio"><section class="workspace"><label class="dropzone" id="dropzone"><span class="upload-icon" aria-hidden="true">↑</span><strong>{tr('file')}</strong><span id="filename">{tr('empty')}</span><input id="file" type="file" multiple accept="audio/*,video/mp4,video/quicktime,video/webm" required></label><label class="history-label">{tr("history")}<select id="history"></select></label><p id="status" role="status"></p><section id="results" hidden><h2>{tr('compare')}</h2><button id="ab-switch" type="button">{tr('switch')}</button><div class="comparison"><article><h3>{tr('original')}</h3><audio id="original" controls></audio><a id="download-original" download>{tr('download')}</a></article><article><h3>{tr('result')}</h3><audio id="result" controls></audio><a id="download-result" download>{tr('download')}</a></article></div></section></section><aside class="controls"><h2>{tr('controls')}</h2><label>{tr('method')}<select name="method"><option value="denoise">{tr('denoise_only')}</option><option value="enhance">{tr('restore')}</option></select></label>{sliders}<label>{tr('steps')}<select name="steps"><option>32</option><option selected>64</option><option>128</option></select></label><label>{tr('gain')}<input name="gain" type="number" min="25" max="200" step="5" value="100">%</label><button id="submit" class="primary" disabled>{tr('start')}</button><button id="retry" type="button" disabled>{tr('retry')}</button><button id="cancel" type="button" disabled>{tr('cancel')}</button></aside></div></form><p class="limits">{tr('limits')}</p><script id="labels" type="application/json">{data}</script><script src="/enhance/app.js"></script></main></body></html>'''

@router.get('/app.js')
def script():return FileResponse(ROOT/'ember_video/enhance_studio.js')

@router.get('/style.css')
def style():return FileResponse(ROOT/'ember_video/enhance_studio.css')
