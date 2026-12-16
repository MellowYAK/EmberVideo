using System;
using System.IO;
using System.IO.Compression;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
using System.Collections.Generic;
using System.Linq;
partial class Setup {
 string[] panels={"welcome","hardware","components","engines","languages","music","dubbing","subtitles","images","video","storage"};
 string[] slides="concept script agents narration editing youtube astronaut desert race owl city whale butterfly dance train mountains lighthouse jellyfish projector stairs robotics panther sail glass film headphones tape mixer".Split(' ');
 HashSet<string> extras=new HashSet<string>{"chatterbox","espeech","qwen","cosyvoice","enhance","he","asr","music","captions"};
 int slide=-1;
 string restored="";
 void RestorePlan(){
  try{
   string dir=Destination();
   if(restored==dir)return;
   restored=dir;
   string path=Path.Combine(dir,".tools","setup","copper-plan.txt");
   if(!File.Exists(path))return;
   string[] lines=File.ReadAllLines(path);
   if(lines.Length!=3||!new[]{"cuda","amd","intel","generic","cpu"}.Contains(lines[0]))return;
   compute=lines[0];manualCompute=true;
   chosen=new HashSet<string>(lines[1].Split(',').Intersect(new[]{"audio","image","video","dubbing"}));
   extras=new HashSet<string>(lines[2].Split(',').Intersect(new[]{"chatterbox","espeech","qwen","enhance","cosyvoice","he","captions","music","asr"}));
  }catch(IOException){}catch(UnauthorizedAccessException){}
 }

