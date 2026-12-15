"""Numbered synthesis modes; playback speed is independent of generation speed."""
from contextlib import contextmanager

PROFILES={
 'quality':dict(number=0,steps=None,cfg=.5),
 'fast':dict(number=1,steps=None,cfg=.5),
 'super_fast':dict(number=2,steps=5,cfg=.5),
 'ultra_fast':dict(number=3,steps=3,cfg=0),
}

@contextmanager
def decoder_profile(model,quality):
 original=model.s3gen.inference
 steps=PROFILES[quality]['steps']
 def decode(*a,**kw):
  if steps is not None:kw['n_cfm_timesteps']=steps
  return original(*a,**kw)
 model.s3gen.inference=decode
 try:yield
 finally:model.s3gen.inference=original
