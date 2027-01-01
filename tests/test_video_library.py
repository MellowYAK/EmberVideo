"""Destinations, upload state and video templates, on real small video files."""
import asyncio,json,time,uuid
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from ember_video import media,music,projects,project_tracking,social,tiktok,buffer_social,video_library as library,video_templates as templates,youtube
from ember_video.media_worker import encode_full
from ember_video.voice_server import app

HEADERS={'x-ember-request':'1','x-ember-language':'en'}
client=TestClient(app,base_url='http://127.0.0.1:8890',headers=HEADERS)
LOGO='d'*32;PICTURE='e'*32;TRACK='f'*32
LAYER=dict(start=0,end=2)

@pytest.fixture
def home(tmp_path,monkeypatch):
    from PIL import Image
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects');monkeypatch.setattr(social,'HOME',tmp_path)
    monkeypatch.setattr(media,'STORE',tmp_path/'media');monkeypatch.setattr(music,'STORE',tmp_path/'media')
    monkeypatch.setattr(media,'AUDIO_HOME',tmp_path/'voice');monkeypatch.setattr(templates,'STORE',tmp_path/'video-templates')
    monkeypatch.setattr(templates,'voice_rows',lambda:{'narrator':'Narrator'})
    monkeypatch.setattr(youtube,'channels',lambda:[dict(id='yt-a',title='Channel A')]);monkeypatch.setattr(tiktok,'channels',lambda:[]);monkeypatch.setattr(buffer_social,'channels',lambda:[])
    for ident in (LOGO,PICTURE):
        folder=tmp_path/'media/assets'/ident;folder.mkdir(parents=True);Image.new('RGBA',(90,160),(40,90,160,255)).save(folder/'image.png')
    folder=tmp_path/'media/music'/TRACK;folder.mkdir(parents=True);(folder/'audio.wav').write_bytes(b'x')
    (folder/'meta.json').write_text(json.dumps(dict(id=TRACK,name='Calm piano',revision=1,archived=False)),encoding='utf-8')
    folder=tmp_path/'voice/jobs'/('1'*24);folder.mkdir(parents=True)
    (folder/'spec.json').write_text(json.dumps(dict(mode='tts',voice='narrator',model='chatterbox',language='he',speed=1.1,text='private words')),encoding='utf-8')
    return tmp_path

def title(text):return dict(LAYER,kind='text',text=text,color='#FF8800',font='serif',motion='bounce',font_size=90)
def scene(name,**extra):return projects.Scene(id=uuid.uuid4().hex,title=name,duration=2,image_id=PICTURE,**extra)

def source():
    logo=dict(LAYER,kind='image',image_id=LOGO,x=.9,y=.1,width=.15)
    return projects.create(projects.Project(title='First video',language='he',audio_job_id='1'*24,
        scenes=[scene('a',effect='zoom_in',script='Secret script',layers=[title('Old title'),logo]),
                scene('b',effect='pan_left',transition_in=.4,transition_kind='page_turn',layers=[dict(LAYER,kind='confetti'),logo]),
                scene('c',effect='fade',layers=[logo])],
        output=dict(orientation='portrait',caption_style='karaoke',highlight_color='#00FFAA',font_size=60,position='middle',music_id=TRACK,music_gain=.3)))

def render(project,status='ready',kind='render',real=False,words=()):
    import av,numpy as np
    ident=uuid.uuid4().hex;folder=media.item('jobs',ident);folder.mkdir(parents=True)
    options={**project['output'],'subtitles':'phrase'};alignment=dict(words=list(words),duration=6)
    if real:
        scenes=[dict(s,start=n*2) for n,s in enumerate(project['scenes'])]
        encode_full(folder,scenes,np.zeros(24000*6,dtype=np.float32),alignment,{**options,'music_id':'','resolution':240},lambda **k:None)
    else:
        with av.open(str(folder/'output.mp4'),'w') as out:
            stream=out.add_stream('libx264',rate=12);stream.width,stream.height,stream.pix_fmt=90,160,'yuv420p'
            for n in range(24):
                for packet in stream.encode(av.VideoFrame.from_ndarray(np.full((160,90,3),n*9,dtype=np.uint8),format='rgb24')):out.mux(packet)
            for packet in stream.encode():out.mux(packet)
    spec=dict(kind=kind,project=project,options=options,alignment=alignment)
    (folder/'spec.json').write_text(json.dumps(spec),encoding='utf-8')
    (folder/'status.json').write_text(json.dumps(dict(id=ident,status=status,kind=kind,duration=6 if real else 2)),encoding='utf-8')
    projects.video_record(ident,spec);return ident

