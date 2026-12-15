"""Request-scoped UI language; catalogs are data, never embedded strings."""
import json
from contextvars import ContextVar
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = ('ui.local_voice.', 'ui.voice.', 'server.video.')
CATALOGS = {lang: json.loads((ROOT / 'app/locales' / (lang + '.json')).read_text(encoding='utf-8')) for lang in ('ru', 'he')}
language = ContextVar('media_language', default='ru')

def selected(value):
    return value if value in CATALOGS else 'ru'

def catalog(lang=None):
    return {k:v for k,v in CATALOGS[selected(lang or language.get())].items() if k.startswith(PREFIXES)}

def translate(key):
    return CATALOGS[language.get()].get(key, CATALOGS['ru'].get(key, key))

async def locale_boundary(request, call_next):
    token = language.set(selected(request.headers.get('x-ember-language') or request.cookies.get('ember_language')))
    try:
        response = await call_next(request)
        response.headers['Content-Language'] = language.get()
        return response
    finally:
        language.reset(token)
