import io
import numpy as np
import pytest
from PIL import Image
from pydantic import ValidationError
from ember_video import projects,media,media_worker,scene_builder
from ember_video.page_turn import compose

def test_paper_endpoints_and_reverse():
 a=Image.new('RGB',(90,160),'red');b=Image.new('RGB',a.size,'blue')
 assert np.array_equal(compose(a,b,0,'page_turn'),a)
 assert np.array_equal(compose(a,b,1,'page_turn'),b)
 mid=np.asarray(compose(a,b,.5,'page_turn'))
 assert ((mid[:,:,0]>150)&(mid[:,:,1]>150)).any()
 assert (mid[:,:,2]>mid[:,:,0]).any()
 assert not np.array_equal(mid,compose(a,b,.5))

def test_patch_round_trip_and_split(tmp_path,monkeypatch):
 monkeypatch.setattr(projects,'STORE',tmp_path)
 p=projects.create(projects.Project(title='fixture',scenes=[projects.Scene(id='a'*32,title='one',audio_job_id='b'*24)]))
 scene_builder.edit_scene(p['id'],scene_builder.ScenePatch(revision=1,scene_id='a'*32,changes={'transition_kind':'page_turn','transition_in':1.2}))
 s=projects.read(p['id'])['scenes'][0]
 assert s['transition_kind']=='page_turn' and s['transition_in']==1.2 and s['audio_job_id']=='b'*24
 for bad in ('bookflip','invalid'):
  with pytest.raises(ValidationError):projects.Scene(id='a'*32,title='fixture',transition_kind=bad)
 assert projects.Scene(id='a'*32,title='fixture').transition_kind=='dissolve'

def test_actual_cached_export(tmp_path,monkeypatch):
 import av
 from ember_video.media_options import OutputSettings
 monkeypatch.setattr(media,'STORE',tmp_path)
 import ember_video.scene_render_cache as cache
 monkeypatch.setattr(cache,'STORE',tmp_path)
 monkeypatch.setattr('ember_video.media_options.dimensions',lambda _: (90,160))
 ids=[]
 for color in ('red','blue'):
  buf=io.BytesIO();Image.new('RGB',(90,160),color).save(buf,'PNG')
  ids.append(media.asset(buf.getvalue(),'fixture')['id'])
 scenes=[projects.Scene(id=str(i+1)*32,title='fixture',image_id=aid,duration=2,transition_in=1.2 if i else 0,transition_kind='page_turn').model_dump() for i,aid in enumerate(ids)]
 resolved,audio=media_worker.timeline(dict(scenes=scenes))
 options=OutputSettings(subtitles='none').model_dump()
 for number in range(2):
  out=tmp_path/str(number);out.mkdir()
  media_worker.encode(out,resolved,audio,{'words':[]},options,lambda **_:None)
  with av.open(str(out/'output.mp4')) as c:frames=[f.to_ndarray(format='rgb24') for f in c.decode(video=0)]
  assert len(frames)==96
  assert frames[48][:,:,0].mean()>240
  mid=frames[62]
  assert ((mid[:,:,0]>150)&(mid[:,:,1]>150)).any()
  assert frames[85][:,:,2].mean()>240
 import json
 assert json.loads((out/'scene-cache.json').read_text())['reused']==2
