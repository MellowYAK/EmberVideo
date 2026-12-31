import re
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from ember_video.i18n import ENGLISH, ROOT, catalog
from ember_video.voice_server import app
from ember_video.panel import app as supervisor

def test_catalog_parity_placeholders_and_templates():
    ru, he = catalog('ru'), catalog('he')
    assert ru.keys() == he.keys()
    for key in ru:
        assert he[key].strip()
        assert set(re.findall(r'\{\w+\}', ru[key])) == set(re.findall(r'\{\w+\}', he[key])), key
    for filename, prefix in [('activity.html','ui.local_voice.'),('voice_panel.html','ui.local_voice.'),('panel.html','server.video.')]:
        source = (ROOT/'ember_video'/filename).read_text(encoding='utf-8')
        for key in re.findall(r'data-(?:t|placeholder|aria)="([^"]+)"', source):
            # shell_* labels belong to the menu shared by every page, the control centre included.
            assert ('ui.local_voice.' if key.startswith('shell_') else prefix)+key in ru

def test_english_covers_the_interface():
    ru, en = catalog('ru'), catalog('en')
    assert ru.keys() == en.keys()
    # Page texts must all be written; only the long server tool guides, read by the chat, may fall back to Russian.
    assert not [key for key in ru if key.startswith('ui.') and key not in ENGLISH]
    for key in ru:
        assert set(re.findall(r'\{\w+\}', ru[key])) == set(re.findall(r'\{\w+\}', en[key])), key
        assert en[key].strip()

def test_request_languages_are_isolated():
    def check(lang):
        with TestClient(app) as client:
            headers={'x-ember-request':'1','x-ember-language':lang}
            response=client.post('/jobs',headers=headers,data={'spec':'{"text":""}'})
            assert response.status_code == 400
            assert response.headers['Content-Language'] == lang
            assert response.json()['detail'] == catalog(lang)['ui.local_voice.empty']
            assert client.get('/catalog',headers=headers).json() == catalog(lang)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(check, ['he','ru','en']*2))

def test_supervisor_cookie_and_unsupported_language(monkeypatch):
    import ember_video.panel as panel
    monkeypatch.setattr(panel.local_services,'status',lambda:{})
    monkeypatch.setattr(panel.auth,'pending',lambda:[])
    client=TestClient(supervisor)
    client.cookies.set('ember_language','he')
    assert client.get('/status').json()['labels']['panel_title'] == catalog('he')['server.video.panel_title']
    assert client.get('/status',headers={'x-ember-language':'invalid'}).headers['Content-Language']=='en'
