using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;
partial class Setup:Form {
 int page=0;string lang="en";string folder=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);string compute="cpu";bool manualCompute=false,detected=false; System.Collections.Generic.Dictionary<string,string> inventory=new System.Collections.Generic.Dictionary<string,string>();bool busy=false,bridgeWanted=false; System.Collections.Generic.HashSet<string> chosen=new System.Collections.Generic.HashSet<string>(new[]{"audio","dubbing","image","video"});int result=0;
 ProgressBar progress; Label stageLabel, elapsedLabel; RichTextBox liveLog; System.Windows.Forms.Timer activityTimer; System.Diagnostics.Stopwatch elapsed; string currentStage; string lastOperation="",failureReason="",operationEta=""; double priorSeconds=0; volatile bool stopRequested; long lastActivity; string installDir; Button stopButton; PictureBox art;Panel content;ComboBox languages;Button back,next,cancel;Label heading,body,step;TextBox path;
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
 static void StartupTrace(string message){
  lock(startupGate){
   try{
    string file=StartupLog();
    if(file.Length!=0)File.AppendAllText(file,DateTime.Now.ToString("o")+" PID="+Process.GetCurrentProcess().Id+" "+message+Environment.NewLine,new System.Text.UTF8Encoding(false));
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
 [STAThread] static int Main(){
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
   using(var f=new Setup()){
    Application.Run(f);
    StartupTrace("SETUP_EXIT result="+f.result);
    return startupFailureShown==0?f.result:1;
   }
  }catch(Exception e){StartupFailure(e);return 1;}
 }
 Setup(){
  Text="Ember Video • Setup";Size=new Size(1010,650);MinimumSize=new Size(1010,650);MaximumSize=new Size(1010,650);StartPosition=FormStartPosition.CenterScreen;FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;BackColor=Color.FromArgb(23,22,20);ForeColor=Color.WhiteSmoke;Font=new Font("Segoe UI",10);try{Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);}catch(Exception e){StartupTrace("WARNING icon: "+e);}
  art=new PictureBox{Dock=DockStyle.Left,Width=408,SizeMode=PictureBoxSizeMode.Zoom};Controls.Add(art);
  var right=new Panel{Dock=DockStyle.Fill,Padding=new Padding(32,20,32,20)};Controls.Add(right);right.BringToFront();
  languages=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=135,Left=405,Top=15};languages.Items.AddRange(new object[]{"English","Русский"});languages.SelectedIndex=System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?1:0;lang=languages.SelectedIndex==1?"ru":"en";right.Controls.Add(languages);
  step=new Label{Left=30,Top=26,Width=320,Height=25,ForeColor=Color.FromArgb(251,166,69)};right.Controls.Add(step);
  heading=new Label{Left=30,Top=67,Width=525,Height=92,Font=new Font("Segoe UI",23,FontStyle.Bold),ForeColor=Color.FloralWhite};right.Controls.Add(heading);
  body=new Label{Left=32,Top=165,Width=515,Height=130,ForeColor=Color.FromArgb(209,204,195),Font=new Font("Segoe UI",11)};right.Controls.Add(body);
  content=new Panel{Left=30,Top=295,Width=525,Height=220};right.Controls.Add(content);
  back=new Button{Left=30,Top=535,Width=110,Height=42,FlatStyle=FlatStyle.Flat};next=new Button{Left=390,Top=535,Width=150,Height=42,FlatStyle=FlatStyle.Flat,BackColor=EmberBrand.Ink,ForeColor=Color.White};cancel=new Button{Left=260,Top=535,Width=120,Height=42,FlatStyle=FlatStyle.Flat};
  right.Controls.AddRange(new Control[]{back,next,cancel});back.Click+=delegate{SavePage();page--;DrawPage();};next.Click+=delegate{SavePage();if(page==0&&!ValidateFolder())return;if(page==0)RestorePlan();if(page<10){page++;DrawPage();}else Install();};cancel.Click+=delegate{Close();};languages.SelectedIndexChanged+=delegate{SavePage();lang=languages.SelectedIndex==1?"ru":"en";DrawPage();};FormClosing+=delegate(object sender,FormClosingEventArgs e){if(busy){e.Cancel=true;RequestStop();}};DrawPage();StartupTrace("WINDOW_CREATED");Shown+=delegate{StartupTrace("WINDOW_SHOWN");DetectHardware();};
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
     if(!p.WaitForExit(45000)){try{p.Kill();}catch{}return values;}
     errors.GetAwaiter().GetResult();if(p.ExitCode!=0)return values;
     foreach(string line in output.GetAwaiter().GetResult().Split('\n')){
      int n=line.IndexOf('=');if(n<1)continue;
      try{values[line.Substring(0,n)]=System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(line.Substring(n+1).Trim()));}catch(FormatException){}
     }
    }
   }catch{}
   return values;
  });
  if(IsDisposed||busy||installDir!=null)return;
  inventory=found;detected=true;
  if(!manualCompute&&Array.IndexOf(new[]{"cuda","amd","intel","generic","cpu"},Found("profile"))>=0)compute=Found("profile");
  SavePage();DrawPage();
 }
 string Components(){var list=new System.Collections.Generic.List<string>(chosen);list.RemoveAll(x=>((x=="video"||x=="training")&&compute!="cuda")||(x=="image"&&compute=="cpu"));list.Sort();return list.Count==0?"core":String.Join(",",list.ToArray());}
 bool Existing(string dir){return (File.Exists(Path.Combine(dir,"VERSION"))&&File.Exists(Path.Combine(dir,"Setup.ps1"))&&File.Exists(Path.Combine(dir,"ember_video","manage.py")))||(Path.GetFileName(dir).StartsWith("EmberVideo-",StringComparison.OrdinalIgnoreCase)&&File.Exists(Path.Combine(dir,".tools","setup","installer-live.log")));}
 bool LocalDestination(string value){
  try{
   if(String.IsNullOrWhiteSpace(value)||!Path.IsPathRooted(value))return false;
   string root=Path.GetPathRoot(Path.GetFullPath(value));
   return !String.IsNullOrEmpty(root)&&!root.StartsWith(@"\\",StringComparison.Ordinal)&&new DriveInfo(root).DriveType==DriveType.Fixed;
  }catch{return false;}
 }
 bool ValidateFolder(){
  if(LocalDestination(folder))return true;
  MessageBox.Show(L("local_destination_required"),"Ember Video",MessageBoxButtons.OK,MessageBoxIcon.None);
  return false;
 }
 string Destination(){
  if(!LocalDestination(folder))throw new IOException(L("local_destination_required"));
  string p=Path.GetFullPath(folder);if(p.Length>3)p=p.TrimEnd(Path.DirectorySeparatorChar);
  if(Existing(p))return p;
  string exact=Path.Combine(p,"EmberVideo-"+ReleaseVersion());
  if(Existing(exact))return exact;
  if(Directory.Exists(p)){
   string found=null;
   foreach(string d in Directory.GetDirectories(p,"EmberVideo-*"))if(Existing(d)){
    if(found!=null)return exact;found=d;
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
 void SavePage(){if(page==0&&path!=null)folder=path.Text.Trim();}
 void DrawPage(){
  Picture("screens/"+panels[page]);step.Text="EMBER VIDEO    /    "+(page+1).ToString("00")+"    —    11";
  string[] keys=panels;heading.Text=L(keys[page]);body.Text=L(keys[page]+"_body");back.Text=L("back");back.Enabled=page>0;next.UseVisualStyleBackColor=false;next.BackColor=Color.FromArgb(186,73,12);next.ForeColor=Color.White;next.FlatAppearance.BorderSize=0;next.FlatAppearance.MouseOverBackColor=Color.FromArgb(210,89,19);next.Text=L(page==10?"install":"next");cancel.Text=L("cancel");
  content.Top=page>=2?244:295;content.Height=page>=2?274:220;body.Height=page>=2?72:130;content.AutoScroll=page>=2;content.AutoScrollPosition=Point.Empty;
  while(content.Controls.Count>0)content.Controls[0].Dispose();path=null;
  if(page==0){content.Controls.Add(new Label{Text=L("path"),Top=8,Width=510});path=new TextBox{Left=0,Top=38,Width=370,BackColor=Color.FromArgb(41,38,33),ForeColor=Color.WhiteSmoke,Text=folder};content.Controls.Add(path);var b=new Button{Text=L("browse"),Left=380,Top=35,Width=130,Height=32};b.Click+=delegate{using(var f=new FolderBrowserDialog()){f.SelectedPath=folder;if(f.ShowDialog()==DialogResult.OK)path.Text=f.SelectedPath;}};content.Controls.Add(b);}
  if(page==1){
   var summary=new TextBox{BackColor=Color.FromArgb(41,38,33),ForeColor=Color.WhiteSmoke,Left=0,Top=0,Width=510,Height=78,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,Text=!detected?L("detecting"):(Found("gpu").Length==0?L("unknown_gpu"):Found("gpu"))+"\r\n"+L("recommended_profile")+": "+(Found("profile").Length>0?Found("profile").ToUpperInvariant():"CPU")};
   content.Controls.Add(summary);if(detected&&compute!=Found("profile"))body.Text=L("mismatch")+" "+Found("profile");
   string[] ids={"cuda","amd","intel","generic","cpu"};string[] labels={"nvidia","amd","intel","generic","cpu"};
   for(int i=0;i<ids.Length;i++){string value=ids[i];var b=new RadioButton{Text=L(labels[i]),Left=3+(i%2)*255,Top=85+(i/2)*34,Width=250,Checked=compute==value};b.CheckedChanged+=delegate{if(b.Checked){compute=value;manualCompute=true;body.Text=detected&&compute!=Found("profile")?L("mismatch")+" "+Found("profile"):L("hardware_body");}};content.Controls.Add(b);}
   content.Controls.Add(new Label{Left=3,Top=192,Width=510,Height=25,Text=L("driver_unchanged")});
  }
  if(page>=2&&page<10)Options();
  if(page==10){
   string d;try{d=Destination();}catch(Exception e){body.Text=e.Message;return;}
   if(Existing(d)){Picture("screens/repair");heading.Text=L("repair");}
   content.Controls.Add(new TextBox{BackColor=Color.FromArgb(41,38,33),ForeColor=Color.WhiteSmoke,ReadOnly=true,Multiline=true,ScrollBars=ScrollBars.Vertical,Width=510,Height=194,Text=d+Environment.NewLine+compute.ToUpperInvariant()+"   /   "+Components()+Environment.NewLine+Flags()+Environment.NewLine+Space()+Environment.NewLine+L("reserve")});
   var bridge=new CheckBox{Top=201,Width=480,Height=35,Text=L("component_bridge"),Enabled=File.Exists(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"EmberVideo-PrivateBridge.json")),Checked=bridgeWanted};
   bridge.CheckedChanged+=delegate{bridgeWanted=bridge.Checked;};content.Controls.Add(bridge);
  }
 }
 void OnUI(Action action){
  if(IsDisposed||Disposing)return;
  if(InvokeRequired){try{BeginInvoke(action);}catch(InvalidOperationException){}}
  else action();
 }
 void SetStage(string key){OnUI(delegate{currentStage=L(key);stageLabel.Text=currentStage;operationEta="";lastOperation="";});}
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
   if(marker.StartsWith("EMBER_DIAG:")){failureReason=marker.Substring(11).Trim();}
   if(marker.StartsWith("EMBER_ETA:"))operationEta=marker.Substring(10).Trim();
   if(marker.StartsWith("ERROR:")||marker.StartsWith("INSTALL_ATTEMPT_FAILED")||marker.IndexOf("not enough space",StringComparison.OrdinalIgnoreCase)>=0||marker.IndexOf("Insufficient disk space",StringComparison.OrdinalIgnoreCase)>=0)failureReason=marker;
   if(liveLog.TextLength>80000){liveLog.Text=liveLog.Text.Substring(30000);}
   liveLog.AppendText(clean+Environment.NewLine);
   liveLog.SelectionStart=liveLog.TextLength;liveLog.ScrollToCaret();
  });
 }
 void ShowProgress(){
  Picture("screens/progress");step.Text="EMBER VIDEO    /    "+ReleaseVersion().ToUpperInvariant();heading.Text=L("installing_title");body.Text=L("installing_body");
  body.Height=72;content.Top=244;content.Height=274;content.AutoScroll=false;
  while(content.Controls.Count>0)content.Controls[0].Dispose();
  stageLabel=new Label{Left=0,Top=0,Width=510,Height=27,Font=new Font("Segoe UI",11,FontStyle.Bold),ForeColor=Color.FloralWhite};
  elapsedLabel=new Label{Left=0,Top=51,Width=510,Height=42,ForeColor=Color.FromArgb(215,205,186)};
  progress=new ProgressBar{Left=0,Top=32,Width=510,Height=15,Style=ProgressBarStyle.Continuous,Minimum=0,Maximum=100};
  liveLog=new RichTextBox{Left=0,Top=98,Width=510,Height=174,ReadOnly=true,BackColor=Color.FromArgb(12,12,12),ForeColor=Color.FromArgb(242,221,192),Font=new Font("Consolas",9),BorderStyle=BorderStyle.None,WordWrap=true,DetectUrls=false};
  content.Controls.AddRange(new Control[]{stageLabel,progress,elapsedLabel,liveLog});
  back.Visible=false;next.Visible=false;cancel.Visible=false;languages.Enabled=false;
  stopButton=new Button{Left=385,Top=535,Width=155,Height=42,Text=L("stop_install"),FlatStyle=FlatStyle.Flat};
  stopButton.Click+=delegate{RequestStop();};cancel.Parent.Controls.Add(stopButton);
  System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);
  lastOperation="";failureReason="";operationEta="";priorSeconds=0;
  try{
   var history=File.ReadAllLines(Path.Combine(installDir,".tools","setup","successful-duration.tsv"));
   if(history.Length==3&&history[0]==compute&&history[1]==Plan())Double.TryParse(history[2],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out priorSeconds);
  }catch{}
  elapsed=System.Diagnostics.Stopwatch.StartNew();
  currentStage=L("stage_extract");stageLabel.Text=currentStage;
  activityTimer=new System.Windows.Forms.Timer{Interval=500};
  activityTimer.Tick+=delegate{int frame=(int)(elapsed.Elapsed.TotalSeconds/8)-1;if(frame>=0&&frame!=slide){slide=frame;Picture("slides/"+slides[frame%slides.Length]);}
   var quiet=TimeSpan.FromTicks(Math.Max(0,DateTime.UtcNow.Ticks-System.Threading.Interlocked.Read(ref lastActivity)));
   elapsedLabel.Text=L("elapsed")+" "+elapsed.Elapsed.ToString(@"hh\:mm\:ss")+"  |  "+L("last_output")+" "+quiet.ToString(@"hh\:mm\:ss");
   string eta=priorSeconds>elapsed.Elapsed.TotalSeconds?L("eta_previous")+" "+TimeSpan.FromSeconds(priorSeconds-elapsed.Elapsed.TotalSeconds).ToString(@"hh\:mm\:ss"):L("eta_unknown");
   if(operationEta.Length>0)eta+=" | "+L("eta_operation")+" "+operationEta;
   elapsedLabel.Text+="\n"+eta;
   elapsedLabel.ForeColor=quiet.TotalMinutes>=2?Color.FromArgb(175,83,20):Color.FromArgb(215,205,186);
   body.Text=stopRequested?L("stopping_install"):quiet.TotalMinutes>=2?L("quiet_warning"):L("installing_body");
   if(!stopRequested&&lastOperation.Length>0)body.Text=L("current_operation")+" "+lastOperation+(quiet.TotalMinutes>=2?"\n"+L("quiet_short"):"");
  };
  activityTimer.Start();
 }
 async void Install(){
  if(busy)return;
  string dir;try{dir=Destination();if(Directory.Exists(dir)&&Directory.GetFileSystemEntries(dir).Length!=0&&!Existing(dir)){MessageBox.Show(L("exists"));return;}if(Existing(dir)&&MessageBox.Show(L("confirm_repair")+"\n"+dir,"Ember Video",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;}catch(Exception e){MessageBox.Show(e.Message);return;}
  if(new DriveInfo(Path.GetPathRoot(dir)).AvailableFreeSpace<536870912L){body.Text=L("low");return;}
  if(new DriveInfo(Path.GetPathRoot(dir)).AvailableFreeSpace<Estimate()*1073741824d && MessageBox.Show(Space()+"\n"+L("proceed"),Text,MessageBoxButtons.YesNo,MessageBoxIcon.None,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
  installDir=dir;stopRequested=false;busy=true;ShowProgress();
  try{result=await Task.Run(()=>ExtractAndInstall(dir));}
  catch(Exception e){result=1;AddLog(e.ToString());}
  finally{
   busy=false;if(stopButton!=null){stopButton.Dispose();stopButton=null;}activityTimer.Stop();activityTimer.Dispose();elapsed.Stop();
   bool partial=false;try{partial=File.ReadAllText(Path.Combine(dir,".tools","setup","online-install.json")).Contains("installed_with_omissions");}catch{}
   try{partial=partial||File.ReadAllText(Path.Combine(dir,".tools","setup","setup-finish.json")).Contains("installed_with_warnings");}catch{}
   heading.Text=L(result==0?(partial?"partial_title":"complete_title"):stopRequested?"stopped_title":"failed_title");body.Text=L(result==0?(partial?"partial_body":"success"):stopRequested?"stopped_body":"failed");
   stageLabel.Text=L(result==0?(partial?"partial_title":"stage_done"):stopRequested?"stopped_title":"stage_failed");
   elapsedLabel.Text=L("elapsed")+" "+elapsed.Elapsed.ToString(@"hh\:mm\:ss");
   progress.Style=ProgressBarStyle.Continuous;progress.Value=result==0?100:0;
   if(result!=0||partial){
    string reason=failureReason;
    if(String.IsNullOrWhiteSpace(reason))reason=L("see_diagnostic_log");
    body.Text=L("failure_stage")+" "+currentStage+"\n"+reason;
    liveLog.AppendText("\n"+L("failure_stage")+" "+currentStage+"\n"+reason+"\n");
    liveLog.SelectionStart=liveLog.TextLength;liveLog.ScrollToCaret();
   }else{
    try{File.WriteAllLines(Path.Combine(dir,".tools","setup","successful-duration.tsv"),new[]{compute,Plan(),elapsed.Elapsed.TotalSeconds.ToString(System.Globalization.CultureInfo.InvariantCulture)});}catch{}
   }
   cancel.Visible=true;cancel.Enabled=true;cancel.Text=L("close");
   var logs=new Button{Left=30,Top=535,Width=210,Height=42,Text=L("open_log"),FlatStyle=FlatStyle.Flat};
   logs.Click+=delegate{string log=Path.Combine(dir,".tools","setup","installer-live.log");if(File.Exists(log))Process.Start(new ProcessStartInfo("notepad.exe","\""+log+"\""){UseShellExecute=true});else MessageBox.Show(L("log_missing"));};
   cancel.Parent.Controls.Add(logs);Picture("screens/"+(result==0&&!partial?"ready":"repair"));
   var export=new Button{Left=390,Top=535,Width=150,Height=42,FlatStyle=FlatStyle.Flat,Text=L("export")};
   export.Click+=delegate{Export(dir);};cancel.Parent.Controls.Add(export);
  }
 }
 int ExtractAndInstall(string dir){
  if(!LocalDestination(dir))throw new IOException(L("local_destination_required"));
  Directory.CreateDirectory(dir);
  string logDir=Path.Combine(dir,".tools","setup");Directory.CreateDirectory(logDir);
  File.WriteAllLines(Path.Combine(logDir,"copper-plan.txt"),new[]{compute,Components(),Flags()});
  string logPath=Path.Combine(logDir,"installer-live.log");
  using(var file=new FileStream(logPath,FileMode.Append,FileAccess.Write,FileShare.ReadWrite))
  using(var log=new StreamWriter(file,new System.Text.UTF8Encoding(false))){
   log.AutoFlush=true;object gate=new object();
   Action<string> report=delegate(string line){if(line==null)return;lock(gate){log.WriteLine(DateTime.Now.ToString("o")+" "+line);log.Flush();file.Flush(true);}AddLog(line);};
   report("INSTALL_ATTEMPT_START version="+ReleaseVersion()+" profile="+compute+" components="+Components()+" destination="+dir);
   try{
   if(Existing(dir)){
    string trayPath=Path.Combine(dir,"EmberTray.exe");
    if(File.Exists(trayPath)){using(var p=Process.Start(new ProcessStartInfo(trayPath,"--exit"){UseShellExecute=false,CreateNoWindow=true})){if(!p.WaitForExit(20000)||p.ExitCode!=0)throw new IOException("Close Ember before repair");}}
    string py=Path.Combine(dir,".venv","Scripts","python.exe");
    if(File.Exists(py)){using(var p=Process.Start(new ProcessStartInfo(py,"\""+Path.Combine(dir,"ember_video","manage.py")+"\" stop"){WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true})){if(!p.WaitForExit(30000)||p.ExitCode!=0)throw new IOException("Ember services must be stopped before repair");}}
   }
   report("EMBER_STAGE:stage_extract");
   using(Stream input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberPayload"))
   using(var zip=new ZipArchive(input,ZipArchiveMode.Read)){
    int done=0,total=Math.Max(1,zip.Entries.Count);var extractionClock=Stopwatch.StartNew();
    foreach(var entry in zip.Entries){
     if(stopRequested)throw new OperationCanceledException("Stop requested during extraction");
     string p=Path.GetFullPath(Path.Combine(dir,entry.FullName));
     if(!p.StartsWith(dir+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
     if(String.IsNullOrEmpty(entry.Name))Directory.CreateDirectory(p);
     else{
      string relative=entry.FullName.Replace('\\','/');
      if(relative.StartsWith(".tools/",StringComparison.OrdinalIgnoreCase)||relative.StartsWith(".venv/",StringComparison.OrdinalIgnoreCase)||relative==".env")continue;
      Directory.CreateDirectory(Path.GetDirectoryName(p));
      string temporary=p+".ember-update";
      using(var src=entry.Open())using(var dst=new FileStream(temporary,FileMode.Create))src.CopyTo(dst);
      try{if(File.Exists(p))File.Replace(temporary,p,null);else File.Move(temporary,p);}finally{if(File.Exists(temporary))File.Delete(temporary);}
     }
     done++;System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);int percent=done*100/total;
     if(done%20==0||done==total){int count=done;OnUI(delegate{progress.Value=percent;stageLabel.Text=L("stage_extract")+" — "+count+"/"+total;operationEta=TimeSpan.FromSeconds(Math.Max(0,extractionClock.Elapsed.TotalSeconds*(total-count)/Math.Max(1,count))).ToString(@"hh\:mm\:ss");});}
    }
   }
   using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberTrayBinary"))using(var dst=File.Create(Path.Combine(dir,"EmberTray.exe")))input.CopyTo(dst);
   OnUI(delegate{progress.Style=ProgressBarStyle.Marquee;progress.MarqueeAnimationSpeed=25;});
   if(stopRequested)throw new OperationCanceledException("Stop requested before dependency installation");
   report("EMBER_STAGE:stage_prepare");
   string args="-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \""+Path.Combine(dir,"Setup.ps1")+"\" -Components "+Components()+" -Compute "+compute+" -Language "+lang+" -Resume";
   string bridgeConfig=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"EmberVideo-PrivateBridge.json");
   if(bridgeWanted&&File.Exists(bridgeConfig))args+=" -BridgeConfig \""+bridgeConfig+"\"";
   var info=new ProcessStartInfo("powershell.exe",args){WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=System.Text.Encoding.UTF8,StandardErrorEncoding=System.Text.Encoding.UTF8};
   info.EnvironmentVariables["EMBER_EXTRAS"]="v1,"+Flags();info.EnvironmentVariables["PYTHONUTF8"]="1";info.EnvironmentVariables["PYTHONUNBUFFERED"]="1";
   using(var p=new Process{StartInfo=info}){
    p.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){report(e.Data);};
    p.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){report(e.Data);};
    if(!p.Start())throw new InvalidOperationException("Could not start installer");
    p.BeginOutputReadLine();p.BeginErrorReadLine();p.WaitForExit();int code=p.ExitCode;
    report("INSTALL_ATTEMPT_END exit_code="+code+" stop_requested="+stopRequested);
    return code;
   }
   }catch(Exception ex){report("INSTALL_ATTEMPT_FAILED "+ex.ToString());throw;}
  }
 }
}
