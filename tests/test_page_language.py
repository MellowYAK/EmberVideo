"""Every server-rendered page follows the saved language, without a language in its address."""
import pytest
from fastapi.testclient import TestClient
from ember_video.voice_server import app


@pytest.mark.parametrize('path', ['/enhance', '/word-avoidance', '/recovery', '/help', '/about', '/social/inbox/page'])
@pytest.mark.parametrize('lang,direction', [('ru', 'ltr'), ('he', 'rtl')])
def test_page_follows_saved_language(path, lang, direction):
    client = TestClient(app, base_url='http://127.0.0.1:8890')
    page = client.get(path, headers={'Cookie': 'ember_language=' + lang})
    assert page.status_code == 200
    assert f'<html lang="{lang}" dir="{direction}"' in page.text