def log(pid,jid,status='published',platform='youtube',channel='yt-a',**extra):
    with social.database() as db:social.save(db,dict(dict(id=uuid.uuid4().hex,project_id=pid,channel_id=channel,platform=platform,status=status,remote_id='r',title='Logged',language='he',video_job_id=jid,url='https://example.com/v',created_at=time.time()),**extra))

# --- Destinations and upload state ---

def test_destination_then_upload_state(home):
    project=source();pid=project['id']
    assert library.project_row(project)['state']=='no_video'
    jid=render(project)
    row=client.post(f'/projects/{pid}/destinations',json=dict(destinations=[dict(platform='youtube',name='YouTube'),dict(platform='tiktok',name='TikTok')])).json()
    assert row['state']=='not_uploaded' and [d['state'] for d in row['destinations']]==['not_uploaded']*2
    log(pid,jid)
    row=library.project_row(project)
    assert row['state']=='partly' and [d['state'] for d in row['destinations']]==['uploaded','not_uploaded']
    row=client.post(f'/projects/{pid}/upload-mark',json=dict(platform='tiktok',url='https://www.tiktok.com/@me/video/1')).json()
    assert row['state']=='uploaded' and row['destinations'][1]['url'].endswith('/1') and row['destinations'][1]['marked_by']=='person'
    assert projects.read(pid)==project  # Neither marks nor places make a new version of the project.

def test_a_later_upload_is_stronger_than_an_old_not_uploaded_mark(home):
    project=source();pid=project['id'];jid=render(project);log(pid,jid,created_at=time.time()-50)
    library.mark(pid,library.Mark(platform='youtube',uploaded=False))
    assert library.project_row(project)['state']=='not_uploaded'
    log(pid,jid,created_at=time.time()+5)
    assert library.project_row(project)['state']=='uploaded'

@pytest.mark.parametrize('status,extra,state',[('draft',{},'not_uploaded'),('unknown',{},'check'),('published',{'remote_id':''},'check'),('uploaded',{},'waiting'),
    ('scheduled',{'publish_at':'2099-01-01T10:00:00Z'},'scheduled'),('scheduled',{'publish_at':'2020-01-01T10:00:00Z'},'uploaded')])
def test_only_proof_counts_as_uploaded(home,status,extra,state):
    project=source();log(project['id'],render(project),status,**extra)
    assert library.project_row(project)['state']==state

def test_two_channels_of_one_platform_stay_apart(home):
    project=source();pid=project['id'];render(project)
    rows=[project_tracking.Label(platform='youtube',name='News'),project_tracking.Label(platform='youtube',name='Cooking')]
    library.assign(pid,library.Destinations(destinations=rows))
    with pytest.raises(HTTPException) as error:library.mark(pid,library.Mark(platform='youtube'))
    assert error.value.status_code==409
    row=library.mark(pid,library.Mark(platform='youtube',name='cooking'))
    assert {d['name']:d['state'] for d in row['destinations']}=={'News':'not_uploaded','Cooking':'uploaded'}

def test_assigning_places_keeps_the_plan(home):
    project=source();pid=project['id'];task=project_tracking.Task(id='final',name='Final',kind='render')
    project_tracking.update(pid,project_tracking.Update(revision=0,tasks=[task]))
    library.assign(pid,library.Destinations(destinations=[project_tracking.Label(platform='other',name='School site')]))
    assert project_tracking.read(pid)['tasks'][0]['id']=='final'

