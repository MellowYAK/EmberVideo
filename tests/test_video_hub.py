import pytest
from ember_video import manage,panel

@pytest.fixture
def services(monkeypatch):
    calls=[]
    monkeypatch.setattr(manage.local_services,'status',lambda:{n:dict(installed=True,running=False) for n in manage.SERVICES})
    monkeypatch.setattr(manage.local_services,'control',lambda n,a:calls.append((n,a)))
    return calls

def test_selected_dependencies_exclude_game(services):
    result=manage.start_selected(['video_relay'])
    assert services==[('voice_service','start'),('video_gateway','start'),('video_relay','start')]
    assert all(v=='started' for v in result.values())
    with pytest.raises(ValueError):manage.start_selected(['game'])
    with pytest.raises(ValueError):manage.start_selected([])

def test_gateway_stop_disables_watchdog_first(services):
    manage.control_one('video_gateway','stop')
    assert services==[('video_relay','stop'),('video_gateway','stop')]

def test_unavailable_and_failed_start_are_visible(services,monkeypatch):
    states={n:dict(installed=n!='text_image_service',running=False) for n in manage.SERVICES}
    monkeypatch.setattr(manage.local_services,'status',lambda:states)
    assert manage.start_selected(['text_image_service'])['text_image_service']=='not_installed'
    assert ('text_image_service','start') not in services

def test_panel_rejects_non_video_selection(services):
    from fastapi import HTTPException
    with pytest.raises(HTTPException):panel.start_selected(panel.Selection(services=['game']))

def test_hub_catalogs():
    import re
    from ember_video.i18n import catalog
    for lang in ('he','ru'):
        labels=catalog(lang)
        for key in re.findall('data-t="([^"]+)"',(panel.ROOT/'ember_video/panel.html').read_text(encoding='utf-8')):
            # shell_* labels belong to the menu shared by every page.
            assert ('ui.local_voice.' if key.startswith('shell_') else 'server.video.')+key in labels

def test_stopping_hub_preserves_independent_services(monkeypatch):
    from scripts import local_services as manager
    class Process:
        def __init__(self,pid,children=()):self.pid=pid;self.descendants=children
        def children(self,recursive=True):return self.descendants
    own=Process(3);worker=Process(4);service=Process(2,[worker]);parent=Process(1,[service,own,worker])
    monkeypatch.setattr(manager,'process',lambda name:service if name=='text_image_service' else parent if name=='video_panel' else None)
    assert [p.pid for p in manager.owned_children('video_panel',parent)]==[3]
