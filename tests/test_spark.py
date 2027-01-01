"""Spark against the real studio, gateway and control center code, with empty data and no running service."""
import io
import json
import wave
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from PIL import Image
import spark
from ember_video import audio_client, config, i18n

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def ember(monkeypatch, tmp_path):
    import voice_server
    monkeypatch.setenv('EMBER_MCP_TRANSPORT', 'stdio')
    monkeypatch.setenv('EMBER_SPARK_HOME', str(tmp_path / 'spark'))
    monkeypatch.setattr(audio_client, 'request', audio_client.request)
    monkeypatch.setattr(config, 'PUBLIC', config.PUBLIC)
    token = i18n.language.set('en')
    from ember_video import media_download
    monkeypatch.setattr(media_download, 'download', media_download.download)
    e = spark.Ember(ROOT, False)
    e.studio, e.ready = voice_server.app, True
    client, sent = TestClient(voice_server.app), []

    def send(path, data=None, *, form=False, binary=False, timeout=30):
        sent.append(path)
        head = {'x-ember-request': '1'}
        if data is None:
            reply = client.get(path, headers=head)
        elif form:
            reply = client.post(path, headers=head, data={'spec': json.dumps(data)})
        else:
            reply = client.post(path, headers=head, json=data)
        if reply.status_code >= 400:
            raise RuntimeError(reply.json().get('detail'))
        return reply.content if binary else reply.json()
    e._send, e.sent = send, sent
    yield e
    i18n.language.reset(token)


def do(e, line):
    flags, words = spark.split_flags(spark.words_of(line))
    return spark.one(e, words, flags)


def picture(path):
    Image.new('RGB', (64, 96), 'red').save(path)
    return path.as_posix()


def test_every_tool_and_route_comes_from_ember(ember):
    from ember_video import gateway
    listed = do(ember, 'tools')
    names = [t.name for t in gateway.mcp._tool_manager.list_tools()]
    assert len(names) > 100 and all('\n' + n + ' (' in '\n' + listed for n in names)

    @gateway.mcp.tool(description='Just added', annotations=gateway.WRITE)
    def brand_new_action(voice_id: str) -> dict:
        return dict(got=voice_id)
    try:
        assert 'brand_new_action (changes) voice_id' in do(ember, 'tools brand')
        assert do(ember, 'brand_new_action voice_id=a') == dict(got='a')
    finally:
        gateway.mcp._tool_manager._tools.pop('brand_new_action')
    routes = do(ember, 'routes')
    for line in ('POST voices ', 'POST processing ', 'POST library-folders ', 'POST service/{name}/{action}', 'POST music '):
        assert line in routes
    assert '.js' not in routes


def test_every_tool_and_route_can_be_described(ember):
    for name in ember.tools():
        assert do(ember, 'help ' + name).startswith(name)
    for method, path, _, _ in ember.routes():
        assert do(ember, f'help {method} {path}').startswith(f'{method} {path}')


@pytest.mark.parametrize('line', [
    'delete_youtube_video video_id=aaaaaaaaaaa confirm_video_id=aaaaaaaaaaa', 'archive_media_projects revisions={"x":1}',
    'archive_music music_id=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa revision=1', 'download_voice voice_id=x',
    'import_youtube_sources urls=https://youtu.be/x', 'create_dubbing_project name=a target_language=he youtube_url=https://youtu.be/x',
    'publish_social_video publication_id=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'manage_voice_profiles action=delete profile_id=profile_0000000000000000',
    'manage_chat_voice voice_id=general action=archive', 'post voices/v/archive', 'post voices/v/samples keep=[]', 'post processing/restore-baseline',
    'post social/youtube/connect', 'post social/publications/p/publish', 'post social/youtube/videos/v/edit title=x', 'post stock/import provider_id=1',
    'post voice-packs/v', 'post voice-profiles/p action=delete', 'post update-install', 'post service/video_relay/start', 'post mcp-origin origin=https://x.example'])
def test_nothing_is_removed_or_sent_without_a_yes(ember, line):
    with pytest.raises(spark.Stop) as stop:
        do(ember, line)
    assert stop.value.code == 3 and '--yes' in str(stop.value)
    assert not [p for p in ember.sent if spark.question('POST', p)]