def test_list_filters_and_earlier_uploads(home):
    a=source();b=source();log(a['id'],render(a));render(b);log('9'*32,'8'*32,title='Old film')
    data=client.get('/my-videos/data').json()
    assert data['counts']=={'all':2,'earlier':1,'uploaded':1,'not_uploaded':1,'no_video':0}
    assert client.get('/my-videos/data?state=not_uploaded').json()['items'][0]['project_id']==b['id']
    assert client.get('/my-videos/data?state=earlier').json()['items'][0]['title']=='Old film'
    assert client.get('/my-videos/poster/'+library.ready_videos(a['id'])[0]['id']).headers['content-type']=='image/jpeg'

def test_link_must_be_https(home):
    project=source();render(project)
    assert client.post(f"/projects/{project['id']}/upload-mark",json=dict(platform='youtube',url='javascript:alert(1)')).status_code==400

# --- Templates ---

def saved(name='Recipe style',**extra):
    project=source();return project,client.post('/video-templates/save',json=dict(name=name,video_job_id=render(project,**extra))).json()

def test_template_keeps_style_and_survives_archiving(home):
    project,row=saved(real=True,words=[dict(text='Hello',start=1.5,end=2.5)])
    style=row['style'];settings=style['settings']
    assert (settings['caption_style'],settings['highlight_color'],settings['font_size'],settings['orientation'])==('karaoke','#00FFAA',60,'portrait')
    assert style['music']==[dict(id=TRACK,name='Calm piano')] and style['voice']['voice_id']=='narrator' and len(style['overlays'])==1
    assert 'Old title' not in json.dumps({k:style[k] for k in ('opening','middle','closing')})
    projects.archive_selected(projects.ArchiveSelection(revisions={project['id']:1}))
    assert client.get(row['poster_url']).status_code==200 and client.get(row['sample_url']).headers['content-type']=='video/mp4'

def test_questions_come_first_and_change_nothing(home):
    _,row=saved();new=projects.create(projects.Project(title='Second',scenes=[scene('x')]))
    answer=client.post(f"/video-templates/{row['id']}/use",json=dict(project_id=new['id'],revision=1)).json()
    assert answer['status']=='needs_answers' and [q['id'] for q in answer['questions']]==['keep_music','keep_voice','keep_overlays']
    assert 'Calm piano' in answer['questions'][0]['question'] and projects.read(new['id'])==new

def test_style_is_applied_without_touching_content(home):
    _,row=saved()
    new=projects.create(projects.Project(title='Second',language='ru',scenes=[scene('x',script='New words',layers=[title('New title')|dict(color='#111111',motion='fade')]),scene('y'),scene('z'),scene('w')]))
    use=dict(project_id=new['id'],revision=1,keep_music=True,keep_voice=True,keep_overlays=True)
    result=client.post(f"/video-templates/{row['id']}/use",json=use).json();after=projects.read(new['id']);first=after['scenes'][0]
    assert result['status']=='applied' and after['revision']==2 and after['title']=='Second' and after['language']=='ru'
    assert first['script']=='New words' and first['image_id']==PICTURE and first['layers'][0]['text']=='New title'
    assert first['layers'][0]['color']=='#FF8800' and first['layers'][0]['motion']=='bounce'
    assert [s['effect'] for s in after['scenes']]==['zoom_in','pan_left','pan_left','fade'] and after['scenes'][1]['transition_kind']=='page_turn'
    assert after['output']['music_id']==TRACK and after['output']['caption_style']=='karaoke' and result['template']['voice']['voice_id']=='narrator'
    assert all(any(l['kind']=='image' for l in s['layers']) for s in after['scenes'])
    again=client.post(f"/video-templates/{row['id']}/use",json=dict(use,revision=2)).json()
    assert [len(s['layers']) for s in projects.read(new['id'])['scenes']]==[len(s['layers']) for s in after['scenes']] and again['revision']==3
    assert projects.restore(new['id'],projects.Restore(version=1,revision=3))['scenes'][0]['layers'][0]['color']=='#111111'

def test_declined_parts_are_left_out(home):
    _,row=saved();new=projects.create(projects.Project(title='Second',scenes=[scene('x')]))
    result=client.post(f"/video-templates/{row['id']}/use",json=dict(project_id=new['id'],revision=1,keep_music=False,keep_voice=False,keep_overlays=False)).json()
    after=projects.read(new['id']);assert after['output']['music_id']=='' and result['template']['voice'] is None
    assert not any(l['kind']=='image' for l in after['scenes'][0]['layers'])
    assert result['title_suggestions'][0]['titles'][0]['style']['font']=='serif'

