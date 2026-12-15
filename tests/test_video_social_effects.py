"""Synthetic checks for social templates using the production compositor."""
import io
import numpy as np
from PIL import Image
from ember_video.animation import Layer,draw_layers
from ember_video.effect_templates import IDS,TemplateRequest,expand,catalog
from ember_video.scene_builder import template_demo
from ember_video.i18n import CATALOGS

def test_overlay_reveals_original_and_preserves_timing():
 base=Image.new('RGB',(100,160),'blue')
 for kind in ('flash','wipe'):
  l=Layer(kind=kind,start=1,end=2,color='#FFFFFF',motion='none').model_dump()
  assert draw_layers(base,[l],.9).tobytes()==base.tobytes()
  assert draw_layers(base,[l],1).getpixel((50,80))==(255,255,255)
  assert draw_layers(base,[l],2).tobytes()==base.tobytes()
  assert draw_layers(base,[l],1.9).tobytes()!=draw_layers(base,[l],1).tobytes()

def test_social_templates_render_real_animated_previews():
 for ident in IDS[6:]:
  layers=expand(TemplateRequest(template_id=ident,text='TEST',duration=.5,start=1),3)
  assert all(l['start']==1 and l['end']==1.5 for l in layers)
  response=template_demo(ident)
  gif=Image.open(io.BytesIO(response.body))
  assert gif.n_frames>1
  assert gif.size==(240,160)
  for lang in ('he','ru'):
   assert 'server.video.template_'+ident in CATALOGS[lang]
   assert 'server.video.template_'+ident+'_help' in CATALOGS[lang]

def test_particle_render_is_deterministic():
 base=Image.new('RGB',(100,160),'black')
 l=Layer(kind='confetti',end=2).model_dump()
 assert draw_layers(base,[l],.5).tobytes()==draw_layers(base,[l],.5).tobytes()
 assert draw_layers(base,[l],.5).tobytes()!=base.tobytes()


def test_sticker_transparency_and_project_roundtrip(tmp_path,monkeypatch):
 from ember_video import projects,scene_builder
 from ember_video.stickers import draw_sticker
 monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
 project=projects.create(projects.Project(title='fixture',scenes=[projects.Scene(id='a'*32,title='A'),projects.Scene(id='b'*32,title='B')]))
 for i,name in enumerate(('money','arrow','heart','like','star','cat')):
  image=draw_sticker(name,'#FFCC22')
  assert image.getpixel((0,0))[3]==0
  scene_builder.apply_template(project['id'],scene_builder.ApplyTemplate(revision=i+1,scene_id='a'*32,template_id='sticker_'+name,start=1,duration=2))
 final=projects.read(project['id'])
 assert final['scenes'][1]==project['scenes'][1]
 assert [l['sticker'] for l in final['scenes'][0]['layers']]==['money','arrow','heart','like','star','cat']
 assert all(l['start']==1 and l['end']==3 for l in final['scenes'][0]['layers'])

