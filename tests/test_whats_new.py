"""Every version shows what is new, with a text in three languages and a real picture."""
import json,re
import pytest
from scripts import stamp_whats_new
from ember_video import help_pages,release_updates,whats_new

def test_every_feature_is_complete():
    for file in whats_new.FOLDER.glob('*.json'):
        data=json.loads(file.read_text(encoding='utf-8'));assert data['id']==file.stem;whats_new.checked(data)
    for picture in whats_new.FOLDER.glob('*.webp'):
        raw=picture.read_bytes();assert raw[8:12]==b'WEBP' and len(raw)<150*1024 and picture.with_suffix('.json').is_file()
    assert len(whats_new.features())==len(list(whats_new.FOLDER.glob('*.json')))

@pytest.mark.parametrize('lang',['en','ru','he'])
def test_page_lists_versions_from_new_to_old(lang):
    page=help_pages.render('about',lang);shown=re.findall(r'id="new-([^"]+)"',page)
    assert shown==sorted(shown,key=whats_new.order,reverse=True) and '0.3.440-rc47' in shown
    for row in whats_new.features():assert __import__('html').escape(row['title'][lang]) in page

def test_links_stay_inside_the_studio():
    row=json.loads((whats_new.FOLDER/'sort-voices.json').read_text(encoding='utf-8'))
    for link in ('//evil.example','https://evil.example','/\\evil.example','/a"b'):
        with pytest.raises(ValueError):whats_new.checked({**row,'link':link})

def test_release_writes_the_version_and_the_update_notes(tmp_path,monkeypatch):
    row=json.loads((whats_new.FOLDER/'sort-voices.json').read_text(encoding='utf-8'));row.update(id='demo',version='next');row.pop('date')
    (tmp_path/'demo.json').write_text(json.dumps(row),encoding='utf-8');(tmp_path/'demo.webp').write_bytes(b'RIFF0000WEBP')
    notes=tmp_path/'notes'/'release-notes.json';notes.parent.mkdir();notes.write_text(json.dumps(dict(version='1.2.3-rc4',en='x')),encoding='utf-8')
    for _ in range(2):stamp_whats_new.stamp('1.2.3-rc4','2027-01-02',tmp_path,notes)
    assert json.loads((tmp_path/'demo.json').read_text(encoding='utf-8'))['version']=='1.2.3-rc4'
    found=release_updates._features(json.loads(notes.read_text(encoding='utf-8')))
    assert [(r['id'],r['picture']) for r in found]==[('demo',True)]
    assert release_updates._features(dict(version='1.2.3-rc4',features=[dict(id='../x'),'bad',None]))==[]
    # Only pictures of the found release are served.
    monkeypatch.setattr(whats_new,'FOLDER',tmp_path);monkeypatch.setitem(release_updates._CACHE,'notes',dict(features=found))
    assert release_updates.picture('demo')==b'RIFF0000WEBP' and release_updates.picture('other') is None