def test_new_project_from_remembered_choices_and_missing_music(home):
    _,row=saved();row=client.post('/video-templates/'+row['id'],json=dict(revision=1,ask=dict(music='keep',voice='change',overlays='change'))).json()
    (home/'media/music'/TRACK/'audio.wav').unlink()
    result=client.post(f"/video-templates/{row['id']}/use",json=dict(title='Third')).json();after=projects.read(result['project_id'])
    assert result['created'] and len(after['scenes'])==3 and after['output']['music_id']=='' and after['output']['caption_style']=='karaoke'
    assert client.get(f"/projects/{after['id']}/video-template").json()['name']=='Recipe style'

def test_word_by_word_look_becomes_the_template_look(home):
    words=[dict(text='w',start=n,end=n+.5,caption=dict(color='#123456',style='pop')) for n in range(5)]
    _,row=saved(words=words);assert row['style']['settings']['caption_color']=='#123456' and row['style']['settings']['caption_style']=='pop'

def test_outside_video_and_repeated_name_are_explained(home):
    project,row=saved()
    assert client.post('/video-templates/save',json=dict(name='Other',video_job_id=render(project,kind='import_video'))).status_code==409
    assert client.post('/video-templates/save',json=dict(name=' recipe  STYLE ',video_job_id=render(project))).status_code==409

def test_removed_template_can_return(home):
    _,row=saved();url='/video-templates/'+row['id']
    client.post(url,json=dict(revision=1,archived=True));listed=client.get('/video-templates/data').json()
    assert not listed['items'] and listed['archived_count']==1
    client.post(url,json=dict(revision=2,archived=False));assert len(client.get('/video-templates/data').json()['items'])==1

@pytest.mark.parametrize('said,name',[('make a video with the cooking template','Cooking'),('תעשה לי סרטון חדש עם השבלון של המתכונים','מתכונים'),('cooking short','Cooking short'),('use the news one',None),('something else',None)])
def test_free_language_finds_the_template(home,said,name):
    for n in ('Cooking','Cooking short','מתכונים','News morning','News evening'):saved(n)
    found=client.get('/video-templates/find',params=dict(query=said)).json()
    assert (found['template'] or {}).get('name')==name and (name or found['candidates'])

def test_chat_tools_reach_the_same_actions(home,monkeypatch):
    from ember_video import gateway
    def request(path,data=None,**k):
        r=client.get(path) if data is None else client.post(path,json=data)
        assert r.status_code==200,r.text
        return r.content if k.get('binary') else r.json()
    monkeypatch.setattr(gateway.audio_client,'request',request)
    project=source();render(project);call=lambda name,args:asyncio.run(gateway.mcp.call_tool(name,args))
    call('save_video_template',dict(name='Cooking',project_id=project['id']))
    assert gateway.use_video_template('my cooking template',title='New')['status']=='needs_answers'
    done=gateway.use_video_template('my cooking template',title='New',keep_music=True,keep_voice=True,keep_overlays=False)
    assert done['status']=='applied' and done['created'] and done['monitor_url']
    assert gateway.use_video_template('unknown thing',title='New')['status']=='choose_template'
    call('set_project_destinations',dict(project_id=project['id'],destinations=[dict(platform='tiktok',name='TikTok')]))
    assert gateway.mark_video_uploaded(project['id'],'tiktok')['state']=='uploaded'
    assert gateway.list_my_videos(state='uploaded')['total']==1
    assert gateway.preview_video_template(gateway.list_video_templates()['items'][0]['id']).content[1].type=='image'

def test_preview_moment_has_subtitles_and_no_title():
    words=[dict(text='a',start=1,end=2),dict(text='b',start=3,end=4),dict(text='c',start=6,end=7)]
    scenes=[dict(duration=5,layers=[dict(kind='text',start=0,end=5)]),dict(duration=5,layers=[])]
    assert templates.first_caption(words,10,scenes)==6.5 and templates.first_caption([],10,scenes)==3
