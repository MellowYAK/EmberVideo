import pytest
from fastapi import HTTPException
from ember_video import stock_video as stock
from ember_video.projects import Scene

def row(w,h,ident=1):
 return dict(id=ident,duration=3,url='https://www.pexels.com/video/1/',video_files=[dict(file_type='video/mp4',width=w,height=h,link='https://videos.pexels.com/a.mp4')])

@pytest.mark.parametrize('orientation,expected',[('portrait',[1]),('landscape',[2]),('square',[3]),('all',[1,2,3])])
def test_orientation_checks_actual_selected_file(monkeypatch,orientation,expected):
 monkeypatch.setattr(stock,'request',lambda *args:dict(videos=[row(720,1280,1),row(1920,1080,2),row(1080,1080,3)]))
 assert [r['provider_id'] for r in stock.search('ocean',orientation)['results']]==expected

def test_provider_and_dimensions():
 r=row(720,1280);r['video_files'][0]['link']='https://evil.test/a.mp4'
 assert stock.normalize(r) is None
 assert not stock.public_url('https://pexels.com.evil.test/a')
 assert not stock.public_url('https://user:password@videos.pexels.com/a')
 assert Scene(id='a'*32,title='x',clip_id='b'*32,clip_start=2,clip_loop=True).clip_loop
 with pytest.raises(ValueError):Scene(id='a'*32,title='x',clip_start=float('nan'))

def test_clip_frames_start_freeze_loop(tmp_path):
 av=pytest.importorskip('av');np=pytest.importorskip('numpy')
 from ember_video.clip_reader import ClipReader
 path=tmp_path/'clip.mp4'
 with av.open(str(path),'w') as out:
  stream=out.add_stream('libx264',rate=10);stream.width=64;stream.height=64;stream.pix_fmt='yuv420p'
  for n in range(20):
   frame=np.zeros((64,64,3),dtype=np.uint8);frame[:,:,0 if n<10 else 2]=255
   for packet in stream.encode(av.VideoFrame.from_ndarray(frame,format='rgb24')):out.mux(packet)
  for packet in stream.encode():out.mux(packet)
 reader=ClipReader(path)
 try:
  assert reader.image(0).getpixel((30,30))[0]>200
  assert reader.image(1.5).getpixel((30,30))[2]>200
  assert reader.image(9).getpixel((30,30))[2]>200
 finally:reader.close()
 reader=ClipReader(path,loop=True)
 try:
  reader.image(1.5)
  assert reader.image(2.1).getpixel((30,30))[0]>200
 finally:reader.close()
 reader=ClipReader(path,start=1.2)
 try:assert reader.image(0).getpixel((30,30))[2]>200
 finally:reader.close()

def test_clip_project_asset_reuse_and_validation(tmp_path,monkeypatch):
 from ember_video import projects,media
 monkeypatch.setattr(projects,'STORE',tmp_path/'projects');monkeypatch.setattr(media,'STORE',tmp_path/'media')
 ident='b'*32
 media.write(media.item('clips',ident)/'meta.json',dict(id=ident,provider_id=7,duration=3))
 created=projects.create(projects.Project(title='fixture',scenes=[Scene(id='a'*32,title='scene',clip_id=ident)]))
 monkeypatch.setattr(stock,'request',lambda *a:pytest.fail('duplicate download'))
 assert stock.import_clip(stock.ImportClip(provider_id=7,project_id=created['id']))['id']==ident
 assert any(x['kind']=='clip' and x['asset_id']==ident for x in projects.workspace(created['id'])['assets'])
 media.validate_materials(created)
 created['scenes'][0]['clip_start']=3
 with pytest.raises(HTTPException):media.validate_materials(created)
