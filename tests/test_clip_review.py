import json
import pytest
from ember_video.projects import Scene

def fixture_clip(folder):
 av=pytest.importorskip('av');np=pytest.importorskip('numpy')
 folder.mkdir(parents=True,exist_ok=True)
 with av.open(str(folder/'video.mp4'),'w') as out:
  video=out.add_stream('libx264',rate=10);video.width=64;video.height=64;video.pix_fmt='yuv420p'
  audio=out.add_stream('aac',rate=24000);audio.layout='mono'
  for n in range(20):
   pixels=np.zeros((64,64,3),dtype=np.uint8);pixels[:,:,0 if n<10 else 2]=255
   for packet in video.encode(av.VideoFrame.from_ndarray(pixels,format='rgb24')):out.mux(packet)
   tone=(np.sin(np.arange(2400)*2*np.pi*400/24000)*.2).astype('float32').reshape(1,-1)
   frame=av.AudioFrame.from_ndarray(tone,format='fltp',layout='mono');frame.sample_rate=24000
   for packet in audio.encode(frame):out.mux(packet)
  for stream in (video,audio):
   for packet in stream.encode():out.mux(packet)
 (folder/'meta.json').write_text(json.dumps(dict(id=folder.name,duration=2)))


def test_contact_sheet_trim_feedback(tmp_path,monkeypatch):
 from ember_video import media,clip_review
 from PIL import Image
 monkeypatch.setattr(media,'STORE',tmp_path)
 ident='b'*32;fixture_clip(tmp_path/'clips'/ident)
 path,info=clip_review.sheet(ident)
 assert len(info['timestamps'])==10 and info['timestamps'][0]==0 and info['timestamps'][-1]>1.9
 with Image.open(path) as im:
  assert im.getpixel((160,100))[0]>200
  assert im.getpixel((1440,445))[2]>200
 path,info=clip_review.sheet(ident,1.1,1.9)
 assert min(info['timestamps'])>=1.1 and max(info['timestamps'])<1.9
 review=clip_review.feedback(ident,clip_review.Feedback(expected='blue',observed='blue frames',decision='accepted',start=1.1,end=1.9))
 assert review['review_key']==info['review_key']
 assert list((tmp_path/'clips'/ident).glob('feedback-*.json'))
 with pytest.raises(Exception):clip_review.sheet(ident,2,1)


def test_speed_trim_volume_and_mute(tmp_path,monkeypatch):
 from ember_video import media
 from ember_video.clip_reader import ClipReader
 from ember_video.clip_audio import mix_clip_audio
 np=pytest.importorskip('numpy')
 monkeypatch.setattr(media,'STORE',tmp_path)
 ident='c'*32;fixture_clip(tmp_path/'clips'/ident)
 reader=ClipReader(tmp_path/'clips'/ident/'video.mp4',speed=2,end=1.8)
 try:assert reader.image(.6).getpixel((20,20))[2]>200
 finally:reader.close()
 scene=dict(clip_id=ident,start=.2,duration=1,clip_start=.2,clip_end=1.2,clip_speed=2,clip_volume=0)
 silence=np.zeros((48000,2),dtype='float32')
 assert not mix_clip_audio(silence,[scene]).any()
 scene['clip_volume']=.5
 low=mix_clip_audio(silence,[scene]);scene['clip_volume']=1
 high=mix_clip_audio(silence,[scene])
 assert np.max(np.abs(high))>0 and np.allclose(high,low*2)
 assert not high[:4800].any() and not high[20000:].any()
 assert not silence.any()
 with pytest.raises(ValueError):Scene(id='a'*32,title='fixture',clip_speed=3)


def test_gateway_returns_native_image(monkeypatch):
 from ember_video import gateway
 monkeypatch.setattr(gateway.audio_client,'request',lambda *a,**k:b'jpeg-fixture')
 result=gateway.inspect_stock_video('a'*32)
 assert result.content[1].type=='image' and result.content[1].mimeType=='image/jpeg'
