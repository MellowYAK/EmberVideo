"""Small animated previews from the same renderer used for export."""
import io
from typing import Literal
from PIL import Image,ImageDraw
from fastapi import APIRouter, Query
from fastapi.responses import Response
from .config import t
from .media_options import Style, Font, Weight

router=APIRouter(prefix='/media/previews')

def background(width=320,height=180):
    image=Image.new('RGB',(width,height),(55,69,115));draw=ImageDraw.Draw(image);unit=min(width,height)*2//9
    for x in range(0,width,unit):draw.line((x,0,x,height),fill=(85,99,145))
    for y in range(0,height,unit):draw.line((0,y,width,y),fill=(85,99,145))
    top=height*7//36;draw.ellipse((width//2-unit,top,width//2+unit,top+2*unit),fill=(250,190,75))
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
def caption_preview(style:Style,font:Font='sans',weight:Weight='regular',font_size:int=Query(default=24,ge=20,le=150),stroke_width:int|None=Query(default=None,ge=0,le=16),stroke_color:str=Query(default='#000000',pattern=r'^#[0-9a-fA-F]{6}$'),color:str=Query(default='#FFFFFF',pattern=r'^#[0-9a-fA-F]{6}$'),aspect:Literal['16:9','9:16','1:1']|None=None,resolution:int=Query(default=720,ge=360,le=2160)):
    from .media_captions import draw_caption
    text=t('caption_example');words=text.split()
    cue=dict(text=text,start=0,end=2,words=[dict(text=w,start=i*2/len(words),end=(i+1)*2/len(words)) for i,w in enumerate(words)])
    size=(320,180);margin=16
    if aspect:
        # Real proportions: the export draws the same text on a frame of this resolution.
        size={'16:9':(640,360),'9:16':(360,640),'1:1':(360,360)}[aspect];scale=360/resolution
        font_size=max(8,round(font_size*scale));margin=25
        if stroke_width:stroke_width=max(1,round(stroke_width*scale))
    options=dict(font_size=font_size,margin=margin,position='bottom',caption_style=style,caption_font=font,caption_weight=weight,caption_stroke_width=stroke_width,caption_stroke_color=stroke_color,caption_color=color)
    return gif([draw_caption(background(*size),cue,options,i/10) for i in range(20)])