@pytest.mark.parametrize('line', ['search_youtube_sources query=x', 'search_stock_videos query=x', 'list_youtube_videos', 'find_downloadable_voices',
    'get voice-packs', 'get stock/search query=x', 'post update-check', 'post social/inbox/sync', 'import_youtube_sources urls=https://youtu.be/x --yes'])
def test_local_refuses_online_steps_even_with_yes(ember, line):
    with pytest.raises(spark.Stop) as stop:
        do(ember, line + ' --local')
    assert stop.value.code == 3 and '--local' in str(stop.value)
    assert ember.local is False


def test_future_deleting_actions_ask_by_themselves():
    assert spark.question('DELETE', '/anything/new')
    assert spark.question('POST', '/voices/v/delete') and spark.question('POST', '/voices/v/edit', dict(action='delete'))
    assert spark.question('POST', '/new/thing', dict(download_url='https://example.com/a'))
    assert not spark.question('POST', '/stock-review/c/feedback', dict(evidence_urls=['https://example.com']))
    assert not spark.question('POST', '/voices/v', dict(name='delete')) and not spark.question('GET', '/music/x/archive')


def test_project_picture_and_undo_record(ember, tmp_path):
    project = do(ember, 'post projects title="Test one" language=en scenes=[]')
    image = do(ember, f'import_chat_image project_id={project["id"]} file={picture(tmp_path / "a.png")}')
    assert image['width'] == 64 and image['project_id'] == project['id']
    assert do(ember, f'import_chat_image project_id={project["id"]} file={tmp_path.as_posix()}/a.png')['reused']
    do(ember, f'save_word_avoidance revision={do(ember, "get_word_avoidance")["revision"]} rules=[] enabled=false')
    records = do(ember, 'before')['newest_first']
    record = next(do(ember, 'before ' + r) for r in records if 'word-avoidance' in r)
    assert record['before']['enabled'] is True and record['read_from'] == '/word-avoidance/policy'
    assert do(ember, 'get media/assets/' + image['id'] + '/image')['type'] == 'image/png'


def test_upload_and_files_are_never_overwritten(ember, tmp_path):
    asset = do(ember, 'post media/assets file=' + picture(tmp_path / 'b.png'))
    out = tmp_path / 'copy.png'
    do(ember, f'get media/assets/{asset["id"]}/image --out {out.as_posix()}')
    first = out.read_bytes()
    with pytest.raises(spark.Stop):
        do(ember, f'get media/assets/{asset["id"]}/image --out {out.as_posix()}')
    assert out.read_bytes() == first


def test_save_and_wait_find_a_job_by_id_alone(ember, tmp_path):
    from voice_engine import HOME
    ident = 'ab' * 12
    folder = HOME / 'jobs' / ident
    folder.mkdir(parents=True)
    sound = io.BytesIO()
    with wave.open(sound, 'wb') as w:
        w.setparams((1, 2, 8000, 0, 'NONE', ''))
        w.writeframes(bytes(800))
    (folder / 'output.wav').write_bytes(sound.getvalue())
    (folder / 'status.json').write_text(json.dumps(dict(id=ident, status='ready', audio=True)))
    assert do(ember, 'wait ' + ident)['status'] == 'ready'
    do(ember, f'save {ident} {(tmp_path / "x.wav").as_posix()}')
    assert (tmp_path / 'x.wav').read_bytes() == sound.getvalue()
    (folder / 'status.json').write_text(json.dumps(dict(id=ident, status='running', progress=5)))
    with pytest.raises(spark.Stop) as stop:
        do(ember, f'wait {ident} --timeout 0')
    assert stop.value.code == 4


def test_plan_uses_earlier_results_and_stops_at_a_failure(ember, tmp_path, capsys):
    plan = tmp_path / 'plan.txt'
    plan.write_text('# a note\np = post projects title="It\'s $$5" language=en scenes=[{"id": "$new.one", "title": "$new.one"}]\nget projects/$p.id\npost voices/v/archive\nget projects\n', encoding='utf-8')
    with pytest.raises(spark.Stop) as stop:
        spark.run_plan(ember, str(plan), dict(full=True))
    assert stop.value.code == 3 and 'Line 4' in str(stop.value) and 'after 2 of 4' in str(stop.value)
    shown = capsys.readouterr().out
    scene = json.loads(shown.split('] ', 1)[1].split('\n')[0])['scenes'][0]
    assert "It's $5" in shown and len(scene['id']) == 32 and scene['title'] == scene['id']
    with pytest.raises(spark.Stop):
        spark.run_plan(ember, str(plan), dict(yes=True))


