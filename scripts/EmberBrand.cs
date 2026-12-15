using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Collections.Generic;
using System.Runtime.InteropServices;
static class EmberBrand {
 public static readonly Color Ink=Color.FromArgb(18,23,38), Accent=Color.FromArgb(255,112,65), Muted=Color.FromArgb(153,166,190);
 static Dictionary<string,string[]> words;
 public static string L(string key,string lang){
  if(words==null){words=new Dictionary<string,string[]>();using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberStrings"))using(var r=new StreamReader(s)){string line;while((line=r.ReadLine())!=null){var p=line.Split('\t');if(p.Length==3)words[p[0]]=new[]{p[1],p[2]};}}}
  string[] value;return words.TryGetValue(key,out value)?value[lang=="ru"?1:0]:key;
 }
 static void Line(Graphics g,Pen p,float x,float y,float x2,float y2){g.DrawLine(p,x,y,x2,y2);}
 static void Rounded(Graphics g,Brush b,RectangleF r,float rad){using(var p=new GraphicsPath()){p.AddArc(r.X,r.Y,rad,rad,180,90);p.AddArc(r.Right-rad,r.Y,rad,rad,270,90);p.AddArc(r.Right-rad,r.Bottom-rad,rad,rad,0,90);p.AddArc(r.X,r.Bottom-rad,rad,rad,90,90);p.CloseFigure();g.FillPath(b,p);}}
 public static Bitmap IconArt(int size){
  var bmp=new Bitmap(size,size);using(var g=Graphics.FromImage(bmp)){g.SmoothingMode=SmoothingMode.AntiAlias;g.ScaleTransform(size/256f,size/256f);
  using(var b=new LinearGradientBrush(new Rectangle(0,0,256,256),Color.FromArgb(39,46,74),Ink,45))Rounded(g,b,new RectangleF(6,6,244,244),55);
  using(var b=new LinearGradientBrush(new Rectangle(35,30,180,200),Color.FromArgb(255,204,103),Accent,90)){
   using(var p=new GraphicsPath()){p.AddBezier(128,24,156,78,220,97,210,153);p.AddBezier(210,153,200,215,133,236,78,203);p.AddBezier(78,203,26,173,45,116,91,74);p.AddBezier(91,74,78,128,126,109,128,24);p.CloseFigure();g.FillPath(b,p);}
  }
  using(var b=new SolidBrush(Ink))g.FillPolygon(b,new[]{new PointF(106,110),new PointF(166,147),new PointF(106,182)});
  }return bmp;
 }
 public static Bitmap Art(int page){
  var bmp=new Bitmap(600,900);using(var g=Graphics.FromImage(bmp)){
   g.SmoothingMode=SmoothingMode.AntiAlias;
   using(var bg=new LinearGradientBrush(new Rectangle(0,0,600,900),Color.FromArgb(31,40,67),Color.FromArgb(13,18,31),65))g.FillRectangle(bg,0,0,600,900);
   using(var pen=new Pen(Color.FromArgb(23,180,195,230),1))for(int x=-900;x<900;x+=45)Line(g,pen,x,0,x+900,900);
   using(var halo=new SolidBrush(Color.FromArgb(27,255,112,65)))g.FillEllipse(halo,40,190,520,520);
   using(var logo=IconArt(160))g.DrawImage(logo,55,55,110,110);
   using(var white=new SolidBrush(Color.FromArgb(238,242,253)))using(var accent=new SolidBrush(Accent))using(var blue=new SolidBrush(Color.FromArgb(112,151,255)))using(var card=new SolidBrush(Color.FromArgb(49,61,91)))using(var pen=new Pen(Color.FromArgb(127,147,190),5)){
    if(page==0){
     Rounded(g,card,new RectangleF(85,245,430,360),32);Rounded(g,blue,new RectangleF(112,270,376,210),24);
     g.FillPolygon(white,new[]{new PointF(270,320),new PointF(352,375),new PointF(270,430)});
     for(int i=0;i<5;i++)Rounded(g,i%2==0?accent:white,new RectangleF(115+i*76,508,65,24),10);
     Rounded(g,accent,new RectangleF(115,550,190,20),10);
    }else if(page==1){
     Rounded(g,card,new RectangleF(165,315,270,270),40);Rounded(g,blue,new RectangleF(205,355,190,190),24);
     for(int i=0;i<5;i++){int d=205+i*40;Line(g,pen,d,315,d,255);Line(g,pen,d,585,d,645);Line(g,pen,165,d+150,105,d+150);Line(g,pen,435,d+150,495,d+150);}
     g.FillPolygon(accent,new[]{new PointF(315,370),new PointF(260,461),new PointF(300,461),new PointF(285,528),new PointF(350,437),new PointF(308,437)});
    }else if(page==2){
     for(int i=0;i<3;i++){Rounded(g,card,new RectangleF(105+i*45,250+i*118,390-i*60,90),22);g.FillEllipse(i==1?blue:accent,126+i*45,270+i*118,48,48);Rounded(g,white,new RectangleF(194+i*45,280+i*118,205-i*45,12),10);Rounded(g,blue,new RectangleF(194+i*45,307+i*118,130-i*25,9),8);}
     using(var p=new Pen(Accent,10)){p.StartCap=LineCap.Round;p.EndCap=LineCap.Round;Line(g,p,300,625,300,695);Line(g,p,270,665,300,695);Line(g,p,330,665,300,695);}
    }else{
     Rounded(g,card,new RectangleF(90,280,420,280),32);Rounded(g,blue,new RectangleF(115,305,370,170),24);
     g.FillEllipse(accent,254,340,92,92);using(var p=new Pen(Color.White,10)){p.StartCap=LineCap.Round;p.EndCap=LineCap.Round;Line(g,p,276,387,295,406);Line(g,p,295,406,326,367);}
     Rounded(g,white,new RectangleF(150,505,300,17),12);Rounded(g,accent,new RectangleF(230,590,140,18),10);
    }
   }
   for(int i=0;i<4;i++)using(var b=new SolidBrush(i==page?Accent:Muted))g.FillEllipse(b,240+i*38,792,13,13);
  }return bmp;
 }
}
class BrandAssets {
 [DllImport("user32.dll")] static extern bool DestroyIcon(IntPtr h);
 static int Main(string[] args){string dir=args[0];Directory.CreateDirectory(dir);for(int i=0;i<4;i++)using(var b=EmberBrand.Art(i))b.Save(Path.Combine(dir,"setup-"+(i+1)+".png"),System.Drawing.Imaging.ImageFormat.Png);
 using(var b=EmberBrand.IconArt(256)){IntPtr h=b.GetHicon();try{using(var icon=(Icon)Icon.FromHandle(h).Clone())using(var f=File.Create(Path.Combine(dir,"ember.ico")))icon.Save(f);}finally{DestroyIcon(h);}}
 return 0;}
}