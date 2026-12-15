"""Small animated previews from the same renderer used for export."""
import io
from typing import Literal
from PIL import Image,ImageDraw
from fastapi import APIRouter, Query
from fastapi.responses import Response
from .config import t
from .media_options import Style, Font, Weight

router=APIRouter(prefix='/media/previews')

def background():
    image=Image.new('RGB',(320,180),(55,69,115));draw=ImageDraw.Draw(image)
    for x in range(0,320,40):draw.line((x,0,x,180),fill=(85,99,145))
    for y in range(0,180,40):draw.line((0,y,320,y),fill=(85,99,145))
    draw.ellipse((120,35,200,115),fill=(250,190,75))
    return image

def gif(frames):
    output=io.BytesIO();frames[0].save(output,format='GIF',save_all=True,append_images=frames[1:],duration=100,loop=0)
    return Response(output.getvalue(),media_type='image/gif',headers={'Cache-Control':'private, max-age=3600'})

@router.get('/effect/{effect}')
def effect_preview(effect:Literal['none','zoom_in','zoom_out','pan_left','pan_right','fade']):
    from .media_worker import picture
    source=background()
    return gif([picture(source,source.size,effect,i/19) for i in range(20)])

@router.get('/caption/{style}')
def caption_preview(style:Style,font:Font='sans',weight:Weight='regular',font_size:int=Query(default=24,ge=20,le=150),stroke_width:int|None=Query(default=None,ge=0,le=16),stroke_color:str=Query(default='#000000',pattern=r'^#[0-9a-fA-F]{6}$'),color:str=Query(default='#FFFFFF',pattern=r'^#[0-9a-fA-F]{6}$')):
    from .media_captions import draw_caption
    text=t('caption_example');words=text.split()
    cue=dict(text=text,start=0,end=2,words=[dict(text=w,start=i*2/len(words),end=(i+1)*2/len(words)) for i,w in enumerate(words)])
    options=dict(font_size=font_size,margin=16,position='bottom',caption_style=style,caption_font=font,caption_weight=weight,caption_stroke_width=stroke_width,caption_stroke_color=stroke_color,caption_color=color)
    return gif([draw_caption(background(),cue,options,i/10) for i in range(20)])
