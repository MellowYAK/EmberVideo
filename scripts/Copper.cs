using System;
using System.IO;
using System.IO.Compression;
using System.Drawing;
using System.Reflection;

partial class Setup {
 static readonly string[] WizardPanels={"welcome","hardware","components","components","engines","engines","images","music","languages","storage"};
 static readonly string[] CopperSlides="concept script agents narration editing youtube astronaut desert race owl city whale butterfly dance train mountains lighthouse jellyfish projector stairs robotics panther sail glass film headphones tape mixer".Split(' ');
 static readonly string[] CopperFeatureSlides={"screens/music","screens/subtitles"};
 string lastArtwork="";
 int displaySlide=-1;
 static string ComponentArtwork(string id){
  switch(id){
   case "audio":return "engines";
   case "dubbing":return "dubbing";
   case "image":return "images";
   case "video":return "video";
   case "training":return "languages";
   default:return "components";
  }
 }
 void UpdateSlide(){
  if(elapsed==null)return;
  int next=(int)(elapsed.Elapsed.TotalSeconds/8)-1;
  if(next<0||next==displaySlide)return;
  displaySlide=next;int index=next%(CopperSlides.Length+CopperFeatureSlides.Length);
  Picture(index<CopperSlides.Length?"slides/"+CopperSlides[index]:CopperFeatureSlides[index-CopperSlides.Length]);
 }
 void Picture(string name){
  if(!Visible||art==null||art.IsDisposed||lastArtwork==name)return;
  try{
   using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("Copper")){
    if(s==null)throw new InvalidDataException("Copper resource missing");
    using(var z=new ZipArchive(s,ZipArchiveMode.Read)){
     var entry=z.GetEntry(name+".png");
     if(entry==null)throw new InvalidDataException("Artwork missing: "+name);
     using(var f=entry.Open())
     using(var mem=new MemoryStream()){
      f.CopyTo(mem);mem.Position=0;
      using(var image=Image.FromStream(mem,true,true)){
       var replacement=new Bitmap(image);
       var old=art.Image;art.Image=replacement;lastArtwork=name;if(old!=null)old.Dispose();
      }
     }
    }
   }
  }catch(Exception e){
   // Artwork is optional. Never prevent installation because of a resource or GDI+ error.
   StartupTrace("WARNING artwork "+name+": "+e);lastArtwork=name;
   try{var old=art.Image;art.Image=null;art.BackColor=Color.FromArgb(47,35,25);if(old!=null)old.Dispose();}catch(Exception fallback){StartupTrace("WARNING artwork fallback: "+fallback);}
  }
 }
}
