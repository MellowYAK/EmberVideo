import json
from types import SimpleNamespace
from ember_video.source_captions import parse,candidates,collect,evidence

def test_parse_timestamps_and_preserve_repetition():
    cues=parse('WEBVTT\n\n00:00.000 --> 00:01.000\n<b>Hi</b>\n\n00:01.000 --> 00:02.000\nHi\n','vtt')
    assert len(cues)==2 and cues[0]==dict(start=0,end=1,text='Hi')
    assert parse('1\n00:00:01,500 --> 00:00:02,500\nA &amp; B','srt')[0]['text']=='A & B'
    raw=json.dumps({'events':[{'tStartMs':1000,'dDurationMs':2000,'segs':[{'utf8':'hello'}]}]})
    assert parse(raw,'json3')[0]['end']==3

def test_excludes_platform_translation_and_live_chat():
    info={'language':'ru','automatic_captions':{'ru':[{'url':'https://example.com/?lang=ru','ext':'vtt'}],'he':[{'url':'https://example.com/?lang=ru&tlang=he','ext':'vtt'}]},'subtitles':{'live_chat':[{'ext':'json3'}]}}
    assert [x['language'] for x in candidates(info)]==['ru']

def test_embedded_tiktok_caption_is_saved_without_network(tmp_path):
    info={'subtitles':{'he':[{'ext':'srt','data':'1\n00:00:00,000 --> 00:00:02,000\nfixture'}]}}
    result=collect(info,None,tmp_path)
    assert result['status']=='available' and (tmp_path/'caption-0.srt').exists()
    row={'segments':[{'id':'a','start':1,'end':3,'language':'he'},{'id':'b','start':1,'end':3,'language':'ru'}]}
    assert set(evidence(row,result))=={'a'}
    assert evidence(row,result)['a'][0]['kind']=='platform'

def test_caption_failure_does_not_abort_import(tmp_path):
    def fail(url):raise OSError()
    result=collect({'subtitles':{'ru':[{'url':'https://example.com','ext':'vtt'}]}},SimpleNamespace(urlopen=fail),tmp_path)
    assert result['status']=='failed' and not result['tracks']

def test_project_evidence_reaches_chat_without_mutating_transcript(tmp_path,monkeypatch):
    from ember_video import dubbing as d,gateway as g
    monkeypatch.setattr(d.media,'STORE',tmp_path)
    ident='a'*32;p=d.folder(ident);p.mkdir(parents=True)
    original={'id':ident,'segments':[dict(id='one',start=0,end=2,text='ASR',language='he'),dict(id='two',start=3,end=4,text='later',language='he')]}
    d.save(original)
    collect({'subtitles':{'he':[{'ext':'srt','data':'1\n00:00:00,000 --> 00:00:02,000\ncaption'}]}},None,p)
    row=d.read(ident)
    assert row['segments']==original['segments']
    assert row['caption_evidence']['one'][0]['text']=='caption'
    monkeypatch.setattr(g.audio_client,'request',lambda *a,**kw:d.read(ident))
    monkeypatch.setattr(g,'dubbing_links',lambda row:row)
    assert g.get_dubbing_project(ident,offset=0,limit=1)['caption_evidence']['one']
    assert not g.get_dubbing_project(ident,offset=1,limit=1)['caption_evidence']
    d.save(row)
    assert 'caption_evidence' not in json.loads((p/'project.json').read_text())
