"""The guide that every AI client reads, and sending back a project exactly as Ember returned it."""
import asyncio
import re
import pytest
from fastapi.testclient import TestClient
from ember_video import audio_client, gateway, projects, voice_server
from ember_video.i18n import CATALOGS, ENGLISH, ROOT, language

HEADERS = {'x-ember-request': '1', 'x-ember-language': 'en'}
SCENE = dict(id='a' * 32, title='One', script='Hello', duration=4)


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, 'STORE', tmp_path)
    client = TestClient(voice_server.app, headers=HEADERS)

    def request(path, data=None, **_):
        answer = client.get(path) if data is None else client.post(path, json=data)
        if answer.status_code >= 400:
            raise RuntimeError(answer.json()['detail'])
        return answer.json()
    monkeypatch.setattr(audio_client, 'request', request)
    return client


def test_guide_is_english_general_and_starts_with_a_simple_video():
    text = gateway.mcp.instructions
    assert all('server.video.' + key in ENGLISH for key in gateway.GUIDE)
    assert not re.search('[А-Яа-яЁё]', text)
    assert not re.search('gpt|openai|gemini|grok', text, re.I)
    assert text.index('A SIMPLE VIDEO') < 400
    path = text[:text.index('RULES FOR EVERY PROJECT')]
    steps = ['list_voices(', 'save_storyboard(', 'create_text_image', 'create_audio(', 'align_storyboard_audio(', 'get_subtitle_words(', 'render_storyboard(']
    assert [path.index(step) for step in steps] == sorted(path.index(step) for step in steps)


def spoken_keys():
    """Every text that the gateway can show to an assistant."""
    source = (ROOT / 'ember_video/gateway.py').read_text(encoding='utf-8')
    return {*gateway.GUIDE, 'project_handoff_guide', 'scene_sequence_guide', 'buffer_guide', 'inbox_guide', *re.findall(r"\b(?:t|english)\('(\w+)'\)", source)}


def test_every_tool_is_described_in_english_for_any_client():
    assert not [key for key in spoken_keys() if 'server.video.' + key not in ENGLISH]
    for tool in gateway.mcp._tool_manager.list_tools():
        assert tool.description and not re.search('[А-Яа-яЁё]', tool.description), tool.name
        assert not re.search('gpt|openai|libfile', tool.description, re.I), tool.name


def test_guides_name_only_real_tools():
    tools = {tool.name for tool in gateway.mcp._tool_manager.list_tools()}
    verbs = {name.split('_')[0] for name in tools}
    source = ''.join(path.read_text(encoding='utf-8') for path in (ROOT / 'ember_video').glob('*.py') if path.name != 'gateway.py')
    named = {word for key in spoken_keys() for word in re.findall(r'\b[a-z]+(?:_[a-z]+)+\b', gateway.english(key)) if word.split('_')[0] in verbs}
    parameters = {name for tool in gateway.mcp._tool_manager.list_tools() for name in tool.parameters['properties']}
    unknown = {word for word in named - tools - parameters if not re.search(r'\b' + word + r'\b', source)}
    assert unknown <= {'upload_url', 'preview_url', 'list_deleted'}, unknown


def test_results_are_english_and_the_interface_language_stays():
    token = language.set('he')
    try:
        with pytest.raises(Exception, match=re.escape(ENGLISH['server.video.missing'])):
            asyncio.run(gateway.mcp.call_tool('get_video_job', dict(job_id='unknown')))
        assert language.get() == 'he' and gateway.t('missing') == CATALOGS['he']['server.video.missing']
    finally:
        language.reset(token)


def test_returned_project_can_be_sent_back(studio):
    made = gateway.save_storyboard(dict(title='One', language='en', scenes=[SCENE]))
    assert made['id'] and made['monitor_url']
    again = gateway.save_storyboard({**made, 'title': 'Two'}, made['id'])
    assert again['id'] == made['id'] and again['revision'] == 2 and again['title'] == 'Two'
    workspace = gateway.get_media_project(made['id'])['project']
    third = gateway.save_storyboard({**workspace, 'title': 'Three'})  # the id alone chooses the project
    assert third['id'] == made['id'] and third['revision'] == 3
    stored = studio.get('/projects/' + made['id']).json()
    assert 'monitor_url' not in stored and len(studio.get('/projects').json()) == 1
    assert studio.post('/projects/' + made['id'], json=stored).json()['revision'] == 4


def test_another_projects_id_is_refused_and_explained(studio):
    made = gateway.save_storyboard(dict(title='One', language='en', scenes=[SCENE]))
    with pytest.raises(ValueError, match='Use one id'):
        gateway.save_storyboard(made, 'b' * 32)
    answer = studio.post('/projects/' + made['id'], json={**made, 'id': 'b' * 32})
    assert answer.status_code == 400 and 'Use one id' in answer.json()['detail']
    assert studio.get('/projects/' + made['id']).json()['revision'] == 1
    with pytest.raises(ValueError):
        gateway.save_storyboard({**made, 'unknown': 1}, made['id'])
