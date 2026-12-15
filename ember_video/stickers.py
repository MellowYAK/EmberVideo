"""Original transparent sticker artwork; no external fonts or media dependencies."""
import math
from PIL import Image,ImageDraw

def draw_sticker(kind,color):
    image=Image.new('RGBA',(256,256));d=ImageDraw.Draw(image)
    ink='#18233A';line=7
    if kind=='money':
        for x,y in [(36,54),(26,70),(16,86)]:
            d.rounded_rectangle((x,y,x+210,y+115),14,fill=color,outline=ink,width=line)
            d.ellipse((x+75,y+20,x+135,y+95),fill='#DFFFF0',outline=ink,width=5)
            d.line((x+20,y+30,x+45,y+30),fill=ink,width=5);d.line((x+165,y+85,x+188,y+85),fill=ink,width=5)
    elif kind=='arrow':
        d.polygon([(20,98),(145,98),(145,50),(238,128),(145,206),(145,158),(20,158)],fill=color,outline=ink,width=line)
    elif kind=='heart':
        pts=[]
        for i in range(120):
            t=i*math.tau/120
            pts.append((128+6*16*math.sin(t)**3,120-6*(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))))
        d.polygon(pts,fill=color,outline=ink,width=line)
    elif kind=='like':
        d.rounded_rectangle((20,110,65,220),8,fill='#65B8FF',outline=ink,width=line)
        d.polygon([(75,210),(75,112),(119,70),(128,23),(157,23),(165,52),(154,101),(225,101),(238,116),(219,212),(201,225),(100,225)],fill=color,outline=ink,width=line)
    elif kind=='star':
        pts=[(128+math.cos(i*math.pi/5-math.pi/2)*(109 if i%2==0 else 49),128+math.sin(i*math.pi/5-math.pi/2)*(109 if i%2==0 else 49)) for i in range(10)]
        d.polygon(pts,fill=color,outline=ink,width=line)
    else:
        d.arc((156,115,249,218),260,115,fill=ink,width=19);d.arc((156,115,249,218),260,115,fill=color,width=10)
        d.ellipse((55,114,191,232),fill=color,outline=ink,width=line)
        d.polygon([(54,88),(54,22),(99,52),(158,52),(204,22),(202,99)],fill=color,outline=ink,width=line)
        d.ellipse((46,47,211,165),fill=color,outline=ink,width=line)
        for x in [93,164]:d.ellipse((x-7,94,x+7,112),fill=ink)
        d.polygon([(119,116),(139,116),(129,129)],fill='#FF819C')
        for yy in [118,133]:
            d.line((42,yy,83,yy+4),fill=ink,width=4);d.line((175,yy+4,218,yy),fill=ink,width=4)
        for x in [70,142]:d.ellipse((x,207,x+44,241),fill=color,outline=ink,width=5)
    return image
