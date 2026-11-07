"""Bounded scene layers shared by preview and final composition."""
import math
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator

class Layer(BaseModel):
    model_config=ConfigDict(extra='forbid')
    hide_subtitles:bool=False
    subtitle_policy:Literal['auto','show','hide']='auto'
    text_role:Literal['auto','main','decorative']='auto'
    sound_mode:Literal['none','auto','custom']='none'
    sound_id:str=Field(default='',pattern=r'^[a-zA-Z0-9_-]{0,180}$')
    sound_gain:float=Field(default=.12,ge=0,le=1,allow_inf_nan=False)
    sound_duration:float=Field(default=.45,gt=0,le=10,allow_inf_nan=False)
    kind:Literal['text','image','ring','lightning','smoke','sparks','flash','wipe','confetti','sticker']='text'
    sticker:Literal['money','arrow','heart','like','star','cat']='money'
    speed:float=Field(default=1,ge=.1,le=4,allow_inf_nan=False)
    intensity:float=Field(default=1,ge=0,le=3,allow_inf_nan=False)
    end_scale:float=Field(default=1,ge=.1,le=3,allow_inf_nan=False)
    text:str=Field(default='',max_length=300)
    image_id:str=Field(default='',pattern=r'^(|[a-f0-9]{32})$')
    start:float=Field(default=0,ge=0,le=600,allow_inf_nan=False)
    end:float=Field(default=5,gt=0,le=600,allow_inf_nan=False)
    x:float=Field(default=.5,ge=0,le=1,allow_inf_nan=False)
    y:float=Field(default=.25,ge=0,le=1,allow_inf_nan=False)
    width:float=Field(default=.7,ge=.05,le=1.5,allow_inf_nan=False)
    rotation:float=Field(default=0,ge=-180,le=180,allow_inf_nan=False)
    opacity:float=Field(default=1,ge=0,le=1,allow_inf_nan=False)
    color:str=Field(default='#FFFFFF',pattern=r'^#[0-9A-Fa-f]{6}$')
    stroke_color:str=Field(default='#000000',pattern=r'^#[0-9A-Fa-f]{6}$')
    font:Literal['sans','serif','mono','impact']='impact'
    font_size:int=Field(default=80,ge=12,le=300)
    stroke_width:int=Field(default=3,ge=0,le=16)
    motion:Literal['none','fade','pop','slide_left','slide_up','pulse','shake','typewriter','word_stack','bounce','spin','blur_in','zoom_out','jump']='pop'
    @model_validator(mode='after')
    def valid(self):
        if self.end<=self.start or (self.kind=='text' and not self.text.strip()) or (self.kind=='image' and not self.image_id):raise ValueError('layer_invalid')
        return self

