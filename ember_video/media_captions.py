"""Animated, per-word caption runs with scene and word style overrides."""
import os
import math
import unicodedata
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from bidi.algorithm import get_display
from .config import ROOT

def font_for(text,kind,size,weight='regular'):
    filename=({'sans':'arialbd.ttf','serif':'timesbd.ttf','mono':'consolab.ttf','impact':'impact.ttf'} if weight=='bold' else {'sans':'arial.ttf','serif':'times.ttf','mono':'consola.ttf','impact':'impact.ttf'})[kind]
    if kind=='impact' and any('\u0590'<=c<='\u05ff' for c in text):filename='arialbd.ttf'
    path=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/filename
    if not path.is_file():path=ROOT/'assets/fonts'/('hebrew.ttf' if any('\u0590'<=c<='\u05ff' for c in text) else 'latin.ttf')
    return ImageFont.truetype(str(path),size)

def draw_caption(frame,cue,options,seconds):
    words=cue.get('words') or [dict(text=cue['text'],start=cue['start'],end=cue['end'])]
    layer=Image.new('RGBA',frame.size);draw=ImageDraw.Draw(layer)
    limit=frame.width-2*options['margin']-24
    rows=[[]];width=0
    for word in words:
        custom={k:v for k,v in word.get('caption',{}).items() if v is not None}
        style=custom.get('style',options.get('caption_style','classic'))
        size=custom.get('font_size',options['font_size'])
        active=word['start']<=seconds<word['end']
        age=max(0,seconds-word['start'])
        if style=='pop' and active:size=round(size*(.8+.2*min(1,age/.12)))
        text=get_display(word['text']);kind=custom.get('font',options.get('caption_font','sans'))
        weight=custom.get('weight',options.get('caption_weight','regular'))
        font=font_for(word['text'],kind,size,weight)
        while draw.textlength(text,font=font)>limit and size>12:
            size-=1;font=font_for(word['text'],kind,size,weight)
        length=draw.textlength(text,font=font);gap=max(6,size*.22)
        if rows[-1] and width+length+gap>limit:rows.append([]);width=0
        color=custom.get('color',options.get('caption_color','#FFFFFF'))
        if style=='karaoke' and active:color=options.get('highlight_color','#FFD54F')
        alpha=round(255*min(1,max(0,(seconds-cue['start'])/.2))) if style=='fade' else 255
        dy=-size*.18*abs(math.sin(min(1,age/.35)*math.pi)) if style=='bounce' and active else 0
        dx=size*.06*math.sin(age*65)*max(0,1-age/.4) if style=='shake' and active else 0
        rows[-1].append(dict(text=text,font=font,size=size,width=length,gap=gap,color=color,alpha=alpha,style=style,dx=dx,dy=dy,stroke=custom.get('stroke_width',options.get('caption_stroke_width')),stroke_color=custom.get('stroke_color',options.get('caption_stroke_color','#000000'))))
        width+=length+gap
    rtl=False
    for char in cue['text']:
        direction=unicodedata.bidirectional(char)
        if direction in ('R','AL','L'):rtl=direction!='L';break
    heights=[round(max(run['size'] for run in row)*1.45) for row in rows]
    block=sum(heights)+16
    y={'top':options['margin'],'middle':(frame.height-block)/2,'bottom':frame.height-options['margin']-block}[options['position']]
    y=max(0,y)
    from PIL import ImageColor
    for row,height in zip(rows,heights):
        if rtl:row=list(reversed(row))
        total=sum(run['width']+run['gap'] for run in row)-row[-1]['gap']
        x=(frame.width-total)/2
        if any(run['style'] in ('classic','karaoke','pop','fade') for run in row):
            draw.rounded_rectangle((x-10,y-3,x+total+10,y+height),radius=8,fill=(14,16,24,min(run['alpha'] for run in row)*3//4))
        for run in row:
            color=(*ImageColor.getrgb(run['color']),run['alpha'])
            stroke=run['stroke'] if run['stroke'] is not None else (2 if run['style']=='outline' else 0 if run['style']=='minimal' else 1)
            draw.text((x+run['dx'],y+height-run['size']*1.4+run['dy']),run['text'],font=run['font'],fill=color,stroke_width=stroke,stroke_fill=(*ImageColor.getrgb(run['stroke_color']),run['alpha']))
            x+=run['width']+run['gap']
        y+=height
    return Image.alpha_composite(frame.convert('RGBA'),layer).convert('RGB')
