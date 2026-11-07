"""Cylindrical paper fold with reverse ink and soft cast shadow."""
import math
import numpy as np
from PIL import Image, ImageFilter

def curl(old,new,p):
    if p<=0:return old.astype(np.uint8)
    if p>=1:return new.astype(np.uint8)
    H,W=old.shape[:2]
    y,x=np.mgrid[:H,:W].astype(np.float32)
    nx,ny=math.cos(.17),math.sin(.17)
    q=x*nx+y*ny;v=-x*ny+y*nx
    qmax=(W-1)*nx+(H-1)*ny
    def sample(page,s):
        sx=s*nx-v*ny;sy=s*ny+v*nx
        valid=(sx>=0)&(sx<=W-1)&(sy>=0)&(sy<=H-1)
        ix=np.clip(sx,0,W-1).astype(np.int32);iy=np.clip(sy,0,H-1).astype(np.int32)
        return page[iy,ix],valid
    ease=p*p*(3-2*p)
    radius=W*(.085+.035*math.sin(math.pi*p))
    a=(qmax+radius)*(1-ease)+(-math.pi*radius-W*.028)*ease
    d=q-a
    # Front half before it turns over, then the visible reverse of the sheet.
    theta=np.arcsin(np.clip(d/radius,0,1))
    sf=a+radius*theta
    front,vf=sample(old,sf)
    sb=np.where(d>=0,a+radius*(math.pi-theta),2*a+math.pi*radius-q)
    bleed,vb=sample(old,sb)
    folded=(d<=radius)&vb&(sb>=a)
    flat=d<=0
    curved=(d>=0)&(d<=radius)&vf
    coverage=flat|curved|folded
    # Paper casts a broad, soft shadow onto the newly revealed page.
    mask=Image.fromarray((coverage*255).astype(np.uint8))
    shadow=np.asarray(mask.filter(ImageFilter.GaussianBlur(W/60)),dtype=np.float32)/255
    frame=new*(1-.34*shadow[...,None])
    frame[flat]=old[flat]
    front_light=.72+.28*np.cos(theta)
    shaded=front*front_light[...,None]
    frame[curved]=shaded[curved]
    # Warm reverse, subtle printed-ink show-through and curved highlight.
    reverse=np.array([248,244,231],np.float32)*.91+bleed*.09
    light=np.where(d>=0,.72+.28*np.cos(theta),1.)
    spec=.085*np.exp(-((d/radius-.52)/.19)**2)
    reverse=reverse*(light+spec)[...,None]
    frame[folded]=reverse[folded]
    edge=folded&(d>radius-W/600)
    frame[edge]=[255,251,237]
    return np.clip(frame,0,255).astype(np.uint8)

def compose(previous, current, phase, kind='dissolve'):
    phase=max(0.,min(1.,phase))
    if kind=='page_turn':
        return Image.fromarray(curl(np.asarray(previous.convert('RGB'),dtype=np.float32),np.asarray(current.convert('RGB'),dtype=np.float32),phase))
    return Image.blend(previous.convert('RGB'),current.convert('RGB'),phase)
