import json,re
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from ember_video import dubbing as d

@pytest.fixture
def project(tmp_path,monkeypatch):
 monkeypatch.setattr(d.media,'STORE',tmp_path)
 monkeypatch.setattr(d,'capabilities',lambda:{'installed':True})
 monkeypatch.setattr(d.pool,'submit',lambda *a:None)
 row=d.create(d.Create(name='fixture',request_id='fixture'))
 row.update(status='review',duration=10,speakers=[dict(id='speaker_0',name='',voice_id='')],segments=[dict(id='a'*32,start=0,end=4,speaker='speaker_0',text='source',translation='translated',uncertain=False,language=''),dict(id='b'*32,start=5,end=9,speaker='speaker_0',text='second',translation='second translated',uncertain=False,language='')])
 d.save(row);return row

def test_patch_preserves_other_segments_and_history(project):
 result=d.patch(project['id'],d.Patch(revision=1,segments=[dict(id='a'*32,text='corrected')]))
 assert result['revision']==2 and result['segments'][0]['translation']==''
 assert result['segments'][1]==project['segments'][1]
 assert json.loads((d.folder(project['id'])/'history/1.json').read_text())['segments'][0]['text']=='source'
 with pytest.raises(HTTPException) as error:d.patch(project['id'],d.Patch(revision=1))
 assert error.value.status_code==409

def test_manual_translation_and_settings(project):
 result=d.patch(project['id'],d.Patch(revision=1,segments=[dict(id='a'*32,text='corrected',translation='manual')],settings={'duck_gain':0}))
 assert result['segments'][0]['translation']=='manual' and result['duck_gain']==0
 with pytest.raises(HTTPException):d.patch(project['id'],d.Patch(revision=2,settings={'download_url':'bad'}))

def test_subtitles_need_no_voice_but_render_does(project):
 with pytest.raises(HTTPException):d.enqueue(project['id'],d.Action(revision=1,action='render'))
 result=d.enqueue(project['id'],d.Action(revision=1,action='subtitles'))
 assert result['status']=='queued'
 with pytest.raises(HTTPException):d.patch(project['id'],d.Patch(revision=1))

def test_blank_translation_blocks_export(project):
 result=d.patch(project['id'],d.Patch(revision=1,settings={'target_language':'en'}))
 assert all(not s['translation'] for s in result['segments'])
 with pytest.raises(HTTPException):d.enqueue(project['id'],d.Action(revision=2,action='subtitles'))

def test_validation_and_idempotency(project):
 assert d.create(d.Create(name='fixture',request_id='fixture'))['id']==project['id']
 with pytest.raises(HTTPException):d.create(d.Create(name='other',request_id='fixture'))
 for patch in [dict(start=float('nan')),dict(end=0),dict(speaker='speaker_99'),dict(end=11)]:
  with pytest.raises((HTTPException,ValidationError)):d.patch(project['id'],d.Patch(revision=1,segments=[dict(id='a'*32,**patch)]))

def test_catalogs_complete():
 root=d.ROOT
 keys=set(re.findall(r'data-t="([\w]+)"',(root/'ember_video/dubbing.html').read_text()))
 keys|=set(re.findall(r"\bt\('([\w]+)'\)",(root/'ember_video/dubbing.js').read_text()))
 for lang in ('ru','he'):
  cat=json.loads((root/f'app/locales/{lang}.json').read_text(encoding='utf-8'))
  assert all(('ui.local_voice.' if k.startswith('shell_') else 'ui.local_voice.dub_')+k in cat for k in keys)
  assert all('server.video.'+k in cat for k in ['dub_create_tool','dub_upload_tool','dub_read_tool','dub_edit_tool','dub_action_tool','dub_failed','dub_interrupted'])

def test_recovery_rejects_reused_pid(project):
 import psutil
 d.state(project['id'],status='running',owner_pid=__import__('os').getpid(),owner_created=psutil.Process().create_time()-100,worker_pid=0)
 d.recover()
 assert d.read(project['id'])['status']=='failed'

def test_chat_tools_pagination_and_bounded_receipt(project,monkeypatch):
 from ember_video import gateway as g
 monkeypatch.setattr(g.audio_client,'request',lambda *a,**kw:json.loads(json.dumps(project)))
 monkeypatch.setattr(g,'dubbing_links',lambda row:row)
 result=g.get_dubbing_project(project['id'],offset=0,limit=1)
 assert len(result['segments'])==1 and result['next_offset']==1 and result['total_segments']==2
 receipt=g.run_dubbing_project(project['id'],1,'subtitles')
 assert 'segments' not in receipt and receipt['total_segments']==2