def draw_layers(frame,layers,seconds,cache=None,words=None):
    from PIL import Image,ImageDraw
    from bidi.algorithm import get_display
    from .media_captions import font_for
    from .media import item
    cache={} if cache is None else cache
    result=frame.convert('RGBA');w,h=result.size
    for raw in layers:
        d=raw.model_dump() if isinstance(raw,Layer) else raw
        if not d['start']<=seconds<d['end']:continue
        age=seconds-d['start'];span=d['end']-d['start'];motion=d['motion']
        speed=d.get('speed',1);strength=d.get('intensity',1)
        if d['kind'] in ('flash','wipe','confetti'):
            from PIL import ImageColor
            import random
            overlay=Image.new('RGBA',(w,h));brush=ImageDraw.Draw(overlay)
            phase=min(1,age/span);rgb=ImageColor.getrgb(d['color'])
            if d['kind']=='flash':
                alpha=round(255*d['opacity']*max(0,1-phase)**2)
                brush.rectangle((0,0,w,h),fill=(*rgb,alpha))
            elif d['kind']=='wipe':
                # A covering panel exits the frame; underlying footage keeps running.
                eased=1-(1-phase)**3
                if d['motion']=='slide_up':brush.rectangle((0,-h*eased,w,h*(1-eased)),fill=(*rgb,round(255*d['opacity'])))
                else:brush.rectangle((-w*eased,0,w*(1-eased),h),fill=(*rgb,round(255*d['opacity'])))
            else:
                rng=random.Random(731)
                colors=[rgb,(255,214,80),(80,220,240),(255,100,160)]
                for i in range(50):
                    vx=rng.uniform(-.7,.7);vy=rng.uniform(-1.4,-.3);size=rng.uniform(.006,.018)*w
                    x=d['x']*w+vx*w*phase*d['intensity'];y=d['y']*h+vy*h*phase+h*phase*phase
                    brush.rectangle((x,y,x+size,y+size*.5),fill=(*colors[i%4],round(255*d['opacity']*(1-phase))))
            result=Image.alpha_composite(result,overlay)
            continue
        key=(str(d),w)
        if d['kind'] in ('smoke','sparks'):key+=(round(age*speed*20),)
        text=d['text']
        stack_words=None
        if motion=='word_stack' and d['kind']=='text':
            import re
            tokens=text.split();norm=lambda s:re.sub(r'[^\w]','',s).casefold()
            aligned=words or [];match=None
            for offset in range(max(0,len(aligned)-len(tokens)+1)):
                candidate=aligned[offset:offset+len(tokens)]
                if [norm(v['text']) for v in candidate]==[norm(v) for v in tokens] and d['start']<=candidate[0]['start']<d['end']:
                    match=candidate;break
            count=sum(v['start']<=seconds for v in match) if match else min(len(tokens),int(age/span*len(tokens))+1)
            if not count:continue
            stack_words=tokens[:count];key+=(count,)
        if motion=='typewriter' and d['kind']=='text':
            text=text[:max(1,math.ceil(len(text)*min(1,age*speed/max(.2,span*.7))))];key+=(text,)
        if key not in cache:
            if d['kind']=='image':
                with Image.open(item('assets',d['image_id'])/'image.png') as src:tile=src.convert('RGBA')
                tile.thumbnail((max(1,round(w*d['width'])),h*2))
            elif d['kind']=='sticker':
                from .stickers import draw_sticker
                tile=draw_sticker(d.get('sticker','money'),d['color'])
                side=max(8,round(w*d['width']));tile=tile.resize((side,side),Image.Resampling.LANCZOS)
            elif stack_words:
                tile=Image.new('RGBA',(max(1,round(w*d['width'])),h*2));draw=ImageDraw.Draw(tile);top=0
                for i,word in enumerate(stack_words):
                    size=max(8,round(d['font_size']*w/720*(1+(i%3)*.3)))
                    font=font_for(word,d['font'],size,'bold');word=get_display(word);stroke=round(d['stroke_width']*w/720)
                    while draw.textbbox((0,0),word,font=font,stroke_width=stroke)[2]>tile.width-8 and size>8:
                        size-=1;font=font_for(word,d['font'],size,'bold')
                    box=draw.textbbox((0,0),word,font=font,stroke_width=stroke)
                    draw.text(((tile.width-(box[2]-box[0]))/2-box[0],top-box[1]),word,font=font,fill=d['color'],stroke_width=stroke,stroke_fill=d['stroke_color'])
                    top+=box[3]-box[1]+max(2,size//12)
                tile=tile.crop((0,0,tile.width,min(tile.height,max(1,math.ceil(top)))))
            elif d['kind']=='text':
                size=max(8,round(d['font_size']*w/720));stroke=round(d['stroke_width']*w/720)
                font=font_for(text,d['font'],size,'bold');display='\n'.join(get_display(line) for line in text.split('\n'))
                measure=ImageDraw.Draw(Image.new('RGBA',(1,1)))
                box=measure.multiline_textbbox((0,0),display,font=font,stroke_width=stroke,align='center')
                tile=Image.new('RGBA',(max(1,math.ceil(box[2]-box[0]+8)),max(1,math.ceil(box[3]-box[1]+8))))
                ImageDraw.Draw(tile).multiline_text((4-box[0],4-box[1]),display,font=font,fill=d['color'],stroke_width=stroke,stroke_fill=d['stroke_color'],align='center')
                tile.thumbnail((max(1,round(w*d['width'])),h*2))
            elif d['kind'] in ('smoke','sparks'):
                import random
                from PIL import ImageFilter,ImageColor
                side=max(24,round(w*d['width']));tile=Image.new('RGBA',(side,side));draw=ImageDraw.Draw(tile)
                rng=random.Random(41);rgb=ImageColor.getrgb(d['color']);phase=age*speed
                for i in range(24):
                    seed=rng.random();angle=rng.random()*math.tau
                    if d['kind']=='smoke':
                        life=(phase*.22+seed)%1;radius=side*(.06+.15*life)*strength
                        cx=side*(.5+math.sin(angle+phase*.4)*.25);cy=side*(.95-life*.85)
                        draw.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill=(*rgb,round(45*math.sin(life*math.pi))))
                    else:
                        life=(phase*.7+seed)%1;distance=side*.45*life*strength
                        cx=side/2+math.cos(angle)*distance;cy=side/2+math.sin(angle)*distance+side*.2*life*life
                        draw.line((cx,cy,cx-math.cos(angle)*side*.04,cy-math.sin(angle)*side*.04),fill=(*rgb,round(255*(1-life))),width=max(1,side//90))
                if d['kind']=='smoke':tile=tile.filter(ImageFilter.GaussianBlur(max(1,side*.035)))
            else:
                side=max(24,round(w*d['width']));tile=Image.new('RGBA',(side,side));draw=ImageDraw.Draw(tile)
                if d['kind']=='ring':draw.ellipse((side*.1,side*.1,side*.9,side*.9),outline=d['color'],width=max(2,side//25))
                else:
                    pts=[(.6,.05),(.23,.55),(.47,.55),(.35,.95),(.8,.37),(.55,.37)]
                    draw.polygon([(int(x*side),int(y*side)) for x,y in pts],fill=d['color'])
            if len(cache)>128:cache.clear()
            cache[key]=tile
        tile=cache[key];scale=1;alpha=d['opacity'];x=d['x']*w;y=d['y']*h
        enter=min(1,age*speed/.35);exit=min(1,(span-age)*speed/.25)
        if motion=='fade':alpha*=min(enter,exit)
        if motion=='pop':scale=.3+.7*(1-(1-enter)**3);alpha*=enter
        if motion=='slide_left':x+=(1-enter)*w
        if motion=='slide_up':y+=(1-enter)*h
        if motion=='pulse':scale=1+.08*strength*math.sin(age*speed*math.tau*2)
        if motion=='shake':x+=w*.012*strength*math.sin(age*speed*65);y+=h*.006*strength*math.cos(age*speed*53)
        if motion=='jump':y-=h*.12*strength*abs(math.sin(age*speed*math.pi*2))
        if motion=='bounce':scale=max(.05,1-math.exp(-7*enter)*math.cos(enter*11));alpha*=enter
        if motion=='zoom_out':scale=1+1.5*(1-enter)**3;alpha*=enter
        if motion=='spin':
            scale=.3+.7*enter;alpha*=enter
            tile=tile.rotate(180*(1-enter)**2,resample=Image.Resampling.BICUBIC,expand=True)
        if motion=='blur_in':
            from PIL import ImageFilter
            tile=tile.filter(ImageFilter.GaussianBlur(w*.025*(1-enter)));alpha*=enter
        scale*=1+(d.get('end_scale',1)-1)*age/span
        if scale!=1:tile=tile.resize((max(1,round(tile.width*scale)),max(1,round(tile.height*scale))),Image.Resampling.LANCZOS)
        if d['rotation']:tile=tile.rotate(d['rotation'],resample=Image.Resampling.BICUBIC,expand=True)
        if alpha<1:tile=tile.copy();tile.putalpha(tile.getchannel('A').point(lambda p:round(p*alpha)))
        result.alpha_composite(tile,(round(x-tile.width/2),round(y-tile.height/2)))
    return result.convert('RGB')


class SubtitleWindow(BaseModel):
    model_config=ConfigDict(extra='forbid')
    start:float=Field(ge=0,le=600,allow_inf_nan=False)
    end:float=Field(gt=0,le=600,allow_inf_nan=False)
    @model_validator(mode='after')
    def valid(self):
        if self.end<=self.start:
            from .config import t
            raise ValueError(t('invalid'))
        return self


def main_text(layer):
    if layer.get('kind')!='text' or not layer.get('text','').strip():return False
    role=layer.get('text_role','auto')
    return role=='main' or (role=='auto' and layer.get('font_size',80)>=40 and layer.get('width',.7)>=.25)


def subtitles_hidden(scene,seconds):
    if any(w['start']<=seconds<w['end'] for w in scene.get('subtitle_hidden_ranges',[])):return True
    for layer in scene.get('layers',[]):
        if layer.get('opacity',1)<=0 or not layer['start']<=seconds<layer['end']:continue
        policy=layer.get('subtitle_policy','auto')
        if policy=='show':continue
        if policy=='hide' or layer.get('hide_subtitles',False):return True
        if scene.get('subtitle_mode','smart')=='smart' and main_text(layer):return True
    return False


AUTO_ENTRY_SOUND='impact_impactGeneric_light_000_10dde2f5'

def layer_sounds(scenes,existing=()):
    from .sounds import source
    result=[]
    for scene in scenes:
        for layer in scene.get('layers',[]):
            layer=dict(layer,start=layer['start']-scene.get('region_offset',0),end=layer['end']-scene.get('region_offset',0))
            mode=layer.get('sound_mode','none')
            if mode=='none' or layer.get('opacity',1)<=0 or layer['start']<0 or layer['start']>=scene['duration']:continue
            if mode=='auto' and (not main_text(layer) or layer.get('motion','none')=='none'):continue
            start=scene['start']+layer['start']
            if mode=='auto' and any(abs(c['start']-start)<.6 for c in [*existing,*result]):continue
            ident=AUTO_ENTRY_SOUND if mode=='auto' else layer.get('sound_id','')
            source(ident)
            remaining=(scene.get('region_duration') or scene['duration'])-scene.get('region_offset',0)-layer['start']
            result.append(dict(sound_id=ident,start=start,gain=layer.get('sound_gain',.12),duration=min(layer.get('sound_duration',.45),remaining),loop=False))
    return result
