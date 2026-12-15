import json
import shutil
import subprocess
from pathlib import Path
import pytest
from fastapi import HTTPException
from ember_video import download_tools as d, media, projects

@pytest.fixture
def isolated(monkeypatch,tmp_path):
    monkeypatch.setattr(media,'STORE',tmp_path/'media')
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    monkeypatch.setattr(d.pool,'submit',lambda *a:None)
    return tmp_path

def test_urls_and_batch_atomic_validation(isolated):
    assert d.canonical('https://youtu.be/abcdefghijk?t=10')=='https://www.youtube.com/watch?v=abcdefghijk'
    assert d.canonical('https://www.youtube.com/shorts/abcdefghijk').endswith('abcdefghijk')
    for url in ('http://youtu.be/abcdefghijk','https://evil.test/watch?v=abcdefghijk','https://youtube.com.evil.test/watch?v=abcdefghijk','https://user@youtube.com/watch?v=abcdefghijk','https://youtube.com/playlist?list=123','https://127.0.0.1/'):
        with pytest.raises(ValueError):d.canonical(url)
    with pytest.raises(HTTPException):d.start(d.Batch(urls=['https://youtu.be/abcdefghijk','https://evil.test']))
    assert d.assets()==[]
    result=d.start(d.Batch(urls=['https://youtu.be/abcdefghijk','https://www.youtube.com/watch?v=abcdefghijk']))
    assert len(result['items'])==1
    ident=result['items'][0]['id']
    assert d.cancel(ident)['status']=='cancelled'
    d.run(ident)
    assert d.status(ident)['status']=='cancelled'

def test_missing_project_does_not_enqueue(isolated):
    with pytest.raises(HTTPException):d.start(d.Batch(urls=['https://youtu.be/abcdefghijk'],project_id='a'*32))
    assert not d.assets()

@pytest.mark.parametrize('url,provider',[('https://youtu.be/abcdefghijk','youtube'),('https://www.tiktok.com/@fixture/video/123456789','tiktok')])
@pytest.mark.parametrize('mode',['audio','video'])
def test_real_conversion_and_project_attachment(isolated,monkeypatch,mode,url,provider):
    ff=pytest.importorskip('imageio_ffmpeg');pytest.importorskip('av');yt=pytest.importorskip('yt_dlp')
    source=isolated/'fixture.mp4'
    subprocess.run([ff.get_ffmpeg_exe(),'-v','error','-f','lavfi','-i','color=c=blue:s=64x96:d=1','-f','lavfi','-i','sine=frequency=440:duration=1','-c:v','libx264','-c:a','aac','-shortest',str(source)],check=True)
    project=projects.create(projects.Project(title='fixture'))
    row=d.start(d.Batch(urls=[url],mode=mode,project_id=project['id']))['items'][0]
    class Fake:
        def __init__(self,options):self.options=options
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def extract_info(self,*args,**kw):
            self.path=Path(self.options['outtmpl'].replace('%(ext)s','mp4'));shutil.copyfile(source,self.path)
            return dict(id='abcdefghijk',title='fixture',duration=1)
        def prepare_filename(self,info):return str(self.path)
    monkeypatch.setattr(yt,'YoutubeDL',Fake)
    d.worker(row['id'])
    result=d.read(row['id']);assert result['status']=='ready'
    assert .9<result['duration']<1.2
    assert Path(d.file(row['id']).path).stat().st_size>100
    assets=projects.workspace(project['id'])['assets']
    assert assets[0]['kind']==('clip' if mode=='video' else 'download')
    d.attach(row['id'],project['id']);assert len(projects.workspace(project['id'])['assets'])==1
    if mode=='video':
        meta=json.loads((media.item('clips',row['id'])/'meta.json').read_text());assert meta['orientation']=='portrait' and meta['provider']==provider

def test_failed_item_preserves_other_queue_items(isolated,monkeypatch):
    yt=pytest.importorskip('yt_dlp');pytest.importorskip('imageio_ffmpeg');pytest.importorskip('av')
    rows=d.start(d.Batch(urls=['https://youtu.be/abcdefghijk','https://youtu.be/12345678901']))['items']
    def fail(*args,**kwargs):raise RuntimeError('synthetic')
    monkeypatch.setattr(yt,'YoutubeDL',fail)
    d.worker(rows[0]['id'])
    assert d.read(rows[0]['id'])['status']=='failed'
    assert d.read(rows[1]['id'])['status']=='queued'
    with pytest.raises(HTTPException):d.file(rows[0]['id'])

def test_running_cancel_stops_owned_worker_tree(isolated,monkeypatch):
    row=d.start(d.Batch(urls=['https://youtu.be/abcdefghijk']))['items'][0]
    ident=row['id'];row['status']='running';media.write(d.folder(ident)/'meta.json',row)
    d.cancel(ident)
    killed=[]
    class Child:
        def kill(self):killed.append('child')
    class Process:
        pid=123;returncode=None
        def poll(self):return self.returncode
        def wait(self,timeout):self.returncode=-1
        def children(self,recursive):return [Child()]
        def kill(self):killed.append('worker')
    proc=Process()
    monkeypatch.setattr(d.subprocess,'Popen',lambda *a,**kw:proc)
    monkeypatch.setattr(d.psutil,'Process',lambda pid:proc)
    d.run(ident)
    assert killed==['child','worker']
    assert d.read(ident)['status']=='cancelled'

def test_combined_audio_preserves_order_and_individual_files(isolated):
    ff=pytest.importorskip('imageio_ffmpeg');np=pytest.importorskip('numpy');sf=pytest.importorskip('soundfile');pytest.importorskip('av')
    result=d.start(d.Batch(urls=['https://youtu.be/abcdefghijk','https://youtu.be/12345678901'],mode='audio',combine=True))
    for row,freq in zip(result['items'],[440,880]):
        output=d.folder(row['id'])/'audio.mp3'
        subprocess.run([ff.get_ffmpeg_exe(),'-v','error','-f','lavfi','-i',f'sine=frequency={freq}:duration=0.5','-c:a','libmp3lame',str(output)],check=True)
        row.update(status='ready',duration=.5);media.write(d.folder(row['id'])/'meta.json',row)
    ident=result['combined']['id'];d.merge_audio(ident)
    combined=d.read(ident);assert combined['status']=='ready'
    assert [s['asset_id'] for s in combined['segments']]==[s['id'] for s in result['items']]
    audio,rate=sf.read(str(d.folder(ident)/'audio.mp3'));assert .95<len(audio)/rate<1.1
    for start,expected in [(.1,440),(.6,880)]:
        piece=audio[int(start*rate):int((start+.2)*rate),0]
        peak=np.fft.rfftfreq(len(piece),1/rate)[np.argmax(abs(np.fft.rfft(piece)))]
        assert abs(peak-expected)<10
    assert all((d.folder(s['id'])/'audio.mp3').exists() for s in result['items'])

def test_combined_audio_never_silently_skips_failed_source(isolated):
    pytest.importorskip('imageio_ffmpeg');pytest.importorskip('av')
    result=d.start(d.Batch(urls=['https://youtu.be/abcdefghijk'],mode='audio',combine=True))
    ident=result['combined']['id'];d.merge_audio(ident)
    assert d.read(ident)['status']=='failed'
    assert d.read(ident)['error_key'].endswith('download_merge_sources_failed')
    with pytest.raises(HTTPException):d.start(d.Batch(urls=['https://youtu.be/abcdefghijk'],mode='video',combine=True))