def test_git_bash_paths():
    assert spark.clean('C:/Program Files/Git/projects/a?x=1') == '/projects/a' and spark.clean('media/assets') == '/media/assets'


def test_wrong_fields_are_named(ember, tmp_path):
    for line, word in (('create_audio txt=1', 'text'), ('create_audio text=a', 'voice_id'), ('list_voice', 'list_voices'),
                       ('get_activity_monitor limit=many', 'integer'), ('post nothing/here', 'No interface action')):
        with pytest.raises(spark.Stop) as stop:
            do(ember, line)
        assert stop.value.code == 2 and word in str(stop.value)
    text = tmp_path / 'long.txt'
    text.write_text('שלום "עולם"\nשורה', encoding='utf-8-sig')
    schema = dict(properties=dict(text=dict(type='string')))
    assert spark.fields_of([f'text=@{text}'], None, schema, {}, 'x') == dict(text='שלום "עולם"\nשורה')
    assert spark.fields_of(['text=@@name'], None, schema, {}, 'x') == dict(text='@name')


def test_plan_words():
    line = 'x a="two words" changes={"text": "a \\"b\\" ]", "n": [1, 2]} path={pid} D:\\out\\a.wav e=""'
    assert spark.words_of(line) == ['x', 'a=two words', 'changes={"text": "a \\"b\\" ]", "n": [1, 2]}', 'path={pid}', 'D:\\out\\a.wav', 'e=']
    assert json.loads(spark.fill('v={"t": "$a.t", "n": $a.n}', dict(a=dict(t='say "x"', n=3)))[2:]) == dict(t='say "x"', n=3)
    for bad in ('a "b', 'a=[1'):
        with pytest.raises(spark.Stop):
            spark.words_of(bad)


def test_services_do_not_start_during_an_installation(ember, monkeypatch):
    import psutil
    from types import SimpleNamespace
    started = []
    monkeypatch.setattr(spark.subprocess, 'run', lambda *a, **k: started.append(a))
    monkeypatch.setattr(ember, 'start_here', started.append)
    for name, line in (('EmberVideo-Setup-1.exe', []), ('python.exe', ['python.exe', 'scripts/online_setup.py', '--compute', 'cuda'])):
        monkeypatch.setattr(psutil, 'process_iter', lambda fields, n=name, c=line: [SimpleNamespace(info=dict(name=n, cmdline=c))])
        for step in ('start', 'post start-selected services=["voice_service"]'):
            with pytest.raises(spark.Stop) as stop:
                do(ember, step)
            assert 'installed or updated' in str(stop.value)
    monkeypatch.setattr(psutil, 'process_iter', lambda fields: [SimpleNamespace(info=dict(name='notepad.exe', cmdline=['notepad.exe', 'online_setup.py.txt']))])
    assert not spark.installing() and not started


def test_prompt_for_any_chat_names_every_tool_and_the_real_path(ember, monkeypatch):
    monkeypatch.setattr(ember, 'ensure', lambda: pytest.fail('the prompt must work while Ember is stopped'))
    text = do(ember, 'prompt')
    assert str(ROOT / 'spark.py') in text and (ROOT / 'VERSION').read_text().strip() in text
    assert all('\n' + name + ' (' in text for name in ember.tools())
    assert 'paste back' in text and '--yes' in text and '{' not in text.split('TOOLS OF THIS')[0].replace('function spark {', '')
    assert len(text) < 20000


def test_tray_texts_exist_in_both_languages():
    import re
    rows = dict((line.split('\t')[0], line.split('\t')) for line in (ROOT / 'scripts/setup-strings.tsv').read_text(encoding='utf-8').splitlines())
    used = set(re.findall(r'L\("(prompt_\w+)"\)', (ROOT / 'scripts/EmberTray.cs').read_text(encoding='utf-8')))
    assert len(used) == 4 and all(len(rows[key]) == 3 and all(rows[key]) for key in used)