 void Picture(string name){
  using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("Copper"))
  using(var z=new ZipArchive(s,ZipArchiveMode.Read))
  using(var f=z.GetEntry(name+".png").Open())
  using(var mem=new MemoryStream()){
    f.CopyTo(mem);mem.Position=0;
    using(var image=Image.FromStream(mem)){var old=art.Image;art.Image=new Bitmap(image);if(old!=null)old.Dispose();}
  }
 }
 string Flags(){
  var flags=new HashSet<string>(extras);
  if(!chosen.Contains("audio"))flags.RemoveWhere(x=>x!="music"&&x!="captions");
  if(chosen.Contains("dubbing"))flags.Add("asr");
  if(flags.Contains("cosyvoice")||flags.Contains("enhance"))flags.Add("espeech");
  return String.Join(",",flags.OrderBy(x=>x).ToArray());
 }
 string Plan(){return Components()+"|"+Flags();}
 double Estimate(){
  double gb=2;
  string[] parts=Components().Split(',');
  if(parts.Any(x=>x=="audio"||x=="dubbing"||x=="video"))gb+=compute=="cuda"?9:4;
  foreach(string id in parts.Concat(Flags().Split(',')))gb+=Cost(id);
  return gb;
 }
 double Cost(string id){
  switch(id){case "video":return 24;case "image":return 8;case "qwen":return 5;case "dubbing":return 3;case "chatterbox":case "cosyvoice":return 3;case "enhance":case "espeech":return 1;case "he":return .4;case "asr":return .5;case "music":return .002;default:return 0;}
 }
 string Space(){
  try{return L("estimate")+" ≈ "+Estimate().ToString("0.0")+" GiB    /    "+L("available")+" "+(new DriveInfo(Path.GetPathRoot(Path.GetFullPath(folder))).AvailableFreeSpace/1073741824d).ToString("0.0")+" GiB";}catch{return L("local_destination_required");}
 }
 void Options(){
  var total=new Label{Width=490,Height=32,ForeColor=Color.FromArgb(255,178,84),Text=Space()};
  content.Controls.Add(total);
  string[][] rows={null,null,new[]{"audio","dubbing","image","video"},new[]{"chatterbox","espeech","qwen","cosyvoice","enhance"},new[]{"he","asr"},new[]{"music"},new[]{"dubbing","asr"},new[]{"captions"},new[]{"image"},new[]{"video"}};
  int top=34;
  foreach(string key in rows[page]){
   string id=key;
   var set=new[]{"audio","dubbing","image","video"}.Contains(id)?chosen:extras;
   bool disabled=(id=="image"&&compute=="cpu")||(id=="video"&&compute!="cuda");
   bool forced=(id=="espeech"&&(extras.Contains("cosyvoice")||extras.Contains("enhance")))||(id=="asr"&&chosen.Contains("dubbing"));
   bool available=!disabled&&(page!=3&&id!="he"&&id!="asr"||chosen.Contains("audio")||forced);
   string label=id=="music"?L("music_option"):L(set==chosen?"component_"+id:id);
   var check=new CheckBox{Left=4,Top=top,Width=482,Height=42,BackColor=Color.FromArgb(41,38,33),Padding=new Padding(10,0,0,0),FlatStyle=FlatStyle.Flat,Text=label+(Cost(id)>0?"   ≈ "+Cost(id)+" GiB":"")+(disabled?"  ·  "+L("unsupported_component"):""),Checked=available&&(forced||set.Contains(id)),Enabled=available&&!forced};
   check.CheckedChanged+=delegate{
    if(check.Checked)set.Add(id);else set.Remove(id);
    if(id=="audio"&&!check.Checked)extras.Remove("asr");
    total.Text=Space();
    if(id=="cosyvoice"||id=="enhance"||id=="dubbing")BeginInvoke(new Action(DrawPage));
   };
   content.Controls.Add(check);top+=45;
  }
  if(page==2){
   var core=new Button{Text=L("core"),Width=170,Top=top,Height=36,FlatStyle=FlatStyle.Flat};
   core.Click+=delegate{chosen.Clear();extras.Clear();DrawPage();};content.Controls.Add(core);
  }
 }
 void Export(string dir){
  using(var d=new SaveFileDialog{FileName="Ember-diagnostics.zip",Filter="ZIP|*.zip"}){
   if(d.ShowDialog()!=DialogResult.OK)return;
   try{using(var fs=File.Create(d.FileName))using(var zip=new ZipArchive(fs,ZipArchiveMode.Create)){
    foreach(string name in "installer-live.log current-operation.json install-events.jsonl online-install.json pip-detail.log hardware-inventory.json attempt-options.json compute.json setup-stages.log setup-finish.json".Split(' ')){
     string file=Path.Combine(dir,".tools","setup",name);if(!File.Exists(file))continue;
     using(var output=new StreamWriter(zip.CreateEntry(name).Open()))
     foreach(string line in File.ReadLines(file)){
      string clean=line.Replace(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),"%USERPROFILE%");
      output.WriteLine(System.Text.RegularExpressions.Regex.IsMatch(clean,@"(?i)token|authorization|password|secret|api.key|://[^/ ]+@")?"[redacted]":clean);
     }
    }
    using(var w=new StreamWriter(zip.CreateEntry("environment.txt").Open()))w.WriteLine(Environment.OSVersion+" / "+Environment.Version+" / "+ReleaseVersion()+" / "+Plan());
   }}catch(Exception e){body.Text=e.Message;}
  }
 }
 const string revision="c556d1568ee8db4da0ba7e95663af49ecbfff7bb";
 void Git(string cwd,string args){
  var pi=new ProcessStartInfo("git.exe",args){UseShellExecute=false,WorkingDirectory=cwd,CreateNoWindow=true};
  pi.EnvironmentVariables["GIT_TERMINAL_PROMPT"]="0";
  using(var p=Process.Start(pi)){
   while(!p.WaitForExit(500)){if(stopRequested){p.Kill();throw new OperationCanceledException();}}
   if(p.ExitCode!=0)throw new IOException(L("git_access"));
  }
 }
 void BaseFiles(string dir){
  if(Assembly.GetExecutingAssembly().GetManifestResourceInfo("OnlineOnly")==null)return;
  string tmp=Path.Combine(Path.GetTempPath(),"Ember-"+Guid.NewGuid().ToString("N"));
  Directory.CreateDirectory(tmp);
  try{
   string repo=Path.Combine(tmp,"repo");
   Git(tmp,"clone --no-checkout --single-branch --branch rc11-distribution https://github.com/MellowYAK/EmberVideo.git repo");
   Git(repo,"archive --format=zip -o ../source.zip "+revision);
   using(var zip=ZipFile.OpenRead(Path.Combine(tmp,"source.zip"))){
    foreach(var e in zip.Entries){
     if(stopRequested)throw new OperationCanceledException();
     if(e.Name.Length==0||e.FullName.StartsWith(".tools/")||e.FullName.StartsWith(".venv/")||e.FullName==".env")continue;
     string file=Path.GetFullPath(Path.Combine(dir,e.FullName));
     if(!file.StartsWith(dir+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
     Directory.CreateDirectory(Path.GetDirectoryName(file));
     string temp=file+".ember-update";
     try{e.ExtractToFile(temp,true);if(File.Exists(file))File.Replace(temp,file,null);else File.Move(temp,file);}finally{if(File.Exists(temp))File.Delete(temp);}
    }
   }
  }finally{try{Directory.Delete(tmp,true);}catch(IOException){}}
 }
}
