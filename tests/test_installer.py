import json
from pathlib import Path
from scripts.bootstrap import provision
from scripts.runtime_platform import python_in,detached_options

def test_executable_layouts():
    assert python_in(Path('runtime'),'nt')==Path('runtime/Scripts/python.exe')
    assert python_in(Path('runtime'),'posix')==Path('runtime/bin/python')
    assert detached_options('posix')=={'start_new_session':True}

def test_fresh_install_is_local_only_and_idempotent(tmp_path):
    provision(tmp_path)
    config=tmp_path/'.tools/services/runtime.json'
    assert json.loads(config.read_text())=={'public_url':'http://127.0.0.1:8893'}
    original=tmp_path/'.tools/voice/personal.wav';original.write_bytes(b'keep')
    config.write_text('{"public_url":"https://existing.example"}')
    provision(tmp_path)
    assert original.read_bytes()==b'keep'
    assert json.loads(config.read_text())['public_url']=='https://existing.example'

def test_existing_relay_configuration_is_never_overwritten(tmp_path):
    services=tmp_path/'.tools/services';services.mkdir(parents=True)
    host=services/'host.json';host.write_text('{"identity_file":"private"}')
    provision(tmp_path)
    assert not (services/'runtime.json').exists()
    assert json.loads(host.read_text())=={'identity_file':'private'}

def test_missing_relay_is_not_advertised_as_installed(tmp_path,monkeypatch):
    from scripts import local_services
    monkeypatch.setattr(local_services,'STATE',tmp_path)
    assert local_services.status()['video_relay']['installed'] is False
