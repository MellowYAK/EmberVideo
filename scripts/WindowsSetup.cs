using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;
partial class Setup:Form {
 int page=0;string lang="en";string folder=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);string compute="cpu";bool manualCompute=false,detected=false,packageOnly=false; System.Collections.Generic.Dictionary<string,string> inventory=new System.Collections.Generic.Dictionary<string,string>();bool full=true,busy=false; System.Collections.Generic.HashSet<string> chosen=new System.Collections.Generic.HashSet<string>(new[]{"audio","dubbing","training"});int result=0;
 System.Collections.Generic.HashSet<string> models=new System.Collections.Generic.HashSet<string>(new[]{"chatterbox","espeech","qwen","cosyvoice","enhance","he-pronunciation","whisper","hebrew-turbo","hebrew-full"});
 System.Collections.Generic.HashSet<string> packs=new System.Collections.Generic.HashSet<string>(new[]{"music","sounds","voices-en","voices-he","voices-ru"});
 bool optionalGit=true,verbosePip=false;
 string resourceMode="standard",attemptLog="";bool ownFiles;
 int itemDone=0,itemTotal=0,itemFailed=0;
 string itemPhase="",downloadProgress="",categoryProgress="",transferProgress="",installProgress="",scanProgress="",failedComponents="";
 const int LastPage=9;
 ProgressBar progress; Label stageLabel, elapsedLabel; RichTextBox liveLog; System.Windows.Forms.Timer activityTimer; System.Diagnostics.Stopwatch elapsed; string currentStage; string lastOperation="",failureReason=""; volatile bool stopRequested; long lastActivity; string installDir; Button stopButton; PictureBox art;Panel content;ComboBox languages;Button back,next,cancel;Label heading,body,step;TextBox path;
 static string ReleaseVersion(){using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberVersion"))using(var reader=new StreamReader(stream))return reader.ReadToEnd().Trim();}
 string L(string key){return EmberBrand.L(key,lang);}
 static readonly object startupGate=new object();
 static string startupLogPath="";
 static int startupFailureShown;
 static string StartupLog(){
  if(startupLogPath.Length!=0)return startupLogPath;
  foreach(string root in new[]{Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),Path.GetTempPath()}){
   try{
    if(String.IsNullOrEmpty(root))continue;
    string dir=Path.Combine(root,"EmberVideo","Logs");
    Directory.CreateDirectory(dir);
    string file=Path.Combine(dir,"setup-startup.log");
    using(var probe=new FileStream(file,FileMode.Append,FileAccess.Write,FileShare.ReadWrite)){}
    startupLogPath=file;return file;
   }catch{}
  }
  return "";
 }
 static bool traceEnabled;
 static readonly System.Text.StringBuilder startupBuffer=new System.Text.StringBuilder();
 static void StartupTrace(string message){
  lock(startupGate){
   try{
    startupBuffer.AppendLine(DateTime.Now.ToString("o")+" PID="+Process.GetCurrentProcess().Id+" "+message);
    if(!traceEnabled&&!message.StartsWith("FATAL"))return;
    string file=StartupLog();
    if(file.Length!=0){File.AppendAllText(file,startupBuffer.ToString(),new System.Text.UTF8Encoding(false));startupBuffer.Clear();}
   }catch{}
  }
 }
 static string StartupText(string key,string fallback){
  try{return EmberBrand.L(key,System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?"ru":"en");}
  catch{return fallback;}
 }
 static void StartupFailure(Exception error){
  StartupTrace("FATAL "+error);
  if(System.Threading.Interlocked.Exchange(ref startupFailureShown,1)!=0)return;
  try{
   string file=StartupLog();
   MessageBox.Show(StartupText("startup_failed","Setup could not open / Не удалось открыть установщик")+
    Environment.NewLine+error.GetType().Name+": "+error.Message+
    Environment.NewLine+Environment.NewLine+StartupText("startup_log","Startup log / Журнал запуска:")+" "+(file.Length==0?StartupText("startup_log_unavailable","Unavailable / Недоступен"):file),
    "Ember Video Setup",MessageBoxButtons.OK,MessageBoxIcon.Error);
  }catch{}
 }
 [STAThread] static int Main(string[] args){
  StartupTrace("SETUP_START "+Environment.OSVersion+" CLR="+Environment.Version+" exe="+Application.ExecutablePath);
  AppDomain.CurrentDomain.UnhandledException+=delegate(object sender,UnhandledExceptionEventArgs e){
   var error=e.ExceptionObject as Exception;if(error!=null)StartupFailure(error);else StartupTrace("FATAL "+e.ExceptionObject);
  };
  try{
   Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
   Application.ThreadException+=delegate(object sender,System.Threading.ThreadExceptionEventArgs e){
    StartupFailure(e.Exception);Application.ExitThread();
   };
   Application.EnableVisualStyles();
   Application.SetCompatibleTextRenderingDefault(false);
   StartupTrace("CREATE_WINDOW version="+ReleaseVersion());
   string updateDir=null,installDir=null,withModels=null;bool own=false,closeAtEnd=false;
   for(int i=0;i<args.Length;i++){
    if(args[i]=="--update-dir"&&i+1<args.Length)updateDir=args[++i];
    else if(args[i]=="--install-dir"&&i+1<args.Length)installDir=args[++i];
    else if(args[i]=="--models"&&i+1<args.Length)withModels=args[++i];
    else if(args[i]=="--own-files")own=true;
    else if(args[i]=="--close")closeAtEnd=true;
   }
   using(var f=new Setup(updateDir)){
    if(installDir!=null){f.closeAtEnd=closeAtEnd;f.Unattended(installDir,withModels,own);}
    Application.Run(f);
    StartupTrace("SETUP_EXIT result="+f.result);
    return startupFailureShown==0?f.result:1;
   }
  }catch(Exception e){StartupFailure(e);return 1;}
 }

 bool unattended=false,closeAtEnd=false;
 // Command line: --install-dir <folder> [--models <list|none>] [--own-files] [--close]. Asks nothing. The last window stays open with the result unless --close is given.
 void EndUnattended(string message){
  result=1;if(!closeAtEnd)MessageBox.Show(message,"Ember Video",MessageBoxButtons.OK,MessageBoxIcon.Warning);Close();
 }
 void Unattended(string target,string only,bool own){
  if(!LocalDestination(target))throw new IOException(L("local_destination_required"));
  unattended=true;folder=Path.GetFullPath(target);if(path!=null)path.Text=folder;
  Shown+=delegate{
   LoadExistingChoices();DetectHardware();
   var wait=new System.Windows.Forms.Timer{Interval=500};int ticks=0;
   wait.Tick+=delegate{
    if(!detected&&++ticks<240)return;
    wait.Stop();wait.Dispose();
    if(!detected){EndUnattended(L("failed"));return;}
    if(only!=null){
     models.Clear();foreach(string id in only.Split(','))if(Array.IndexOf(catalog[1].Split(','),id)>=0)models.Add(id);
     SyncVisualFeatures();
    }
    ownFiles=own;Install();
   };
   wait.Start();
  };
 }
 Setup(string updateDir){
  if(!String.IsNullOrWhiteSpace(updateDir)){
    if(!Path.IsPathRooted(updateDir))throw new IOException("Existing installation directory is required");
    folder=Path.GetFullPath(updateDir);
    if(!ApplicationPresent(folder))throw new IOException("Update requires the existing Ember Video application directory: "+folder);
   }else{
    string installed=ShortcutInstall();
    if(installed!=null)folder=installed;
    else{
     string common=Path.Combine(Path.GetPathRoot(Environment.SystemDirectory),"EmberVideo");
     if(Directory.Exists(common))folder=common;
    }
   }
  Text="Ember Video • Setup";Size=new Size(940,650);MinimumSize=new Size(940,650);MaximumSize=new Size(940,650);StartPosition=FormStartPosition.CenterScreen;FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;BackColor=Color.White;Font=new Font("Segoe UI",10);try{Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);}catch(Exception e){StartupTrace("WARNING icon: "+e);}
  art=new PictureBox{Dock=DockStyle.Left,Width=325,SizeMode=PictureBoxSizeMode.Zoom,BackColor=Color.FromArgb(47,35,25)};Controls.Add(art);
  var right=new Panel{Dock=DockStyle.Fill,Padding=new Padding(32,20,32,20)};Controls.Add(right);right.BringToFront();
  languages=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=135,Left=405,Top=15};languages.Items.AddRange(new object[]{"English","Русский"});languages.SelectedIndex=System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?1:0;lang=languages.SelectedIndex==1?"ru":"en";right.Controls.Add(languages);
  step=new Label{Left=30,Top=26,Width=320,Height=25,ForeColor=Color.FromArgb(102,112,130)};right.Controls.Add(step);
  heading=new Label{Left=30,Top=75,Width=525,Height=85,Font=new Font("Segoe UI",25,FontStyle.Bold),ForeColor=EmberBrand.Ink};right.Controls.Add(heading);
  body=new Label{Left=32,Top=165,Width=515,Height=130,ForeColor=Color.FromArgb(68,79,99),Font=new Font("Segoe UI",11)};right.Controls.Add(body);
  content=new Panel{Left=30,Top=295,Width=525,Height=220};right.Controls.Add(content);
  back=new Button{Left=30,Top=535,Width=110,Height=42,FlatStyle=FlatStyle.Flat};next=new Button{Left=390,Top=535,Width=150,Height=42,FlatStyle=FlatStyle.Flat,BackColor=EmberBrand.Ink,ForeColor=Color.White};cancel=new Button{Left=260,Top=535,Width=120,Height=42,FlatStyle=FlatStyle.Flat};
  right.Controls.AddRange(new Control[]{back,next,cancel});back.Click+=delegate{SavePage();page--;DrawPage();};next.Click+=delegate{SavePage();if(page==0){
    if(!ValidateFolder())return;
    try{string target=Destination();if(focused)folder=target;}
    catch(Exception e){MessageBox.Show(e.Message,"Ember Video",MessageBoxButtons.OK,MessageBoxIcon.Warning);return;}
    if(!focused){LoadExistingChoices();if(!detected)DetectHardware();}
   }
   if(page==1&&!focused&&!detected)return;
   if(page==LastPage&&focused&&chosen.Count+models.Count+packs.Count+extras.Count==0){Close();return;}
   if(page<LastPage){page++;DrawPage();}else Install();};cancel.Click+=delegate{Close();};languages.SelectedIndexChanged+=delegate{SavePage();lang=languages.SelectedIndex==1?"ru":"en";DrawPage();};FormClosing+=delegate(object sender,FormClosingEventArgs e){if(busy){e.Cancel=true;RequestStop();}};DrawPage();StartupTrace("WINDOW_CREATED");Shown+=delegate{StartupTrace("WINDOW_SHOWN");BeginInvoke(new Action(delegate{Picture("screens/"+WizardPanels[page]);}));};
 }
 string Found(string key){string v;return inventory.TryGetValue(key,out v)?v:"";}
 string Dependency(string key){return Found(key).Length>0?L("reuse")+" "+Found(key):L("will_install");}
 async void DetectHardware(){
  var found=await Task.Run(()=>{
   var values=new System.Collections.Generic.Dictionary<string,string>();
   try{
    string code;using(var st=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberPreflight"))using(var rd=new StreamReader(st)){code=rd.ReadToEnd();}
    code+="\nWrite-EmberInventoryLines\n";
    string encoded=Convert.ToBase64String(System.Text.Encoding.Unicode.GetBytes(code));
    var info=new ProcessStartInfo("powershell.exe","-NoProfile -NonInteractive -EncodedCommand "+encoded){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true};
    using(var p=Process.Start(info)){
     var output=p.StandardOutput.ReadToEndAsync();var errors=p.StandardError.ReadToEndAsync();
     if(!p.WaitForExit(45000)){StartupTrace("PREFLIGHT_TIMEOUT");try{p.Kill();}catch{}return values;}
     StartupTrace("PREFLIGHT_EXIT code="+p.ExitCode+" stderr="+errors.GetAwaiter().GetResult());
     if(p.ExitCode!=0)return values;
     foreach(string line in output.GetAwaiter().GetResult().Split('\n')){
      int n=line.IndexOf('=');if(n<1)continue;
      try{values[line.Substring(0,n)]=System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(line.Substring(n+1).Trim()));}catch(FormatException){}
     }
    }
   }catch{}
   values["card_mb"]=LargestNvidiaCard().ToString();
   return values;
  });
  if(IsDisposed||busy||focused)return;
  inventory=found;detected=true;
  if(!manualCompute||!SupportedProfile(compute))compute=SupportedProfile(Found("profile"))?Found("profile"):"cpu";
  SavePage();DrawPage();
 }
 // Memory of the largest NVIDIA card in MB. 0 means unknown.
 static int LargestNvidiaCard(){
  string windows=Environment.GetFolderPath(Environment.SpecialFolder.Windows),programs=Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
  foreach(string exe in new[]{Path.Combine(windows,"System32","nvidia-smi.exe"),Path.Combine(programs,"NVIDIA Corporation","NVSMI","nvidia-smi.exe")}){
   if(!File.Exists(exe))continue;
   try{
    using(var p=Process.Start(new ProcessStartInfo(exe,"--query-gpu=memory.total --format=csv,noheader,nounits"){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true})){
     var output=p.StandardOutput.ReadToEndAsync();
     if(!p.WaitForExit(8000)){try{p.Kill();}catch{}return 0;}
     int best=0,mb;foreach(string line in output.GetAwaiter().GetResult().Split('\n'))if(Int32.TryParse(line.Trim(),out mb))best=Math.Max(best,mb);
     return best;
    }
   }catch{}
  }
  return 0;
 }
 bool VirtualMachine(){return detected&&Found("virtual_machine")=="true";}
 bool LimitedMemory(){
  double ram;
  return Double.TryParse(Found("ram").Replace(',','.'),System.Globalization.NumberStyles.Float,
     System.Globalization.CultureInfo.InvariantCulture,out ram)&&ram>0&&ram<8;
 }
 bool SupportedProfile(string id){return id=="cpu"||(detected&&(Array.IndexOf(Found("available").Split(','),id)>=0||(packageOnly&&VirtualMachine())));}
 string Components(){var list=new System.Collections.Generic.List<string>(chosen);if(!focused)list.RemoveAll(x=>((x=="video"||x=="training")&&compute!="cuda")||(x=="image"&&compute=="cpu"));list.Sort();return list.Count==0?"core":String.Join(",",list.ToArray());}
 bool ApplicationPresent(string dir){
    return File.Exists(Path.Combine(dir,"VERSION"))&&File.Exists(Path.Combine(dir,"Setup.ps1"))&&File.Exists(Path.Combine(dir,"ember_video","manage.py"));
   }
   string ShortcutInstall(){
    foreach(string location in new[]{Environment.GetFolderPath(Environment.SpecialFolder.Desktop),Environment.GetFolderPath(Environment.SpecialFolder.Programs)}){
     object shell=null,shortcut=null;
     try{
      string link=Path.Combine(location,"Start Ember Video.lnk");if(!File.Exists(link))continue;
      Type type=Type.GetTypeFromProgID("WScript.Shell");if(type==null)continue;
      shell=Activator.CreateInstance(type);
      shortcut=type.InvokeMember("CreateShortcut",BindingFlags.InvokeMethod,null,shell,new object[]{link});
      string target=Convert.ToString(shortcut.GetType().InvokeMember("TargetPath",BindingFlags.GetProperty,null,shortcut,null));
      if(!String.Equals(Path.GetFileName(target),"EmberTray.exe",StringComparison.OrdinalIgnoreCase))continue;
      string dir=Path.GetDirectoryName(target);
      if(LocalDestination(dir)&&ApplicationPresent(dir)&&File.Exists(target))return dir;
     }catch{}finally{
      if(shortcut!=null&&System.Runtime.InteropServices.Marshal.IsComObject(shortcut))System.Runtime.InteropServices.Marshal.ReleaseComObject(shortcut);
      if(shell!=null&&System.Runtime.InteropServices.Marshal.IsComObject(shell))System.Runtime.InteropServices.Marshal.ReleaseComObject(shell);
     }
    }
    return null;
   }
   bool Existing(string dir){return File.Exists(Path.Combine(dir,".tools","setup","installed-items.json"))||File.Exists(Path.Combine(dir,".tools","setup","attempt-options.json"))||File.Exists(Path.Combine(dir,".tools","setup","repair-target"))||(File.Exists(Path.Combine(dir,"VERSION"))&&File.Exists(Path.Combine(dir,"Setup.ps1"))&&File.Exists(Path.Combine(dir,"ember_video","manage.py")))||(Path.GetFileName(dir).StartsWith("EmberVideo-",StringComparison.OrdinalIgnoreCase)&&File.Exists(Path.Combine(dir,".tools","setup","installer-live.log")));}
 bool LocalDestination(string value){
  try{
   if(String.IsNullOrWhiteSpace(value)||!Path.IsPathRooted(value))return false;
   string root=Path.GetPathRoot(Path.GetFullPath(value));
   return !String.IsNullOrEmpty(root)&&!root.StartsWith(@"\\",StringComparison.Ordinal)&&new DriveInfo(root).DriveType==DriveType.Fixed;
  }catch{return false;}
 }
 bool ValidateFolder(){
  if(LocalDestination(folder))return true;
  MessageBox.Show(L("local_destination_required"),"Ember Video",MessageBoxButtons.OK,MessageBoxIcon.Warning);
  return false;
 }
 string Destination(){
  if(!LocalDestination(folder))throw new IOException(L("local_destination_required"));
  string p=Path.GetFullPath(folder);
  if(ApplicationPresent(p))return p;
   string exact=Path.Combine(p,"EmberVideo-"+ReleaseVersion());
   if(Directory.Exists(p)){
    var installed=new System.Collections.Generic.List<string>();
    foreach(string d in Directory.GetDirectories(p,"EmberVideo-*"))if(ApplicationPresent(d))installed.Add(d);
    if(installed.Count==1)return installed[0];
    if(installed.Count>1)throw new IOException(L("multiple_installations"));
   }
   if(focused)throw new IOException(L("repair_existing_required"));
   if(Existing(p)){
    if(File.Exists(Path.Combine(p,".tools","setup","repair-target")))throw new IOException(L("repair_existing_required"));
    return p;
   }
   if(Existing(exact)){
    if(File.Exists(Path.Combine(exact,".tools","setup","repair-target")))throw new IOException(L("repair_existing_required"));
    return exact;
   }
   if(Directory.Exists(p)){
    string found=null;
    foreach(string d in Directory.GetDirectories(p,"EmberVideo-*"))if(Existing(d)&&!File.Exists(Path.Combine(d,".tools","setup","repair-target"))){
     if(found!=null)throw new IOException(L("multiple_installations"));found=d;
    }
    if(found!=null)return found;
   }
   return exact;
 }
 string Receipt(string dir,string stage,string marker){
  if(!Existing(dir))return L("will_install");
  if(!File.Exists(Path.Combine(dir,marker))&&!Directory.Exists(Path.Combine(dir,marker)))return L("repair_needed");
  try{string receipt=File.ReadAllText(Path.Combine(dir,".tools","setup","online-install.json"));
   var m=System.Text.RegularExpressions.Regex.Match(receipt,"\\\"completed\\\"\\s*:\\s*\\[([^\\]]*)\\]");
   return m.Success&&m.Groups[1].Value.Contains("\""+stage+"\"")?L("previous_complete"):L("repair_needed");
  }catch{return L("repair_needed");}
 }
 string choicesFolder="";
 string OptionsValue(string json,string key){
  var match=System.Text.RegularExpressions.Regex.Match(json,"\\\""+key+"\\\"\\s*:\\s*\\\"([a-z0-9,-]+)\\\"",System.Text.RegularExpressions.RegexOptions.IgnoreCase);
  return match.Success?match.Groups[1].Value.ToLowerInvariant():"";
 }
 static readonly string[] catalog={"audio,dubbing,image,video,training","chatterbox,espeech,qwen,cosyvoice,enhance,he-pronunciation,whisper,hebrew-turbo,hebrew-full,zimage,ltx,qwen-image,wan-video","music,sounds,voices-en,voices-he,voices-ru"};
 // A new installation starts with these. Image and video engines are optional and start unticked.
 static readonly string[] newInstall={"audio,dubbing,training","chatterbox,espeech,qwen,cosyvoice,enhance,he-pronunciation,whisper,hebrew-turbo,hebrew-full","music,sounds,voices-en,voices-he,voices-ru"};
 static readonly string[] imageModels={"zimage","qwen-image"},videoModels={"ltx","wan-video"};
 static bool IsVisual(string id){return id=="image"||id=="video"||Array.IndexOf(imageModels,id)>=0||Array.IndexOf(videoModels,id)>=0;}
 static string VisualMarker(string id){return id=="zimage"?@".tools\t2i\installed.json":id=="ltx"?@".tools\i2v\installed.json":@".tools\visual\visual-"+id+".json";}
 static bool VisualInstalled(string dir,string id){
  if(id=="image")return Array.Exists(imageModels,x=>VisualInstalled(dir,x));
  if(id=="video")return Array.Exists(videoModels,x=>VisualInstalled(dir,x));
  return File.Exists(Path.Combine(dir,VisualMarker(id)));
 }
 // One tick is enough: the feature follows its models.
 void SyncVisualFeatures(){
  if(models.Overlaps(imageModels))chosen.Add("image");else chosen.Remove("image");
  if(models.Overlaps(videoModels))chosen.Add("video");else chosen.Remove("video");
 }
 void LoadExistingChoices(){
  string dest=CurrentDestination();
  if(String.Equals(dest,choicesFolder,StringComparison.OrdinalIgnoreCase))return;
  choicesFolder=dest;
  string json="";
  try{
   string previous=Path.Combine(dest,".tools","setup","attempt-options.json");
   if(File.Exists(previous)&&new FileInfo(previous).Length<65536)json=File.ReadAllText(previous);
  }catch(IOException){}catch(UnauthorizedAccessException){}
  string[] keys={"components","models","packs"};
  string[] defaults=catalog;
  var sets=new[]{chosen,models,packs};
  for(int i=0;i<keys.Length;i++){
   string value=OptionsValue(json,keys[i]);
   sets[i].Clear();
   foreach(string id in defaults[i].Split(',')){
    bool on=Array.IndexOf(value.Split(','),id)>=0;
    // "all" was saved before the largest models existed. Without a saved choice, what is installed stays ticked.
    if(value=="all")on=id!="qwen-image"&&id!="wan-video";
    else if(value=="")on=Array.IndexOf(newInstall[i].Split(','),id)>=0||IsVisual(id)&&VisualInstalled(dest,id);
    if(on)sets[i].Add(id);
   }
  }
  optionalGit=OptionsValue(json,"tools")!="required";
  ownFiles=OptionsValue(json,"model_files")=="own";
  // The first page owns the explicit mode.
 }
 void SavePage(){if(page==0&&path!=null)folder=path.Text.Trim();}
 string Models(){var list=new System.Collections.Generic.List<string>(models);list.Sort();return list.Count==0?"none":String.Join(",",list.ToArray());}
 string Packs(){var list=new System.Collections.Generic.List<string>(packs);list.Sort();return list.Count==0?"none":String.Join(",",list.ToArray());}
 bool OwnFiles(){return ownFiles&&!focused;}
 bool HasFeature(string id){return Array.IndexOf(Components().Split(','),id)>=0;}
 bool GitRequired(){return HasFeature("audio")&&(models.Contains("cosyvoice")||models.Contains("enhance"))||HasFeature("video")&&models.Contains("ltx");}
 string CurrentDestination(){try{return Destination();}catch{return folder;}}
 bool Reusable(string dir,string stage,string marker){return Receipt(dir,stage,marker)==L("previous_complete");}
 void Row(int i,string label,string status,bool selected,bool enabled,Action<bool> change){
  var ck=new CheckBox{Top=5+i*52,Width=485,Height=25,Text=label,Checked=selected,Enabled=enabled};
  ck.CheckedChanged+=delegate{change(ck.Checked);};content.Controls.Add(ck);
  content.Controls.Add(new Label{Left=24,Top=30+i*52,Width=465,Height=23,Text=status,ForeColor=Color.FromArgb(90,100,118)});
 }
 bool focused=false;
 string failures="";
 System.Collections.Generic.HashSet<string> extras=new System.Collections.Generic.HashSet<string>();
 bool application {get{return !focused||extras.Contains("core")||extras.Contains("mcp");}}
 bool SupportFile(string path){
  if(path=="scripts/setup_pip_progress.py")return chosen.Count>0||models.Overlaps(new[]{"ltx","whisper","hebrew-turbo","hebrew-full","cosyvoice","qwen","enhance","chatterbox","espeech"})||extras.Contains("media")||packs.Overlaps(new[]{"voices-ru","voices-he","voices-en"});
  if(path=="requirements.txt")return extras.Contains("media");
  if(path=="requirements-windows/sounds.json")return packs.Contains("sounds");
   if(path=="requirements-windows/snapshot-models.json")return models.Overlaps(new[]{"chatterbox","whisper"})||chosen.Contains("dubbing");
  if(path=="assets/local_voices/manifest.json")return packs.Overlaps(new[]{"voices-ru","voices-he","voices-en"});
  if(path=="scripts/setup_media_packs.py")return packs.Contains("music");
  var required=new System.Collections.Generic.HashSet<string>(Required());
  if(path=="requirements-windows/voice.txt"||path=="ember_video/requirements-video.txt")return required.Contains("shared-audio");
  if(path=="requirements-windows/espeech.txt")return required.Contains("espeech-runtime")||models.Contains("espeech");
  if(path=="scripts/install_hebrew_asr.py"||path=="ember_video/transcription.py")return models.Overlaps(new[]{"hebrew-turbo","hebrew-full"});
  if(path=="scripts/install_dubbing.py"||path=="requirements-windows/dubbing.txt")return chosen.Contains("dubbing");
  if(path=="requirements-windows/text-image-manifest.json"||path=="requirements-windows/vulkan-image-manifest.json")return required.Contains("zimage")||models.Contains("zimage");
  if(path=="ember_video/install_image_video.py"||path=="ember_video/image_video_models.json"||path=="requirements-windows/i2v.txt")return required.Contains("ltx")||models.Contains("ltx");
  if(path=="ember_video/visual_download.py"||path=="ember_video/visual_models.json")return models.Overlaps(new[]{"qwen-image","wan-video"});
  foreach(string model in models)if(path=="requirements-windows/"+model+".txt"||path=="ember_video/install_"+model+".py")return true;
  return false;
 }
 string[] Required(){
  var items=new System.Collections.Generic.HashSet<string>(extras);
  if(extras.Contains("mcp"))items.Add("core");
  if(application||chosen.Count+models.Count+packs.Count>0)items.Add("python");
  if(items.Contains("media"))items.Add("python");
  if(application||items.Contains("media")||chosen.Count+models.Count>0||packs.Overlaps(new[]{"voices-he","voices-ru","voices-en"}))items.Add("vc");
  if(chosen.Contains("dubbing"))items.Add("whisper");
  if(chosen.Contains("video")&&!models.Overlaps(videoModels))items.Add("ltx");
  if(chosen.Contains("image")&&!models.Overlaps(imageModels))items.Add("zimage");
  if(chosen.Overlaps(new[]{"audio","dubbing","training"})||items.Contains("ltx")||models.Overlaps(new[]{"chatterbox","espeech","cosyvoice","enhance","qwen","whisper","hebrew-full","hebrew-turbo","ltx"}))items.Add("shared-audio");
  if(models.Overlaps(new[]{"cosyvoice","enhance"}))items.Add("espeech-runtime");
  if(items.Contains("espeech-runtime")||items.Contains("ltx")||models.Contains("ltx"))items.Add("git");
  var result=new string[items.Count];items.CopyTo(result);return result;
 }
 string RepairHint(string id){
  var markers=new System.Collections.Generic.Dictionary<string,string>{
   {"core",".venv/Scripts/python.exe"},
   {"mcp",".tools/services/mcp-client.json"},
   {"media",".venv/Scripts/yt-dlp.exe"},
   {"audio",".tools/voice/venv/Scripts/python.exe"},
   {"dubbing",".tools/voice/dubbing-venv/Scripts/python.exe"},
   {"image",".tools/t2i/installed.json"},
   {"zimage",".tools/t2i/installed.json"},
   {"video",".tools/i2v/installed.json"},
   {"ltx",".tools/i2v/installed.json"},
    {"qwen-image",".tools/visual/visual-qwen-image.json"},
    {"wan-video",".tools/visual/visual-wan-video.json"},
   {"chatterbox",".tools/voice/models/hub/models--ResembleAI--chatterbox/snapshots"},
   {"espeech",".tools/voice/models/ESpeech-TTS-1_RL-V2"},
   {"qwen",".tools/voice/models/Qwen3-TTS-12Hz-1.7B-Base"},
   {"cosyvoice",".tools/voice/models/Fun-CosyVoice3-0.5B-2512"},
   {"enhance",".tools/voice/models/resemble-enhance/enhancer_stage2"},
   {"he-pronunciation",".tools/voice/models/phonikud-1.0.int8.onnx"},
   {"whisper",".tools/voice/models/whisper"},
   {"hebrew-turbo",".tools/voice/models/ivrit-large-v3-turbo"},
   {"hebrew-full",".tools/voice/models/ivrit-large-v3"},
   {"music",".tools/ember-video/media/music"},
   {"sounds","assets/audio"}
  };
  string relative;if(!markers.TryGetValue(id,out relative))return L("repair_inspect");
  string target=Path.Combine(CurrentDestination(),relative);
  return File.Exists(target)||Directory.Exists(target)?L("repair_present"):L("repair_needed");
 }
 void Pick(int i,string id,string label,System.Collections.Generic.HashSet<string> set){
  string status=RepairHint(id);
  Row(i,label,status,set.Contains(id),true,delegate(bool value){if(value)set.Add(id);else set.Remove(id);});
 }
 void ModelRow(int i,string id,string stage,string marker,bool allowed,bool required=false){
  if(focused){Pick(i,id,L("model_"+id),models);return;}
  string dir=CurrentDestination();bool installed=Reusable(dir,stage,marker);
  Row(i,L("model_"+id),!allowed?L("unsupported_component"):installed?L("previous_complete"):required?L("required"):Receipt(dir,stage,marker),allowed&&(models.Contains(id)||required),allowed&&!required,delegate(bool value){if(value)models.Add(id);else models.Remove(id);});
 }
 // id, smallest card in MB that can run it, card in MB for full speed, download in bytes.
 class VisualEngine {public string Id,Stage;public int Smallest,Comfortable;public long Bytes;}
 static readonly VisualEngine[] visualEngines={
  new VisualEngine{Id="zimage",Stage="image",Smallest=7100,Comfortable=8000,Bytes=8300000000},
  new VisualEngine{Id="qwen-image",Stage="visual-qwen-image",Smallest=15300,Comfortable=24000,Bytes=25530000000},
  new VisualEngine{Id="ltx",Stage="video",Smallest=7900,Comfortable=8000,Bytes=25400000000},
  new VisualEngine{Id="wan-video",Stage="visual-wan-video",Smallest=22000,Comfortable=24000,Bytes=33790000000}};
 static string Gigabytes(double bytes){return (bytes/1e9).ToString("0.#",System.Globalization.CultureInfo.InvariantCulture);}
 void VisualPage(){
  Color quiet=Color.FromArgb(90,100,118),alert=Color.FromArgb(166,60,10);string dir=CurrentDestination();int top=0,card;
  Int32.TryParse(Found("card_mb"),out card);
  var space=new Label{Width=485,Height=42};
  Action refresh=delegate{
   SyncVisualFeatures();long need=0;
   foreach(var engine in visualEngines)if(models.Contains(engine.Id)&&!VisualInstalled(dir,engine.Id))need+=engine.Bytes;
   long free=0;try{free=new DriveInfo(Path.GetPathRoot(Path.GetFullPath(dir))).AvailableFreeSpace;}catch(ArgumentException){}catch(IOException){}catch(UnauthorizedAccessException){}
   // Archives are unpacked beside the download, and Windows needs room to work.
   bool tight=need>0&&free<need+10000000000;
   space.Text=need==0?"":String.Format(L(tight?"visual_space_short":"visual_space"),Gigabytes(need),Gigabytes(free));space.ForeColor=tight?alert:quiet;
  };
  foreach(var item in visualEngines){
   var engine=item;
   if(engine.Id=="zimage"||engine.Id=="ltx"){
    content.Controls.Add(new Label{Top=top,Width=485,Height=26,Text=L(engine.Id=="ltx"?"visual_video_heading":"visual_image_heading"),Font=new Font("Segoe UI",11,FontStyle.Bold),ForeColor=EmberBrand.Ink});
    content.Controls.Add(new Label{Top=top+26,Width=485,Height=42,Text=L("visual_optional"),ForeColor=quiet});top+=70;
   }
   bool done=VisualInstalled(dir,engine.Id);
   bool small=compute=="cuda"&&card>0&&card<engine.Smallest;
   bool runs=focused||(engine.Id=="zimage"?compute!="cpu":compute=="cuda")&&!small;
   string status=focused?RepairHint(engine.Id):done?Receipt(dir,engine.Stage,VisualMarker(engine.Id)):small?String.Format(L("visual_too_small"),(card/1024.0).ToString("0.#"),((engine.Smallest+999)/1000).ToString()):!runs?L(engine.Id=="zimage"?"visual_needs_card":"visual_needs_nvidia"):compute=="cuda"&&card>0&&card<engine.Comfortable?String.Format(L("visual_slow_card"),(card/1024.0).ToString("0.#")):"";
   var tick=new CheckBox{Top=top,Width=485,Height=25,Text=L("model_"+engine.Id),Checked=runs&&models.Contains(engine.Id),Enabled=runs};
   tick.CheckedChanged+=delegate{if(tick.Checked)models.Add(engine.Id);else models.Remove(engine.Id);refresh();};content.Controls.Add(tick);
   var about=new Label{Left=22,Top=top+26,Width=463,AutoSize=true,MaximumSize=new Size(463,0),Text=L("visual_about_"+engine.Id),ForeColor=quiet};content.Controls.Add(about);top=about.Bottom+4;
   if(status.Length>0){var line=new Label{Left=22,Top=top,AutoSize=true,MaximumSize=new Size(463,0),Text=status,ForeColor=done||focused?quiet:alert};content.Controls.Add(line);top=line.Bottom+4;}
   top+=10;
  }
  space.Top=top;content.Controls.Add(space);refresh();
 }
 void DrawPage(){
  if(page<0||page>LastPage)return;
  Picture("screens/"+WizardPanels[page]);step.Text="EMBER VIDEO  "+ReleaseVersion()+"  /  "+(page+1).ToString("00")+" — "+(LastPage+1).ToString("00");
  string[] keys={"welcome","hardware","tools","components","engines","other_models","visual_engines","media_packs","voice_packs","finish"};
  heading.Text=L(keys[page]);body.Text=L(keys[page]+"_body");back.Text=L("back");back.Enabled=page>0;next.UseVisualStyleBackColor=false;next.BackColor=Color.FromArgb(186,73,12);next.ForeColor=Color.White;next.FlatAppearance.BorderSize=0;next.FlatAppearance.MouseOverBackColor=Color.FromArgb(210,89,19);next.Text=L(page==LastPage?"install":"next");next.Enabled=page!=1||detected;cancel.Text=L("cancel");
  content.Top=page>=1?244:295;content.Height=page>=1?274:220;body.Height=page>=1?72:130;content.AutoScroll=page>=1;
  while(content.Controls.Count>0)content.Controls[0].Dispose();content.AutoScrollPosition=Point.Empty;path=null;
  if(page==0){content.Controls.Add(new Label{Text=L("path"),Top=8,Width=510});path=new TextBox{Left=0,Top=38,Width=370,Text=folder};content.Controls.Add(path);var b=new Button{Text=L("browse"),Left=380,Top=35,Width=130,Height=32};b.Click+=delegate{using(var f=new FolderBrowserDialog()){f.SelectedPath=folder;if(f.ShowDialog()==DialogResult.OK)path.Text=f.SelectedPath;}};content.Controls.Add(b);
   string[] modes={"standard","low","repair"};
   foreach(string mode in modes){
    string value=mode;
    var option=new RadioButton{Top=80+Array.IndexOf(modes,mode)*40,Width=500,Text=value=="repair"?L("resource_repair"):L("resource_"+value),Checked=resourceMode==value};
    option.CheckedChanged+=delegate{
     if(!option.Checked)return;
     resourceMode=value;
     if(focused!=(value=="repair")){
      focused=value=="repair";choicesFolder="";chosen.Clear();models.Clear();packs.Clear();extras.Clear();packageOnly=false;optionalGit=false;
     }
    };
    content.Controls.Add(option);
   }
  }
  if(focused&&page>0){
   next.Enabled=true;
   body.Text=L("resource_repair_body");
   if(page==1){
    heading.Text=L("core");Pick(0,"core",L("core"),extras);Pick(1,"mcp",L("component_mcp"),extras);
    var all=new Button{Top=125,Width=230,Height=40,Text=L("repair_all")};
    var clear=new Button{Left=240,Top=125,Width=230,Height=40,Text=L("repair_clear")};
    all.Click+=delegate{
     string here=CurrentDestination();
     foreach(string id in catalog[0].Split(','))if(!IsVisual(id)||VisualInstalled(here,id))chosen.Add(id);
     foreach(string id in catalog[1].Split(','))if(!IsVisual(id)||VisualInstalled(here,id))models.Add(id);
     packs.UnionWith(catalog[2].Split(','));
     extras.UnionWith(new[]{"core","mcp","python","vc","git","media"});DrawPage();
    };
    clear.Click+=delegate{chosen.Clear();models.Clear();packs.Clear();extras.Clear();DrawPage();};
    content.Controls.Add(all);content.Controls.Add(clear);return;
   }
   if(page==2){
    Pick(0,"python","Python 3.12 x64",extras);Pick(1,"vc","Microsoft Visual C++ Runtime",extras);
    Pick(2,"git","Git for Windows",extras);Pick(3,"media","FFmpeg / yt-dlp",extras);return;
   }
   if(page==LastPage){
    if(chosen.Count+models.Count+packs.Count+extras.Count==0){next.Text=L("close");body.Text=L("repair_empty");}
    content.Controls.Add(new TextBox{ReadOnly=true,Multiline=true,ScrollBars=ScrollBars.Vertical,Width=510,Height=230,
     Text=CurrentDestination()+"\r\n"+L("tools")+": "+String.Join(", ",extras)+"\r\n"+L("components")+": "+String.Join(", ",chosen)+"\r\n"+L("engines")+": "+Models()+"\r\n"+L("media_packs")+": "+Packs()+"\r\n"+L("required")+": "+String.Join(", ",Array.FindAll(Required(),x=>!extras.Contains(x)&&!models.Contains(x)))});return;
   }
  }
  if(page==1){
   var summary=new TextBox{Left=0,Top=0,Width=510,Height=78,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,Text=!detected?L("detecting"):(Found("gpu").Length==0?L("unknown_gpu"):Found("gpu"))+"\r\n"+L("recommended_profile")+": "+(Found("profile").Length>0?Found("profile").ToUpperInvariant():"CPU")};
   content.Controls.Add(summary);
   string[] ids={"cuda","amd","intel","generic","cpu"};string[] labels={"nvidia","amd","intel","generic","cpu"};
   for(int i=0;i<ids.Length;i++){string value=ids[i];bool supported=SupportedProfile(value);var b=new RadioButton{Text=L(labels[i])+(supported?"":" — "+L("not_detected")),Left=3+(i%2)*255,Top=85+(i/2)*34,Width=250,Checked=compute==value,Enabled=detected&&supported};b.CheckedChanged+=delegate{if(b.Checked&&SupportedProfile(value)){compute=value;manualCompute=true;}};content.Controls.Add(b);}
   content.Controls.Add(new Label{Left=3,Top=190,Width=510,Height=25,Text=L("driver_unchanged")});
   if(VirtualMachine()){
    var test=new CheckBox{Left=3,Top=217,Width=500,Height=24,Text=L("vm_package_test"),Checked=packageOnly};
    test.CheckedChanged+=delegate{packageOnly=test.Checked;if(!SupportedProfile(compute))compute=SupportedProfile(Found("profile"))?Found("profile"):"cpu";manualCompute=packageOnly;DrawPage();};content.Controls.Add(test);
    content.Controls.Add(new Label{Left=22,Top=241,Width=480,Height=46,Text=L("vm_package_test_body"),ForeColor=Color.FromArgb(150,85,20)});
   }
  }
  if(page==2){
   Row(0,"Python 3.12 x64",Dependency("python")+" • "+L("required"),Found("python").Length==0,false,delegate{});
   Row(1,"Microsoft Visual C++ Runtime",Dependency("vc")+" • "+L("required"),Found("vc").Length==0,false,delegate{});
   Row(2,"Git for Windows",Dependency("git")+(GitRequired()?" • "+L("required"):""),Found("git").Length==0&&(optionalGit||GitRequired()),Found("git").Length==0&&!GitRequired(),delegate(bool value){optionalGit=value;});
   Row(3,"FFmpeg / yt-dlp",L("bundled_tools"),true,false,delegate{});
   var modeGroup=new Panel{Top=211,Width=510,Height=162};
   var standard=new RadioButton{Top=2,Width=500,Text=L("resource_standard"),Checked=resourceMode=="standard"};
   var low=new RadioButton{Top=72,Width=500,Text=L("resource_low"),Checked=resourceMode=="low"};
   standard.CheckedChanged+=delegate{if(standard.Checked)resourceMode="standard";};
   low.CheckedChanged+=delegate{if(low.Checked)resourceMode="low";};
   modeGroup.Controls.AddRange(new Control[]{standard,
    new Label{Left=22,Top=27,Width=474,Height=42,Text=L("resource_standard_body")},
    low,new Label{Left=22,Top=97,Width=474,Height=42,Text=L("resource_low_body")},
    new Label{Left=22,Top=140,Width=474,Height=22,Text=VirtualMachine()?L("resource_vm_recommendation"):LimitedMemory()?L("resource_memory_recommendation"):""}});
   content.Controls.Add(modeGroup);
   var detail=new CheckBox{Top=379,Width=500,Text=L("resource_verbose_pip"),Checked=verbosePip};
   detail.CheckedChanged+=delegate{verbosePip=detail.Checked;};
   content.Controls.Add(detail);
  }
  if(page==3){
   string dir=focused?"":CurrentDestination();if(!focused)content.Controls.Add(new Label{Top=0,Width=520,Height=25,Text=L("core")+" — "+Receipt(dir,"core",@".tools\setup\online-install.json")});
   string[] ids={"audio","dubbing","training"};
   string[] stages={"voice-engines","dubbing","training"};
   string[] markers={@".tools\voice\venv\Scripts\python.exe",@".tools\voice\dubbing-venv\Scripts\python.exe",@".tools\voice\training"};
   for(int i=0;i<ids.Length;i++){string id=ids[i];if(focused){Pick(i,id,L("component_"+id),chosen);continue;}bool supported=id!="training"||compute=="cuda";bool old=Reusable(dir,stages[i],markers[i]);
    var ck=new CheckBox{Top=28+i*50,Width=485,Height=24,Text=L("component_"+id),Checked=supported&&chosen.Contains(id),Enabled=supported};ck.CheckedChanged+=delegate{if(ck.Checked)chosen.Add(id);else chosen.Remove(id);};content.Controls.Add(ck);
    content.Controls.Add(new Label{Left=22,Top=52+i*50,Width=470,Height=24,Text=supported?Receipt(dir,stages[i],markers[i]):L("unsupported_component"),ForeColor=Color.FromArgb(90,100,118)});
   }
  }
  if(page==4){
   bool voice=HasFeature("audio")||HasFeature("training");
   ModelRow(0,"chatterbox","model-chatterbox",@".tools\voice\models\hub\models--ResembleAI--chatterbox\snapshots",voice);
   ModelRow(1,"espeech","voice-espeech",@".tools\voice\models\ESpeech-TTS-1_RL-V2",voice);
   ModelRow(2,"qwen","voice-qwen",@".tools\voice\models\Qwen3-TTS-12Hz-1.7B-Base",voice);
   ModelRow(3,"cosyvoice","voice-cosyvoice",@".tools\voice\models\Fun-CosyVoice3-0.5B-2512",voice);
   ModelRow(4,"enhance","voice-enhance",@".tools\voice\models\resemble-enhance\enhancer_stage2",voice);
   ModelRow(5,"he-pronunciation","model-he-pronunciation",@".tools\voice\models\phonikud-1.0.int8.onnx",voice,voice&&models.Contains("chatterbox"));
   if(!focused){
    foreach(Control c in content.Controls)c.Top+=92;
    var own=new CheckBox{Top=0,Width=490,Height=24,Text=L("own_files"),Checked=ownFiles};
    own.CheckedChanged+=delegate{ownFiles=own.Checked;};
    content.Controls.Add(own);
    content.Controls.Add(new Label{Left=22,Top=25,Width=465,Height=64,Text=L("own_files_body"),ForeColor=Color.FromArgb(90,100,118)});
   }
  }
  if(page==5){
   ModelRow(0,"whisper","model-whisper",@".tools\voice\models\whisper",true,HasFeature("dubbing"));
   ModelRow(1,"hebrew-turbo","model-hebrew-turbo",@".tools\voice\models\ivrit-large-v3-turbo\installation.json",HasFeature("dubbing"));
   ModelRow(2,"hebrew-full","model-hebrew-full",@".tools\voice\models\ivrit-large-v3\installation.json",HasFeature("dubbing"));
  }
  if(page==6)VisualPage();
  if(page==7){
   bool musicReady=!focused&&Reusable(CurrentDestination(),"pack-music",@".tools\ember-video\media\music");
   Row(0,L("pack_music"),musicReady?L("previous_complete"):L("music_details"),packs.Contains("music"),true,delegate(bool value){if(value)packs.Add("music");else packs.Remove("music");});
   bool soundsReady=!focused&&Reusable(CurrentDestination(),"pack-sounds",@"assets\audio");
   Row(1,L("pack_sounds"),soundsReady?L("previous_complete"):L("sounds_details"),packs.Contains("sounds"),true,delegate(bool value){if(value)packs.Add("sounds");else packs.Remove("sounds");});
  }
  if(page==8){
   string[] ids={"voices-en","voices-ru","voices-he"};
   string[][] expected={new[]{"joe.mp3","kathleen.mp3","vctk_p225.wav","vctk_p226.wav","vctk_p227.wav","vctk_p228.wav","vctk_p229.wav","vctk_p232.wav"},new[]{"denis.mp3","dmitri.mp3","fleurs_ru_ru_male.wav","fleurs_ru_ru_female.wav"},new[]{"fleurs_he_il_male.wav","fleurs_he_il_female.wav"}};
   for(int i=0;i<ids.Length;i++){string id=ids[i];bool ready=!focused;if(!focused)foreach(string file in expected[i])if(!File.Exists(Path.Combine(CurrentDestination(),"assets","local_voices",file)))ready=false;
    Row(i,L("pack_"+id),ready?L("previous_complete"):L("public_voice_details"),packs.Contains(id),true,delegate(bool value){if(value)packs.Add(id);else packs.Remove(id);});}
   content.Controls.Add(new Label{Top=164,Width=500,Height=60,Text=L("private_voices_excluded"),ForeColor=Color.FromArgb(90,100,118)});
  }
  if(page==LastPage){
   string target=CurrentDestination();if(Existing(target))Picture("screens/repair");
   content.Controls.Add(new TextBox{ReadOnly=true,Multiline=true,ScrollBars=ScrollBars.Vertical,Width=510,Height=176,Text=target+"\r\n"+compute.ToUpperInvariant()+(packageOnly?" — "+L("vm_package_test"):"")+"\r\n"+L("components")+": "+Components()+"\r\n"+L("engines")+": "+Models()+(OwnFiles()?" — "+L("own_files_summary"):"")+"\r\n"+L("media_packs")+": "+Packs()+"\r\n"+L(resourceMode=="low"?"resource_low":"resource_standard")+"\r\n"+L("driver_unchanged")});
   bool sidecar=File.Exists(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"EmberVideo-PrivateBridge.json"));
   bool existingRelay=File.Exists(Path.Combine(target,".tools","services","host.json"));
   bool localConfig=File.Exists(Path.Combine(target,"EmberVideo-PrivateBridge.json"));
   content.Controls.Add(new CheckBox{Top=179,Width=490,Height=30,Text=L("component_mcp"),AutoCheck=false,Checked=true,TabStop=false});
   content.Controls.Add(new Label{Top=211,Left=19,Width=477,Height=57,Text=L("mcp_included")+"\r\n"+L(sidecar||localConfig?"bridge_available":existingRelay?"bridge_existing":"bridge_optional")});
  }
 }
 void OnUI(Action action){
  if(IsDisposed||Disposing)return;
  if(InvokeRequired){try{BeginInvoke(action);}catch(InvalidOperationException){}}
  else action();
 }
 void SetStage(string key){OnUI(delegate{currentStage=key.StartsWith("stage_voice_ref_")?L("stage_public_voice")+" "+key.Substring("stage_voice_ref_".Length):L(key);stageLabel.Text=currentStage;if(key=="stage_dependencies"||key=="stage_inventory"||key=="stage_prepare"){itemPhase="";itemTotal=0;progress.Style=ProgressBarStyle.Marquee;}scanProgress="";downloadProgress="";transferProgress="";installProgress="";categoryProgress="";lastOperation="";});}
 void RequestStop(){
  if(!busy||stopRequested)return;
  if(MessageBox.Show(L("confirm_stop_install"),"Ember Video",MessageBoxButtons.YesNo,MessageBoxIcon.None)!=DialogResult.Yes)return;
  stopRequested=true;
  if(stopButton!=null)stopButton.Enabled=false;
  if(installDir!=null){try{string d=Path.Combine(installDir,".tools","setup");Directory.CreateDirectory(d);File.WriteAllText(Path.Combine(d,"cancel.request"),DateTime.UtcNow.ToString("o"));}catch(Exception e){AddLog(e.Message);}}
  body.Text=L("stopping_install");
 }
 void AddLog(string line){
  if(String.IsNullOrWhiteSpace(line))return;
  string clean=line.Replace("\a","").TrimEnd('\r','\n');
  string marker=clean.Trim();
  if(!marker.StartsWith("EMBER_WAIT:"))System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);
  if(marker.StartsWith("EMBER_STAGE:")){SetStage(marker.Substring(12).Trim());return;}
  if(marker.StartsWith("===")&&marker.EndsWith("===")){
   string key=marker.Trim('=',' ').Replace('-','_');
   SetStage("stage_"+key);
  }
  OnUI(delegate{
   if(marker.StartsWith("EMBER_OPERATION:"))lastOperation=marker.Substring(16).Trim();
   if(marker.StartsWith("EMBER_FAILURE:"))failures+=marker.Substring(14).Trim()+"  ";
   if(marker.StartsWith("EMBER_DIAG:")){failureReason=marker.Substring(11).Trim();}
   if(marker.StartsWith("PROVISIONING_RESULT ")){
    int n=marker.IndexOf(" failed=",StringComparison.Ordinal);
    if(n>=0)failedComponents=marker.Substring(n+8).Trim();
   }
   if(marker.StartsWith("EMBER_SCAN:")){
    string[] scan=marker.Substring(11).Trim().Split('|');long files,bytes;
    if(scan.Length==3&&Int64.TryParse(scan[1],out files)&&Int64.TryParse(scan[2],out bytes)){
     lastOperation=L("verifying_component")+" "+scan[0];
     scanProgress=L("verified_files")+": "+files+" · "+(bytes/1048576d).ToString("0.0")+" MiB";
    }
   }
   if(marker.StartsWith("EMBER_COUNT:")){
    string[] fields=marker.Substring(12).Trim().Split('|');int d,t,f;
    if(fields.Length==4&&Int32.TryParse(fields[1],out d)&&Int32.TryParse(fields[2],out t)&&Int32.TryParse(fields[3],out f)&&t>0){
     itemPhase=fields[0];itemDone=d;itemTotal=t;itemFailed=f;
     progress.Style=ProgressBarStyle.Continuous;progress.Value=Math.Max(0,Math.Min(100,(d+f)*100/t));
    }
   }
   if(marker.StartsWith("EMBER_CATEGORY:")){
    string[] fields=marker.Substring(15).Trim().Split('|');int d,t,f;
    if(fields.Length==4&&Int32.TryParse(fields[1],out d)&&Int32.TryParse(fields[2],out t)&&Int32.TryParse(fields[3],out f))categoryProgress=L("category_"+fields[0])+": "+d+"/"+t+" · "+L("remaining")+" "+Math.Max(0,t-d-f)+(f>0?" · "+L("failed_items")+" "+f:"");
   }
   if(marker.StartsWith("EMBER_TRANSFER:")||marker.StartsWith("EMBER_INSTALL_BATCH:")){
    bool download=marker.StartsWith("EMBER_TRANSFER:");string[] fields=marker.Substring(download?15:20).Trim().Split('|');int d,t;
    if(fields.Length==3&&Int32.TryParse(fields[0],out d)&&Int32.TryParse(fields[1],out t)){
     string value=L(download?"download_files":"install_files")+": "+(t==0&&fields[2]=="open"?L("count_preparing"):d+"/"+t+" · "+L("remaining")+" "+Math.Max(0,t-d)+(fields[2]=="open"?" ("+L("discovered_so_far")+")":""));
     if(download)transferProgress=value;else installProgress=value;
    }
   }
   if(marker.StartsWith("EMBER_DOWNLOAD:")){
    string[] fields=marker.Substring(15).Trim().Split('|');long d,t;
    if(fields.Length==2&&Int64.TryParse(fields[0],out d)&&Int64.TryParse(fields[1],out t))downloadProgress=(d>0||t>0)?L("downloaded")+" "+(d/1048576d).ToString("0.0")+" MiB"+(t>0?" / "+(t/1048576d).ToString("0.0")+" MiB · "+L("remaining")+" "+(Math.Max(0,t-d)/1048576d).ToString("0.0")+" MiB":""):"";
   }
   if(marker.StartsWith("ERROR:")||marker.StartsWith("INSTALL_ATTEMPT_FAILED")||marker.IndexOf("not enough space",StringComparison.OrdinalIgnoreCase)>=0||marker.IndexOf("Insufficient disk space",StringComparison.OrdinalIgnoreCase)>=0)failureReason=marker;
   if(liveLog.TextLength>80000){liveLog.Text=liveLog.Text.Substring(30000);}
   liveLog.AppendText(clean+Environment.NewLine);
   liveLog.SelectionStart=liveLog.TextLength;liveLog.ScrollToCaret();
  });
 }
 void ShowProgress(){
  Picture("screens/progress");displaySlide=-1;
  heading.Text=L("installing_title");body.Text=L("installing_body");
  body.Height=72;content.Top=244;content.Height=274;content.AutoScroll=false;
  while(content.Controls.Count>0)content.Controls[0].Dispose();
  stageLabel=new Label{Left=0,Top=0,Width=510,Height=32,Font=new Font("Segoe UI",10,FontStyle.Bold),ForeColor=EmberBrand.Ink};
  elapsedLabel=new Label{Left=0,Top=51,Width=510,Height=111,ForeColor=Color.FromArgb(90,100,118)};
  progress=new ProgressBar{Left=0,Top=32,Width=510,Height=15,Style=ProgressBarStyle.Continuous,Minimum=0,Maximum=100};
  liveLog=new RichTextBox{Left=0,Top=165,Width=510,Height=107,ReadOnly=true,BackColor=Color.FromArgb(25,32,48),ForeColor=Color.FromArgb(218,229,246),Font=new Font("Consolas",9),BorderStyle=BorderStyle.None,WordWrap=true,DetectUrls=false};
  content.Controls.AddRange(new Control[]{stageLabel,progress,elapsedLabel,liveLog});
  back.Visible=false;next.Visible=false;cancel.Visible=false;languages.Enabled=false;
  stopButton=new Button{Left=385,Top=535,Width=155,Height=42,Text=L("stop_install"),FlatStyle=FlatStyle.Flat};
  stopButton.Click+=delegate{RequestStop();};cancel.Parent.Controls.Add(stopButton);
  System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);
  scanProgress="";failedComponents="";lastOperation="";failureReason="";downloadProgress="";categoryProgress="";transferProgress="";installProgress="";itemPhase="";itemDone=0;itemTotal=0;itemFailed=0;
  elapsed=System.Diagnostics.Stopwatch.StartNew();
  currentStage=L("stage_extract");stageLabel.Text=currentStage;
  activityTimer=new System.Windows.Forms.Timer{Interval=500};
  activityTimer.Tick+=delegate{
   UpdateSlide();
   var quiet=TimeSpan.FromTicks(Math.Max(0,DateTime.UtcNow.Ticks-System.Threading.Interlocked.Read(ref lastActivity)));
   elapsedLabel.Text=L("elapsed")+" "+elapsed.Elapsed.ToString(@"hh\:mm\:ss")+"  |  "+L("last_output")+" "+quiet.ToString(@"hh\:mm\:ss");
   string items=itemTotal>0?L(itemPhase=="inventory"?"count_inventory":itemPhase=="prerequisites"?"count_prerequisites":itemPhase=="extract"?"count_files":"count_components")+": "+itemDone+"/"+itemTotal+" · "+L("remaining")+" "+Math.Max(0,itemTotal-itemDone-itemFailed)+(itemFailed>0?" · "+L("failed_items")+" "+itemFailed:""):L("count_preparing");
   elapsedLabel.Text+="\n"+items+(scanProgress.Length>0?"\n"+scanProgress:"")+(categoryProgress.Length>0?"\n"+categoryProgress:"")+(transferProgress.Length>0?"\n"+transferProgress:"")+(installProgress.Length>0?"\n"+installProgress:"")+(downloadProgress.Length>0?"\n"+downloadProgress:"");
   if(itemPhase!="extract")stageLabel.Text=currentStage;
   elapsedLabel.ForeColor=quiet.TotalMinutes>=2?Color.FromArgb(175,83,20):Color.FromArgb(90,100,118);
   body.Text=stopRequested?L("stopping_install"):quiet.TotalMinutes>=2?L("quiet_warning"):L("installing_body");
   if(!stopRequested&&lastOperation.Length>0)body.Text=L("current_operation")+" "+lastOperation+(quiet.TotalMinutes>=2?"\n"+L("quiet_short"):"");
  };
  activityTimer.Start();
 }
 async void Install(){
  if(busy)return;
  if(!focused&&!SupportedProfile(compute))compute="cpu";
  if(packageOnly&&!VirtualMachine())packageOnly=false;
  string dir;try{dir=Destination();
   if(focused&&(chosen.Count+models.Count)>0)try{string saved=OptionsValue(File.ReadAllText(Path.Combine(dir,".tools","setup","attempt-options.json")),"compute");if(Array.IndexOf(new[]{"cuda","amd","intel","generic","cpu"},saved)>=0)compute=saved;}catch(IOException){}
   if(!Existing(dir)&&Directory.Exists(dir)&&Directory.GetFileSystemEntries(dir).Length!=0){if(unattended){StartupTrace("FATAL destination is not empty: "+dir);EndUnattended(L("exists")+"\n"+dir);}else MessageBox.Show(L("exists"));return;}if(Existing(dir)&&!unattended&&MessageBox.Show(L("confirm_repair")+"\n"+dir,"Ember Video",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;}catch(Exception e){if(unattended){StartupTrace("FATAL "+e);EndUnattended(e.Message);}else MessageBox.Show(e.Message);return;}
  traceEnabled=true;StartupTrace("INSTALL_CONFIRMED");
  installDir=dir;stopRequested=false;busy=true;ShowProgress();
  try{result=await Task.Run(()=>ExtractAndInstall(dir));}
  catch(Exception e){result=1;AddLog(e.ToString());}
  finally{
   busy=false;if(stopButton!=null){stopButton.Dispose();stopButton=null;}activityTimer.Stop();activityTimer.Dispose();elapsed.Stop();
   bool partial=false;if(!focused)try{partial=File.ReadAllText(Path.Combine(dir,".tools","setup","online-install.json")).Contains("installed_with_omissions");}catch{}
   if(!focused)try{partial=partial||File.ReadAllText(Path.Combine(dir,".tools","setup","setup-finish.json")).Contains("installed_with_warnings");}catch{}
   if(failures.Length>0){failedComponents=failures;partial=true;}
   heading.Text=L(result==0?(partial?"partial_title":"complete_title"):stopRequested?"stopped_title":"failed_title");body.Text=(packageOnly&&result==0?L("vm_package_test_body")+"\n":"")+L(result==0?(partial?"partial_body":"success"):stopRequested?"stopped_body":"failed");
   stageLabel.Text=L(result==0?(partial?"partial_title":"stage_done"):stopRequested?"stopped_title":"stage_failed");
   elapsedLabel.Text=L("elapsed")+" "+elapsed.Elapsed.ToString(@"hh\:mm\:ss")+
    (failedComponents.Length>0?"\n"+L("failed_components")+": "+failedComponents:"");
   stageLabel.ForeColor=result!=0?Color.Firebrick:partial?Color.FromArgb(175,83,20):Color.DarkGreen;
   progress.Style=ProgressBarStyle.Continuous;progress.Value=result==0?100:0;
   if(result!=0){
    string reason=failureReason;
    if(String.IsNullOrWhiteSpace(reason))reason=L("see_diagnostic_log");
    body.Text=L("failure_stage")+" "+currentStage+"\n"+reason;
    liveLog.AppendText("\n"+L("failure_stage")+" "+currentStage+"\n"+reason+"\n");
    liveLog.SelectionStart=liveLog.TextLength;liveLog.ScrollToCaret();
   }
   if(result==0&&partial){elapsedLabel.Text+="\n"+itemDone+"/"+itemTotal+" · "+L("failed_items")+" "+itemFailed;} if(!focused&&result==0){string desktop=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"Start Ember Video.lnk");string start=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"Start Ember Video.lnk");body.Text+="\n"+L(File.Exists(desktop)?"desktop_ready":File.Exists(start)?"start_menu_ready":"shortcut_missing");} cancel.Visible=true;cancel.Enabled=true;cancel.Text=L("close");
   var logs=new Button{Left=30,Top=535,Width=210,Height=42,Text=L("open_log"),FlatStyle=FlatStyle.Flat};
   logs.Click+=delegate{string log=attemptLog;if(File.Exists(log))Process.Start(new ProcessStartInfo("notepad.exe","\""+log+"\""){UseShellExecute=true});else MessageBox.Show(L("log_missing"));};
   cancel.Parent.Controls.Add(logs);Picture("screens/"+(result==0?"ready":"repair"));
   if(unattended){if(closeAtEnd)BeginInvoke(new Action(Close));else Activate();}
  }
 }
 void WriteManifest(string runDir,string status,int code,string result="running"){
  string path=Path.Combine(runDir,"manifest.json"),temp=path+".tmp";
  string json="{\"attempt\":\""+Path.GetFileName(runDir)+"\",\"version\":\""+ReleaseVersion()
    +"\",\"resource_mode\":\""+resourceMode+"\",\"status\":\""+status
    +"\",\"result\":\""+result+"\",\"exit_code\":"+(code<0?"null":code.ToString(System.Globalization.CultureInfo.InvariantCulture))
    +",\"timestamp\":\""+DateTimeOffset.Now.ToString("o")+"\"}";
  using(var stream=new FileStream(temp,FileMode.Create,FileAccess.Write,FileShare.None)){
   byte[] bytes=System.Text.Encoding.UTF8.GetBytes(json);stream.Write(bytes,0,bytes.Length);stream.Flush(true);
  }
  if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
 }
 int ExtractAndInstall(string dir){
  if(!LocalDestination(dir))throw new IOException(L("local_destination_required"));
  if(focused&&!ApplicationPresent(dir))throw new IOException(L("repair_existing_required"));
  Directory.CreateDirectory(dir);
  string logDir=Path.Combine(dir,".tools","setup");Directory.CreateDirectory(logDir);
  using(var installLock=new FileStream(Path.Combine(logDir,"install.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){
  string runDir=Path.Combine(logDir,"runs",DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss",System.Globalization.CultureInfo.InvariantCulture)+"_"+Guid.NewGuid().ToString("N").Substring(0,8));
  Directory.CreateDirectory(runDir);
  attemptLog=Path.Combine(runDir,"summary.log");
  WriteManifest(runDir,"running",-1);
  using(File.Create(Path.Combine(runDir,"pip-detail.log"))){}
  int exitCode=-1;
  string finalResult="fatal_failure";
  using(var file=new FileStream(attemptLog,FileMode.CreateNew,FileAccess.Write,FileShare.ReadWrite))
  using(var log=new StreamWriter(file,new System.Text.UTF8Encoding(false))){
   log.AutoFlush=true;object gate=new object();var flushClock=Stopwatch.StartNew();
   var secrets=new System.Collections.Generic.List<string>();
   foreach(System.Collections.DictionaryEntry pair in Environment.GetEnvironmentVariables()){
    string value=Convert.ToString(pair.Value);
    if(value.Length>=8&&System.Text.RegularExpressions.Regex.IsMatch(Convert.ToString(pair.Key),"(?i)token|password|secret|api_key|credential"))secrets.Add(value);
   }
   Action<string> report=delegate(string line){if(line==null)return;
    if(System.Text.RegularExpressions.Regex.IsMatch(line,@"(?i)\b(?:Skipping|Found) link:"))return;
    foreach(string secret in secrets)line=line.Replace(secret,"[redacted]");
    line=System.Text.RegularExpressions.Regex.Replace(line,@"(?i)(?:--)?(?:api[-_]key|password|access_token|token|secret)[""']?\s*(?:[=:]|\s)\s*[""']?[^""',}\s]+","[redacted]");
    line=System.Text.RegularExpressions.Regex.Replace(line,@"(?i)(https?://)[^/\s@]+@","$1[redacted]@");
    line=System.Text.RegularExpressions.Regex.Replace(line,@"(?i)(https?://[^?\s]+)\?\S+","$1?[redacted]");
    line=System.Text.RegularExpressions.Regex.Replace(line,@"(?i)(authorization\s*[:=]\s*(bearer|basic)?\s*|(token|password|secret|api_key)\s*[:=]\s*)\S+|(gh[pousr]_|github_pat_|hf_)[A-Za-z0-9_]+","[redacted]");
    lock(gate){log.WriteLine(DateTime.Now.ToString("o")+" "+line);log.Flush();if(flushClock.Elapsed.TotalSeconds>=5||line.StartsWith("EMBER_STAGE:")||line.StartsWith("EMBER_DIAG:")||line.StartsWith("INSTALL_ATTEMPT_")||line.StartsWith("===")){file.Flush(true);flushClock.Restart();}}AddLog(line);};
   report("ATTEMPT_ID "+Path.GetFileName(runDir)+" resource_mode="+resourceMode);
   string previousVersionFile=Path.Combine(dir,"VERSION");
   string previousVersion=File.Exists(previousVersionFile)?File.ReadAllText(previousVersionFile).Trim():"none";
   string installedRelease=Path.Combine(logDir,"installed-release.json");
   if(File.Exists(installedRelease)){string recorded=OptionsValue(File.ReadAllText(installedRelease),"version");if(recorded.Length>0)previousVersion=recorded;}
   if(previousVersion=="none"){
    string priorReceipt=Path.Combine(logDir,"online-install.json");
    if(File.Exists(priorReceipt))previousVersion=OptionsValue(File.ReadAllText(priorReceipt),"version");
   }
   report("INSTALL_ATTEMPT_START version="+ReleaseVersion()+" previous_version="+previousVersion+" profile="+compute+" components="+Components()+" destination="+dir+" trigger=owner_confirmed");
   report("INSTALL_SELECTION origin=user_wizard compute="+compute+" components="+Components()+" models="+Models()+" model_files="+(OwnFiles()?"own":"download")+" packs="+Packs()+" tools="+(optionalGit?"all":"required")+" package_only="+packageOnly);
   report("INSTALL_HISTORY selection_receipt="+File.Exists(Path.Combine(dir,".tools","setup","attempt-options.json"))+" action=explicit_user_selection_preferred");
   string backup=null;var changed=new System.Collections.Generic.List<string>();var created=new System.Collections.Generic.List<string>();bool extractionStarted=false;bool committed=false;
   try{
   Func<ProcessStartInfo,int,int> runLocal=delegate(ProcessStartInfo command,int timeout){
    command.UseShellExecute=false;command.CreateNoWindow=true;
    command.RedirectStandardOutput=true;command.RedirectStandardError=true;
    report("LOCAL_COMMAND_START file="+command.FileName+" arguments="+command.Arguments);
    using(var process=new Process{StartInfo=command}){
     process.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){report(e.Data);};
     process.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){report(e.Data);};
     process.Start();process.BeginOutputReadLine();process.BeginErrorReadLine();
     if(!process.WaitForExit(timeout))throw new IOException("Timed out stopping installation-owned services");
     process.WaitForExit();report("LOCAL_COMMAND_END exit="+process.ExitCode);return process.ExitCode;
    }
   };
   if(ApplicationPresent(dir)){
    string trayPath=Path.Combine(dir,"EmberTray.exe");
    if(File.Exists(trayPath)&&runLocal(new ProcessStartInfo(trayPath,"--exit"),20000)!=0)throw new IOException("Close Ember before repair");
    string py=Path.Combine(dir,".venv","Scripts","python.exe");
    if(File.Exists(py)&&runLocal(new ProcessStartInfo(py,"\""+Path.Combine(dir,"ember_video","manage.py")+"\" stop"){WorkingDirectory=dir},30000)!=0)throw new IOException("Ember services must be stopped before repair");
   }
   backup=Path.Combine(dir,".tools","setup","rollback-"+DateTime.UtcNow.ToString("yyyyMMddHHmmssfff"));
   bool updating=Existing(dir);
   extractionStarted=updating; if(updating)Directory.CreateDirectory(backup);
   report("EMBER_STAGE:stage_extract");
   long stagingBytes=64L*1024*1024;
   using(Stream input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberPayload"))
   using(var zip=new ZipArchive(input,ZipArchiveMode.Read)){
    if(focused){
     if(!ApplicationPresent(dir))throw new IOException(L("repair_existing_required"));
     report("REPAIR_CONFIRMED plan="+String.Join(",",Required()));
     foreach(string helper in new[]{"Setup.ps1","scripts/windows_preflight.ps1","scripts/online_setup.py","scripts/component_state.py","scripts/package_reuse.py","scripts/data_home.py","scripts/setup_media_packs.py","requirements-windows/snapshot-models.json"}){
      string dst=Path.Combine(runDir,helper);Directory.CreateDirectory(Path.GetDirectoryName(dst));
      using(var src=zip.GetEntry(helper).Open())using(var output=File.Create(dst))src.CopyTo(output);
     }
    }
    foreach(var entry in zip.Entries)if(application||packs.Contains("sounds")&&entry.FullName.StartsWith("assets/audio/")||SupportFile(entry.FullName))stagingBytes+=2*entry.Length;
    if(new DriveInfo(Path.GetPathRoot(dir)).AvailableFreeSpace<stagingBytes)throw new IOException("Insufficient free space for installer extraction and rollback");
    int done=0,total=Math.Max(1,zip.Entries.Count);var extractionClock=Stopwatch.StartNew();
    long copiedBytes=0,reusedBytes=0;
    var soundHashes=new System.Collections.Generic.Dictionary<string,string>(StringComparer.Ordinal);
    bool installSounds=packs.Contains("sounds");
    if(installSounds){
     var entry=zip.GetEntry("requirements-windows/sounds.json");
     if(entry==null)throw new InvalidDataException("Missing sound inventory in release payload");
     using(var reader=new StreamReader(entry.Open())){
      foreach(System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(
        reader.ReadToEnd(),@"""(assets/audio/[^""\\]+)""\s*:\s*""([0-9a-f]{64})""")){
       string filename=Path.GetFileName(m.Groups[1].Value).ToLowerInvariant();
       if(filename!="desktop.ini"&&filename!="thumbs.db"&&filename!=".ds_store")
        soundHashes.Add(m.Groups[1].Value,m.Groups[2].Value);
      }
     }
     foreach(var asset in soundHashes)
      if(zip.GetEntry(asset.Key)==null)report("BUNDLED_ASSET_MISSING path="+asset.Key+" expected_sha256="+asset.Value);
    }
    foreach(var entry in zip.Entries){
     if(stopRequested)throw new OperationCanceledException("Stop requested during extraction");
     if(!application&&!(installSounds&&entry.FullName.StartsWith("assets/audio/"))&&!SupportFile(entry.FullName))continue;
     string p=Path.GetFullPath(Path.Combine(dir,entry.FullName));
     if(!p.StartsWith(dir+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
     // Existing junctions are private runtime boundaries and must not be traversed.
     string pathAncestor=String.IsNullOrEmpty(entry.Name)?p:Path.GetDirectoryName(p);
     while(!String.IsNullOrEmpty(pathAncestor)&&pathAncestor.Length>dir.Length){
      if(Directory.Exists(pathAncestor)&&(File.GetAttributes(pathAncestor)&FileAttributes.ReparsePoint)!=0)
       throw new InvalidDataException("Release entry resolves into an existing junction");
      pathAncestor=Path.GetDirectoryName(pathAncestor);
     }
     if(String.IsNullOrEmpty(entry.Name)){Directory.CreateDirectory(p);}
     else{
      string relative=entry.FullName.Replace('\\','/');
      if(relative.StartsWith(".tools/",StringComparison.OrdinalIgnoreCase)||relative.StartsWith(".venv/",StringComparison.OrdinalIgnoreCase)||relative==".env"||relative.StartsWith("data/",StringComparison.OrdinalIgnoreCase)||relative.StartsWith("projects/",StringComparison.OrdinalIgnoreCase)||relative.StartsWith("media/",StringComparison.OrdinalIgnoreCase)||(!packs.Contains("sounds")&&relative.StartsWith("assets/audio/",StringComparison.OrdinalIgnoreCase))){report("FILE_DECISION action=preserve reason=private_data_or_unselected_pack path="+relative);done++;continue;}
      // Files that are byte-identical to the embedded release are not rewritten.
      // Leave user data and junction targets untouched (guarded above).
      string managedHash;
      bool managedSound=soundHashes.TryGetValue(relative,out managedHash);
      if(relative.StartsWith("assets/audio/",StringComparison.OrdinalIgnoreCase)&&!managedSound){
       done++;continue;
      }
      if(managedSound){
       string actual;using(var embedded=entry.Open())using(var sha=System.Security.Cryptography.SHA256.Create()){
        actual=BitConverter.ToString(sha.ComputeHash(embedded)).Replace("-","").ToLowerInvariant();
       }
       if(actual!=managedHash){
        report("BUNDLED_ASSET_MISMATCH phase=embedded_payload path="+p+" relative="+relative+" expected_sha256="+managedHash+" actual_sha256="+actual+" bytes="+entry.Length+" source=EmberPayload manifest=requirements-windows/sounds.json repair=skipped");
        done++;continue;
       }
      }
      bool same=false;
      if(updating&&File.Exists(p)){
       using(var embedded=entry.Open())using(var current=File.OpenRead(p)){
        if(current.Length==entry.Length){
         using(var sha=System.Security.Cryptography.SHA256.Create()){
          var incoming=sha.ComputeHash(embedded);
          var existing=sha.ComputeHash(current);
          same=System.Linq.Enumerable.SequenceEqual(incoming,existing);
         }
        }
       }
      }
      if(same){
       reusedBytes+=entry.Length;
       done++;System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);
       int reused=done;
       if(done%20==0||done==total)OnUI(delegate{progress.Value=reused*100/total;stageLabel.Text=L("stage_extract")+" — "+reused+"/"+total;itemPhase="extract";itemDone=reused;itemTotal=total;itemFailed=0;});
       continue;
      }
      Directory.CreateDirectory(Path.GetDirectoryName(p));
      string temporary=p+"."+Guid.NewGuid().ToString("N")+".ember-update";
      report("FILE_DECISION action="+(File.Exists(p)?"update":"install")+" reason="+(updating?"release_payload_changed_or_missing":"fresh_install")+" path="+relative+" bytes="+entry.Length);
      if(updating&&File.Exists(p)){
       string prior=Path.Combine(backup,relative.Replace('/',Path.DirectorySeparatorChar));
       Directory.CreateDirectory(Path.GetDirectoryName(prior));File.Copy(p,prior,true);changed.Add(relative);
      }else if(!File.Exists(p))created.Add(relative);
      using(var src=entry.Open())using(var dst=new FileStream(temporary,FileMode.Create))src.CopyTo(dst);
      copiedBytes+=entry.Length;
      if(managedSound)report("BUNDLED_ASSET_RESTORED phase=extraction path="+p+" sha256="+managedHash+" bytes="+entry.Length);
      try{if(File.Exists(p))File.Replace(temporary,p,null);else File.Move(temporary,p);}finally{if(File.Exists(temporary))File.Delete(temporary);}
     }
     done++;System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);int percent=done*100/total;
     if(done%20==0||done==total){int count=done;OnUI(delegate{progress.Value=percent;stageLabel.Text=L("stage_extract")+" — "+count+"/"+total;itemPhase="extract";itemDone=count;itemTotal=total;itemFailed=0;});}
    }
    report("EXTRACTION_METRICS copied_bytes="+copiedBytes+" reused_bytes="+reusedBytes+" elapsed_ms="+extractionClock.ElapsedMilliseconds);
   }
   if(application){
   string trayTarget=Path.Combine(dir,"EmberTray.exe");
   if(updating&&File.Exists(trayTarget)){Directory.CreateDirectory(backup);File.Copy(trayTarget,Path.Combine(backup,"EmberTray.exe"),true);}
   if(updating&&!File.Exists(trayTarget))created.Add("EmberTray.exe");
   string trayTemp=trayTarget+"."+Guid.NewGuid().ToString("N");
   try{
    using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberTrayBinary"))
    using(var dst=new FileStream(trayTemp,FileMode.CreateNew))input.CopyTo(dst);
    if(File.Exists(trayTarget))File.Replace(trayTemp,trayTarget,null);else File.Move(trayTemp,trayTarget);
   }finally{if(File.Exists(trayTemp))File.Delete(trayTemp);}
   report("FILE_DECISION action=replace_verified_release_tray path=EmberTray.exe");
   // The uninstaller deletes only files named here, so files the user added stay.
   string fileList=Path.Combine(logDir,"installed-files.txt");
   var written=new System.Collections.Generic.SortedSet<string>(StringComparer.OrdinalIgnoreCase);
   if(File.Exists(fileList))written.UnionWith(File.ReadAllLines(fileList));
   using(Stream input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberPayload"))
   using(var zip=new ZipArchive(input,ZipArchiveMode.Read))
    foreach(var entry in zip.Entries)if(!String.IsNullOrEmpty(entry.Name))written.Add(entry.FullName.Replace('\\','/'));
   File.WriteAllLines(fileList,written);
   }
   OnUI(delegate{progress.Style=ProgressBarStyle.Marquee;progress.MarqueeAnimationSpeed=25;});
   if(stopRequested)throw new OperationCanceledException("Stop requested before dependency installation");
   report("EMBER_STAGE:stage_prepare");
   string args="-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \""+Path.Combine(focused?runDir:dir,"Setup.ps1")+"\" -Resume";
   report("INSTALL_OPTIONS_SOURCE user_wizard_previous_receipt_ignored=true");args+=" -Components "+Components()+" -Compute "+compute+" -Language "+lang+" -Models "+Models()+" -Packs "+Packs()+" -Tools "+(optionalGit?"all":"required");
   args+=" -ResourceMode "+(focused?"standard":resourceMode);
   args+=" -ModelFiles "+(OwnFiles()?"own":"download");
   if(focused)args+=" -Focused -Scope "+String.Join(",",Required());
   if(verbosePip)args+=" -VerbosePip";
   if(packageOnly&&VirtualMachine())args+=" -PackageOnly";
   string bridgeConfig=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"EmberVideo-PrivateBridge.json");
   if(!focused&&File.Exists(bridgeConfig))args+=" -BridgeConfig \""+bridgeConfig+"\"";
   var info=new ProcessStartInfo("powershell.exe",args){WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=System.Text.Encoding.UTF8,StandardErrorEncoding=System.Text.Encoding.UTF8};
   info.EnvironmentVariables["EMBER_SETUP_RUN_DIR"]=runDir;
   info.EnvironmentVariables["EMBER_PREVIOUS_VERSION"]=previousVersion;
   if(focused){
    info.EnvironmentVariables["EMBER_TARGET"]=dir;
    info.EnvironmentVariables["EMBER_INSTALLER_VERSION"]=ReleaseVersion();
   }
   info.EnvironmentVariables["PYTHONUTF8"]="1";info.EnvironmentVariables["PYTHONUNBUFFERED"]="1";
   using(var p=new Process{StartInfo=info}){
    p.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){report(e.Data);};
    p.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){report(e.Data);};
    if(!p.Start())throw new InvalidOperationException("Could not start installer");
    p.BeginOutputReadLine();p.BeginErrorReadLine();p.WaitForExit();int code=p.ExitCode;exitCode=code;
    string finish=Path.Combine(logDir,"setup-finish.json");
    string outcome=code==0?"success":"failure";
    if(code==0&&((!focused&&File.Exists(finish)&&File.ReadAllText(finish).Contains("installed_with_warnings"))
      ||(File.Exists(Path.Combine(runDir,"provisioning.json"))&&File.ReadAllText(Path.Combine(runDir,"provisioning.json")).Contains("installed_with_omissions"))))
     outcome="installed_with_warnings";
    report("INSTALL_ATTEMPT_END exit_code="+code+" stop_requested="+stopRequested+" result="+outcome+" prior_version="+previousVersion+" requested_version="+ReleaseVersion());
    finalResult=stopRequested?"cancelled":code==0
     ?(outcome=="installed_with_warnings"?"success_with_optional_omissions":"complete_success")
     :"fatal_failure";
    string provisioning=Path.Combine(runDir,"provisioning.json");
    if(code!=0&&!stopRequested&&File.Exists(provisioning)&&File.ReadAllText(provisioning).Contains("\"result\": \"required_component_failure\""))
     finalResult="required_component_failure";
    if(code==0)committed=true;
    return code;
   }
   }catch(Exception ex){report("INSTALL_ATTEMPT_FAILED "+ex.ToString());throw;}
   finally{
    if(extractionStarted&&!committed&&backup!=null&&Directory.Exists(backup)){
     report("ROLLBACK_START changed="+changed.Count+" created="+created.Count+" backup="+backup);
     report("EMBER_STAGE:rollback_sources");
     foreach(string relative in changed){
      try{string source=Path.Combine(backup,relative.Replace('/',Path.DirectorySeparatorChar));string target=Path.Combine(dir,relative.Replace('/',Path.DirectorySeparatorChar));if(File.Exists(source)){Directory.CreateDirectory(Path.GetDirectoryName(target));File.Copy(source,target,true);report("ROLLBACK_FILE_RESTORED path="+relative);}}
      catch(Exception restore){report("ROLLBACK_WARNING "+relative+" "+restore.GetType().Name);}
     }
     foreach(string relative in created){
      try{string path=Path.Combine(dir,relative.Replace('/',Path.DirectorySeparatorChar));if(File.Exists(path)){File.Delete(path);report("ROLLBACK_CREATED_FILE_REMOVED path="+relative);}}
      catch(Exception restore){report("ROLLBACK_WARNING "+relative+" "+restore.GetType().Name);}
     }
     string trayBackup=Path.Combine(backup,"EmberTray.exe");
     if(File.Exists(trayBackup))try{File.Copy(trayBackup,Path.Combine(dir,"EmberTray.exe"),true);}catch(Exception restore){report("ROLLBACK_WARNING tray "+restore.GetType().Name);}
     report("ROLLBACK_END backup="+backup);
    }
    try{WriteManifest(runDir,committed?"completed":stopRequested?"interrupted":"failed",exitCode,stopRequested?"cancelled":finalResult);}
    catch(Exception error){report("MANIFEST_WRITE_FAILED "+error.Message);}
    report("ATTEMPT_DIAGNOSTICS "+runDir);
    file.Flush(true);
   }
  }
  }
 }
}
