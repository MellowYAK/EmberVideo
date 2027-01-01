"""Red means a new version, green means a successful check, grey means no answer."""
import httpx,pytest
from ember_video import release_updates as u

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setattr(u,'_CACHE',{'status':'not_checked','available':False,'version':None,'error':''})
    monkeypatch.setattr(u,'_LAST_CHECK',None);monkeypatch.setattr(u,'_RETRY_AT',0)
    monkeypatch.setattr(u,'installed',lambda:'0.3.440-rc46');monkeypatch.setattr(u,'audit',lambda a:None)
    monkeypatch.setattr(u,'_local_directory',lambda:None);monkeypatch.setattr(u,'_valid_download',lambda p:False)

def release(monkeypatch,version):
    row=dict(version=version,channel='rc',filename=f'EmberVideo-Setup-{version}.exe',sha256='a'*64)
    monkeypatch.setattr(u,'_release_manifest',lambda:(row,dict(size=5,source='github_public')))

def offline(monkeypatch):
    def fail():raise httpx.ConnectError('offline')
    monkeypatch.setattr(u,'_release_manifest',fail)

def test_new_and_current_versions(monkeypatch):
    assert u.local_status()['signal']=='unknown'
    release(monkeypatch,'0.3.440-rc47');found=u.check_updates()
    assert found['signal']=='new' and found['checked_at']
    release(monkeypatch,'0.3.440-rc46');assert u.check_updates()['signal']=='current'

def test_offline_is_neither_new_nor_current(monkeypatch):
    release(monkeypatch,'0.3.440-rc46');u.check_updates();offline(monkeypatch)
    assert u.check_updates()['signal']=='unknown'

def test_known_update_survives_a_failed_check(monkeypatch):
    release(monkeypatch,'0.3.440-rc47');u.check_updates();offline(monkeypatch);result=u.check_updates()
    assert result['signal']=='new' and result['version']=='0.3.440-rc47' and result['error']

def test_checks_every_two_hours_and_sooner_after_a_failure(monkeypatch):
    release(monkeypatch,'0.3.440-rc46');u.check_updates();last=u._LAST_CHECK
    assert not u._due(last+7100) and u._due(last+7200)
    offline(monkeypatch);u.check_updates();last=u._LAST_CHECK
    assert not u._due(last+590) and u._due(last+600)
