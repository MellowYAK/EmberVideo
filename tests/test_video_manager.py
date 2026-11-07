from ember_video import manage
import pytest


def test_media_only_lifecycle(monkeypatch):
    calls=[]
    monkeypatch.setattr(manage.local_services,'control',lambda n,a:calls.append((n,a)))
    monkeypatch.setattr(manage,'snapshot',lambda:{})
    monkeypatch.setattr(manage.local_services,'status',lambda:{n:{'installed':True} for n in manage.SERVICES})
    manage.control_all('restart')
    assert calls[:6]==[(n,'stop') for n in ('voice_service','text_image_service','image_video_service','video_relay','video_gateway','video_panel')]
    assert calls[6:]==[(n,'start') for n in ('voice_service','video_gateway','video_relay','video_panel')]
    assert set(manage.SERVICES)=={'voice_service','text_image_service','image_video_service','video_gateway','video_relay','video_panel'}


def test_busy_voice_does_not_stop_connectors(monkeypatch):
    calls=[]
    def control(n,a):
        calls.append((n,a));raise ValueError('service_busy')
    monkeypatch.setattr(manage.local_services,'control',control)
    with pytest.raises(ValueError):manage.control_all('stop')
    assert calls==[('voice_service','stop')]


def test_invalid_action():
    with pytest.raises(ValueError):manage.control_all('invalid')
