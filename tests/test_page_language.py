"""Every server-rendered page follows the saved language, without a language in its address."""
import pytest
from fastapi.testclient import TestClient
from ember_video.i18n import ROOT
from ember_video.voice_server import app


@pytest.mark.parametrize('path', ['/enhance', '/word-avoidance', '/recovery', '/help', '/about', '/social/inbox/page'])
@pytest.mark.parametrize('lang,direction', [('en', 'ltr'), ('ru', 'ltr'), ('he', 'rtl')])
def test_page_follows_saved_language(path, lang, direction):
    client = TestClient(app, base_url='http://127.0.0.1:8890')
    page = client.get(path, headers={'Cookie': 'ember_language=' + lang})
    assert page.status_code == 200
    assert f'<html lang="{lang}" dir="{direction}"' in page.text


@pytest.mark.parametrize('path', ['/enhance', '/word-avoidance', '/recovery', '/help', '/about', '/social/inbox/page'])
def test_english_is_the_first_language(path):
    client = TestClient(app, base_url='http://127.0.0.1:8890')
    assert '<html lang="en" dir="ltr"' in client.get(path).text


@pytest.mark.parametrize('name', ['voice_panel', 'panel', 'activity', 'scene_builder', 'dubbing', 'text-image', 'image-video'])
def test_static_pages_leave_the_language_to_the_shared_menu(name):
    source = (ROOT/'ember_video'/(name+'.html')).read_text(encoding='utf-8')
    assert '<html>' in source and source.index('<script src="/shell.js">') < source.index('<main')