def test_chat_monitor_uses_dubbing_download_route(project,monkeypatch):
 from ember_video import gateway as g
 monkeypatch.setattr(g.audio_client,'request',lambda *a,**kw:dict(jobs=[dict(id=project['id'],source='dubbing',result=dict(type='video',url='local'))],events=[],projects=[]))
 monkeypatch.setattr(g,'signature',lambda *a:'test-signature')
 result=g.get_activity_monitor()
 assert '/dubbing-file/'+project['id']+'/output?' in result['jobs'][0]['result']['url']

def test_ready_list_includes_direct_links_but_running_does_not(project,monkeypatch):
 from ember_video import gateway as g
 monkeypatch.setattr(g,'signature',lambda *a:'test-signature')
 project.update(status='ready',output_run='c'*32)
 monkeypatch.setattr(g.audio_client,'request',lambda *a:[dict(project)])
 row=g.get_dubbing_project()['projects'][0]
 assert row['download_url']==row['video_url']==row['result']['url']
 assert '/dubbing-file/' in row['download_url'] and row['delivery_instruction']
 project['status']='running'
 assert 'download_url' not in g.dubbing_links(dict(project))


def test_minimum_speed_defaults_legacy_and_patch(project):
 assert project['min_speed_percent']==105
 project.pop('min_speed_percent');d.save(project)
 assert d.read(project['id'])['min_speed_percent']==105
 result=d.patch(project['id'],d.Patch(revision=1,settings={'min_speed_percent':120}))
 assert result['min_speed_percent']==120
 for value in (0,201,float('nan')):
  with pytest.raises(ValidationError):d.Create(name='test',min_speed_percent=value)


@pytest.mark.parametrize('url,expected',[
 ('https://www.tiktok.com/@someone/video/123456789?is_from_webapp=1','https://www.tiktok.com/@someone/video/123456789'),
 ('https://vm.tiktok.com/ZMabc/?share=1','https://vm.tiktok.com/ZMabc/'),
 ('https://vt.tiktok.com/ZMabc/','https://vt.tiktok.com/ZMabc/'),
 ('https://www.tiktok.com/t/ZMabc/','https://www.tiktok.com/t/ZMabc/'),
 ('https://youtu.be/E2AoYIKwJqM','https://www.youtube.com/watch?v=E2AoYIKwJqM')])
def test_dubbing_social_source_urls(project,url,expected):
 row=d.create(d.Create(name='social',youtube_url=url))
 assert row['youtube_url']==expected

@pytest.mark.parametrize('url',['https://www.tiktok.com/@someone','https://www.tiktok.com/@someone/live','https://tiktok.com.evil.test/@a/video/123','http://vm.tiktok.com/abc','https://user:pass@vm.tiktok.com/abc','https://vm.tiktok.com:8080/abc'])
def test_dubbing_rejects_non_video_social_urls(project,url):
 with pytest.raises(HTTPException) as error:d.create(d.Create(name='bad',youtube_url=url))
 assert error.value.status_code==400

def test_tiktok_dubbing_capabilities_are_top_level(monkeypatch):
 from ember_video import gateway as g
 caps=d.capabilities()
 assert 'tiktok' in caps['source_platforms'] and caps['tiktok_short_links']
 assert caps['source_url_field']=='youtube_url'
 monkeypatch.setattr(g.audio_client,'request',lambda path: [] if path=='/social/connections' else caps if path=='/dubbing/capabilities' else {})
 result=g.get_media_capabilities()
 assert result['tiktok_downloads'] and 'tiktok' in result['source_platforms']
 assert result['dubbing']==result['speech_guide']['dubbing']
 assert result['dubbing']['capabilities']==caps
 for lang in ('ru','he'):
  cat=json.loads((d.ROOT/f'app/locales/{lang}.json').read_text(encoding='utf-8'))
  for key in ('download_guide','download_import_tool','dub_create_tool'):
   assert 'TikTok' in cat['server.video.'+key]
   assert 'create_dubbing_project' in cat['server.video.'+key]

def test_auto_correction_default_toggle_preserves_original(project):
 assert project['auto_correct'] is True
 old=project['segments'][0]['text']
 row=d.patch(project['id'],d.Patch(revision=1,settings={'auto_correct':False},segments=[dict(id='a'*32,text='fixed')]))
 assert row['auto_correct'] is False
 assert json.loads((d.folder(row['id'])/'history/1.json').read_text())['segments'][0]['text']==old


def test_imported_source_clip_is_exposed_to_normal_chat(project):
 d.write_json(d.folder(project['id'])/'source-download.json',{'id':'f'*32})
 assert d.read(project['id'])['source_clip_id']=='f'*32
