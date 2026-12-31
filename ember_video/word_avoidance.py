"""Shared literal speech exclusions; semantic rewrites belong to the chat."""
import json
import re
import threading
import unicodedata
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .config import HOME, ROOT, t

STORE = HOME / 'word-avoidance.json'
LOCK = threading.RLock()
router = APIRouter(prefix='/word-avoidance')


def folded(value):
    return unicodedata.normalize('NFC', ''.join(c.casefold() for c in unicodedata.normalize('NFD', value)
                   if c != '\u0301' and not '\u0591' <= c <= '\u05c7'))


def pattern(term):
    return re.compile(r'(?<!\w)' + r'\s+'.join(re.escape(x) for x in folded(term).split()) + r'(?!\w)')


class Rule(BaseModel):
    model_config = ConfigDict(extra='forbid')
    term: str = Field(min_length=1, max_length=200)
    replacement: str = Field(default='', max_length=300)
    language: Literal['all', 'ru', 'he', 'en', 'ar'] = 'all'

    @model_validator(mode='after')
    def check(self):
        self.term = self.term.strip()
        self.replacement = self.replacement.strip()
        if not self.term or not any(c.isalnum() for c in self.term) or any(c in self.term+self.replacement for c in '[]\n\r'):
            raise ValueError(t('avoid_invalid'))
        return self


class Policy(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(ge=0)
    enabled: bool = True
    rules: list[Rule] = Field(default_factory=list, max_length=100)

    @model_validator(mode='after')
    def check(self):
        seen = set()
        for rule in self.rules:
            key = (rule.language, ' '.join(folded(rule.term).split()))
            if key in seen: raise ValueError(t('avoid_invalid'))
            seen.add(key)
            # Reject replacements that would reintroduce a forbidden expression.
            for other in self.rules:
                if (rule.language == 'all' or other.language == 'all' or rule.language == other.language) and pattern(other.term).search(folded(rule.replacement)):
                    raise ValueError(t('avoid_invalid'))
        return self


def read():
    with LOCK:
        return Policy.model_validate_json(STORE.read_text(encoding='utf-8')) if STORE.exists() else Policy(revision=0)


@router.get('/policy')
def policy():
    return {**read().model_dump(), 'guide': t('avoid_guide')}


@router.post('/policy')
def save(body: Policy):
    with LOCK:
        current = read()
        if current.revision != body.revision: raise HTTPException(409, t('avoid_conflict'))
        STORE.parent.mkdir(parents=True, exist_ok=True)
        history = STORE.parent / 'word-avoidance-history'
        history.mkdir(exist_ok=True)
        (history / f'{current.revision}.json').write_text(current.model_dump_json(), encoding='utf-8')
        body = body.model_copy(update={'revision': current.revision+1})
        temp = STORE.with_suffix('.tmp')
        temp.write_text(body.model_dump_json(), encoding='utf-8')
        temp.replace(STORE)
    return policy()


def transform(text, language, config=None):
    config = config if config is not None else read()
    if not config.enabled: return {'text': text, 'matches': [], 'revision': config.revision}
    rules = [r for r in config.rules if r.language in ('all', language)]
    # Specific-language and longest phrases take precedence over overlapping words.
    rules.sort(key=lambda r: (-len(r.term), r.language == 'all'))
    matches = []
    pieces = re.split(r'(\[[^\]]*\])', text)
    for i, piece in enumerate(pieces):
        if piece.startswith('['): continue
        normalized = ''; mapping = []
        for j, char in enumerate(piece):
            part = folded(char); normalized += part; mapping.extend([j]*len(part))
        spans = []
        for rule in rules:
            for m in pattern(rule.term).finditer(normalized):
                start, end = mapping[m.start()], mapping[m.end()-1]+1
                while end < len(piece) and unicodedata.combining(piece[end]): end += 1
                if any(start < b and end > a for a,b,_ in spans): continue
                spans.append((start,end,rule))
                matches.append({'term': rule.term, 'replacement': rule.replacement, 'language': rule.language})
        for start,end,rule in sorted(spans,reverse=True,key=lambda s:s[0]):
            piece = piece[:start]+rule.replacement+piece[end:]
        if spans:
            piece = re.sub(r'[ \t]+', ' ', piece)
            piece = re.sub(r' +([,.;:!?])', r'\1', piece)
        pieces[i] = piece
    return {'text': ''.join(pieces).strip() if matches else text, 'matches': matches, 'revision': config.revision}


class Preview(BaseModel):
    text: str = Field(max_length=20000)
    language: Literal['ru','he','en','ar'] = 'ru'


@router.post('/preview')
def preview(body: Preview):
    return transform(body.text, body.language)


@router.get('', response_class=HTMLResponse)
def page(lang: str | None = Query(None, pattern='^(en|he|ru)$')):
    import html
    from .i18n import CATALOGS, language, selected
    lang = selected(lang or language.get())
    labels = {k: v for k,v in CATALOGS[lang].items() if k.startswith('ui.local_voice.avoid_')}
    def label(key): return html.escape(labels['ui.local_voice.avoid_'+key])
    payload = json.dumps({k.split('avoid_',1)[1]:v for k,v in labels.items()}, ensure_ascii=False).replace('<', '\\u003c')
    return f'''<!doctype html><html lang="{lang}" dir="{'rtl' if lang=='he' else 'ltr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{label('title')}</title><link rel="stylesheet" href="/help/style.css"><link rel="stylesheet" href="/shell.css"></head><body class="plain-page recovery-page"><script src="/shell.js"></script><main><header><h1>{label('title')}</h1><p class="lead">{label('intro')}</p></header><section class="card"><label><input id="enabled" type="checkbox">{label('enabled')}</label><div id="rules"></div><button id="add">{label('add')}</button><button id="save" class="primary">{label('save')}</button><p id="status" role="status"></p><details><summary>{label('preview')}</summary><label>{label('language')}<select id="language"><option value="ru"{" selected" if lang=="ru" else ""}>ru</option><option value="he"{" selected" if lang=="he" else ""}>he</option><option value="en"{" selected" if lang=="en" else ""}>en</option><option value="ar">ar</option></select></label><label>{label('input')}<textarea id="input"></textarea></label><p>{label('preview_saved')}</p><button id="preview">{label('preview')}</button><label>{label('output')}<textarea id="output" readonly></textarea></label></details></section><script id="labels" type="application/json">{payload}</script><script src="/word-avoidance/app.js"></script></main></body></html>'''


@router.get('/app.js')
def script(): return FileResponse(ROOT / 'ember_video/word_avoidance.js')
