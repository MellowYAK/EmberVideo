"""Projects, media and accounts live in AppData; the program folder only links to them."""
import os
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import data_home

pytestmark=pytest.mark.skipif(os.name!='nt',reason='Windows folders')

@pytest.fixture
def place(tmp_path,monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'local'))
    root=tmp_path/'program';home=root/data_home.LINK
    (home/'projects/a/versions').mkdir(parents=True)
    (home/'projects/a.json').write_text('{"name":"one"}');(home/'projects/a/versions/1.json').write_text('1')
    (home/'social.sqlite').write_bytes(b'accounts')
    return root,home,tmp_path/'local/EmberVideo/data'

def test_existing_data_is_copied_and_the_original_kept(place):
    root,home,data=place;events=[]
    data_home.attach(root,lambda kind,**k:events.append((kind,k)))
    assert home.is_junction() and os.path.samefile(home,data)
    assert (data/'projects/a.json').read_text()=='{"name":"one"}' and (data/'projects/a/versions/1.json').exists()
    assert (root/data_home.SAVED/'projects/a.json').exists()
    assert events==[('data_home_ready',dict(path=str(data),copied=3,already_there_kept=0))]
    data_home.attach(root);assert len(list(data.rglob('*.json')))==2

def test_a_new_program_folder_finds_earlier_projects(place,tmp_path):
    root,home,data=place;data_home.attach(root)
    other=tmp_path/'second';(other/data_home.LINK).mkdir(parents=True);(other/data_home.LINK/'social.sqlite').write_bytes(b'empty')
    data_home.attach(other)
    assert (other/data_home.LINK/'projects/a.json').read_text()=='{"name":"one"}'
    assert (data/'social.sqlite').read_bytes()==b'accounts'

def test_deleting_the_program_folder_keeps_the_projects(place):
    import shutil
    root,home,data=place;data_home.attach(root);shutil.rmtree(root)
    assert not root.exists() and (data/'projects/a.json').exists()

def test_an_open_file_changes_nothing(place):
    root,home,data=place
    with open(home/'social.sqlite','rb'):data_home.attach(root)
    assert not home.is_junction() and (home/'projects/a.json').exists() and not list(data.rglob('*.*'))

def test_a_full_disk_changes_nothing(place,monkeypatch):
    root,home,data=place
    monkeypatch.setattr(data_home.shutil,'disk_usage',lambda p:type('U',(),dict(free=1))())
    data_home.attach(root);assert not home.is_junction() and (home/'projects/a.json').exists()

def test_a_failed_link_is_undone_and_an_interrupted_move_resumes(place,monkeypatch):
    import _winapi
    root,home,data=place;real=_winapi.CreateJunction
    def fail(*a):raise OSError('no links here')
    monkeypatch.setattr(_winapi,'CreateJunction',fail);data_home.attach(root)
    assert (home/'projects/a.json').exists() and not home.is_junction() and not (data/'projects/a.json').exists()
    home.rename(root/data_home.SAVED);monkeypatch.setattr(_winapi,'CreateJunction',real);data_home.attach(root)
    assert home.is_junction() and (home/'projects/a.json').exists()
