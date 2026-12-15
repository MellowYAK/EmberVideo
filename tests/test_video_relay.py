import io,json
from ember_video import relay
from deploy.video_relay import tunnel_keepalives

def test_keepalives_are_targeted_and_idempotent():
    before='ClientAliveInterval 900\nMatch User other\n ClientAliveInterval 800\nMatch User ember-tunnel\n PasswordAuthentication no\n ClientAliveInterval 0\n PermitListen 127.0.0.1:18893\nMatch all\n'
    after=tunnel_keepalives(before)
    assert after.startswith('ClientAliveInterval 900\nMatch User other\n ClientAliveInterval 800\n')
    assert 'Match User ember-tunnel\n ClientAliveInterval 20\n ClientAliveCountMax 3\n PasswordAuthentication no\n PermitListen 127.0.0.1:18893' in after
    assert tunnel_keepalives(after)==after

def test_restart_only_after_three_public_failures_with_local_health():
    assert relay.restart_needed(True,False,0)==(1,False)
    assert relay.restart_needed(True,False,1)==(2,False)
    assert relay.restart_needed(True,False,2)==(3,True)
    assert relay.restart_needed(False,False,2)==(0,False)
    assert relay.restart_needed(True,True,2)==(0,False)

def test_health_requires_correct_product(monkeypatch):
    class Response(io.BytesIO):status=200
    monkeypatch.setattr(relay.urllib.request,'urlopen',lambda *a,**k:Response(json.dumps(dict(status='ok',product='other')).encode()))
    assert not relay.healthy('http://fixture')
    monkeypatch.setattr(relay.urllib.request,'urlopen',lambda *a,**k:Response(json.dumps(dict(status='ok',product='ember_video')).encode()))
    assert relay.healthy('http://fixture')
