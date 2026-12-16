using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;
partial class Setup:Form {
 int page=0;string lang="en";string folder=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);string compute="cpu";bool manualCompute=false,detected=false; System.Collections.Generic.Dictionary<string,string> inventory=new System.Collections.Generic.Dictionary<string,string>();bool full=true,busy=false,bridgeWanted=true; System.Collections.Generic.HashSet<string> chosen=new System.Collections.Generic.HashSet<string>(new[]{"audio","dubbing","image","video","training"});int result=0;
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
  Text="Ember Video • Setup";Size=new Size(940,650);MinimumSize=new Size(940,650);MaximumSize=new Size(940,650);StartPosition=FormStartPosition.CenterScreen;FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;BackColor=Color.White;Font=new Font("Segoe UI",10);try{Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);}catch(Exception e){StartupTrace("WARNING icon: "+e);}
  art=new PictureBox{Dock=DockStyle.Left,Width=325,SizeMode=PictureBoxSizeMode.Zoom,BackColor=Color.FromArgb(47,35,25)};Controls.Add(art);
  var right=new Panel{Dock=DockStyle.Fill,Padding=new Padding(32,20,32,20)};Controls.Add(right);right.BringToFront();
  languages=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=135,Left=405,Top=15};languages.Items.AddRange(new object[]{"English","Русский"});languages.SelectedIndex=System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?1:0;lang=languages.SelectedIndex==1?"ru":"en";right.Controls.Add(languages);
  step=new Label{Left=30,Top=26,Width=320,Height=25,ForeColor=Color.FromArgb(102,112,130)};right.Controls.Add(step);
  heading=new Label{Left=30,Top=75,Width=525,Height=85,Font=new Font("Segoe UI",25,FontStyle.Bold),ForeColor=EmberBrand.Ink};right.Controls.Add(heading);
  body=new Label{Left=32,Top=165,Width=515,Height=130,ForeColor=Color.FromArgb(68,79,99),Font=new Font("Segoe UI",11)};right.Controls.Add(body);
  content=new Panel{Left=30,Top=295,Width=525,Height=220};right.Controls.Add(content);
  back=new Button{Left=30,Top=535,Width=110,Height=42,FlatStyle=FlatStyle.Flat};next=new Button{Left=390,Top=535,Width=150,Height=42,FlatStyle=FlatStyle.Flat,BackColor=EmberBrand.Ink,ForeColor=Color.White};cancel=new Button{Left=260,Top=535,Width=120,Height=42,FlatStyle=FlatStyle.Flat};
  right.Controls.AddRange(new Control[]{back,next,cancel});back.Click+=delegate{SavePage();page--;DrawPage();};next.Click+=delegate{SavePage();if(page==0&&!ValidateFolder())return;if(page<3){page++;DrawPage();}else Install();};cancel.Click+=delegate{Close();};languages.SelectedIndexChanged+=delegate{SavePage();lang=languages.SelectedIndex==1?"ru":"en";DrawPage();};FormClosing+=delegate(object sender,FormClosingEventArgs e){if(busy){e.Cancel=true;RequestStop();}};DrawPage();StartupTrace("WINDOW_CREATED");Shown+=delegate{StartupTrace("WINDOW_SHOWN");BeginInvoke(new Action(delegate{Picture("screens/"+WizardPanels[page]);DetectHardware();}));};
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
     if(p.ExitCode!=0)return values;
     foreach(string line in output.GetAwaiter().GetResult().Split('\n')){
      int n=line.IndexOf('=');if(n<1)continue;
      try{values[line.Substring(0,n)]=System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(line.Substring(n+1).Trim()));}catch(FormatException){}
     }
    }
   }catch{}
   return values;
  });
  if(IsDisposed||busy)return;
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
  MessageBox.Show(L("local_destination_required"),"Ember Video",MessageBoxButtons.OK,MessageBoxIcon.Warning);
  return false;
 }
 string Destination(){
  if(!LocalDestination(folder))throw new IOException(L("local_destination_required"));
  string p=Path.GetFullPath(folder);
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
  Picture("screens/"+WizardPanels[page]);step.Text="EMBER VIDEO    /    0"+(page+1)+" — 04";
  string[] keys={"welcome","hardware","components","finish"};heading.Text=L(keys[page]);body.Text=L(keys[page]+"_body");back.Text=L("back");back.Enabled=page>0;next.UseVisualStyleBackColor=false;next.BackColor=Color.FromArgb(186,73,12);next.ForeColor=Color.White;next.FlatAppearance.BorderSize=0;next.FlatAppearance.MouseOverBackColor=Color.FromArgb(210,89,19);next.Text=L(page==3?"install":"next");cancel.Text=L("cancel");
  content.Top=page==2?244:295;content.Height=page==2?274:220;body.Height=page==2?72:130;content.AutoScroll=page==2;
  while(content.Controls.Count>0)content.Controls[0].Dispose();path=null;
  if(page==0){content.Controls.Add(new Label{Text=L("path"),Top=8,Width=510});path=new TextBox{Left=0,Top=38,Width=370,Text=folder};content.Controls.Add(path);var b=new Button{Text=L("browse"),Left=380,Top=35,Width=130,Height=32};b.Click+=delegate{using(var f=new FolderBrowserDialog()){f.SelectedPath=folder;if(f.ShowDialog()==DialogResult.OK)path.Text=f.SelectedPath;}};content.Controls.Add(b);}
  if(page==1){
   var summary=new TextBox{Left=0,Top=0,Width=510,Height=78,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,Text=!detected?L("detecting"):(Found("gpu").Length==0?L("unknown_gpu"):Found("gpu"))+"\r\n"+L("recommended_profile")+": "+(Found("profile").Length>0?Found("profile").ToUpperInvariant():"CPU")};
   content.Controls.Add(summary);
   string[] ids={"cuda","amd","intel","generic","cpu"};string[] labels={"nvidia","amd","intel","generic","cpu"};
   for(int i=0;i<ids.Length;i++){string value=ids[i];var b=new RadioButton{Text=L(labels[i]),Left=3+(i%2)*255,Top=85+(i/2)*34,Width=250,Checked=compute==value};b.CheckedChanged+=delegate{if(b.Checked){compute=value;manualCompute=true;}};content.Controls.Add(b);}
   content.Controls.Add(new Label{Left=3,Top=192,Width=510,Height=25,Text=L("driver_unchanged")});
  }
  if(page==2){
   string dir;try{dir=Destination();}catch{dir=folder;}
   string[] ids={"audio","dubbing","image","video","training"};
   string[] stages={"voice-engines","dubbing","image","video","training"};
   string[] markers={@".tools\voice\venv\Scripts\python.exe",@".tools\voice\dubbing-venv\Scripts\python.exe",@".tools\t2i\installed.json",@".tools\i2v\installed.json",@".tools\voice\training"};
   content.Controls.Add(new Label{Top=0,Width=520,Height=25,Text=L("core")+" — "+Receipt(dir,"core",@".venv\Scripts\python.exe")});
   for(int i=0;i<ids.Length;i++){
    string id=ids[i];bool supported=(id!="video"&&id!="training"||compute=="cuda")&&(id!="image"||compute!="cpu");
    var check=new CheckBox{Top=28+i*52,Width=485,Height=24,Text=L("component_"+id),Checked=supported&&chosen.Contains(id),Enabled=supported};
    check.CheckedChanged+=delegate{if(check.Checked)chosen.Add(id);else chosen.Remove(id);};content.Controls.Add(check);
    Action preview=delegate{if(page!=2)return;Picture("screens/"+ComponentArtwork(id));body.Text=L("explain_"+id);};
    check.MouseEnter+=delegate{preview();};check.Enter+=delegate{preview();};
    check.MouseLeave+=delegate{if(page==2&&!check.Focused){Picture("screens/components");body.Text=L("components_body");}};
    check.Leave+=delegate{if(page==2){Picture("screens/components");body.Text=L("components_body");}};
    content.Controls.Add(new Label{Left=22,Top=53+i*52,Width=465,Height=25,Text=supported?Receipt(dir,stages[i],markers[i]):L("unsupported_component"),ForeColor=Color.FromArgb(90,100,118)});
   }
   bool sidecar=File.Exists(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"EmberVideo-PrivateBridge.json"));
   bool configured=File.Exists(Path.Combine(dir,".tools","services","host.json"));
   var bridge=new CheckBox{Top=290,Width=485,Height=25,Text=L("component_bridge"),Enabled=sidecar,Checked=sidecar&&bridgeWanted};
   bridge.CheckedChanged+=delegate{bridgeWanted=bridge.Checked;};content.Controls.Add(bridge);
   content.Controls.Add(new Label{Left=22,Top=317,Width=465,Height=38,Text=L(configured?"bridge_existing":sidecar?"bridge_available":"bridge_missing")});
   var summary=new Label{Left=0,Top=358,Width=485,Height=55,Text="Python: "+Dependency("python")+" | Git: "+Dependency("git")+" | VC++: "+Dependency("vc")};content.Controls.Add(summary);
  }
  if(page==3){string target;try{target=Destination();if(Existing(target))Picture("screens/repair");}catch{target=L("local_destination_required");}content.Controls.Add(new Label{Text=target+"\n\n"+compute.ToUpperInvariant()+"  •  "+Components(),Width=510,Height=150,Font=new Font("Segoe UI",12)});}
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
  Picture("screens/progress");displaySlide=-1;
  heading.Text=L("installing_title");body.Text=L("installing_body");
  body.Height=72;content.Top=244;content.Height=274;content.AutoScroll=false;
  while(content.Controls.Count>0)content.Controls[0].Dispose();
  stageLabel=new Label{Left=0,Top=0,Width=510,Height=27,Font=new Font("Segoe UI",11,FontStyle.Bold),ForeColor=EmberBrand.Ink};
  elapsedLabel=new Label{Left=0,Top=51,Width=510,Height=42,ForeColor=Color.FromArgb(90,100,118)};
  progress=new ProgressBar{Left=0,Top=32,Width=510,Height=15,Style=ProgressBarStyle.Continuous,Minimum=0,Maximum=100};
  liveLog=new RichTextBox{Left=0,Top=98,Width=510,Height=174,ReadOnly=true,BackColor=Color.FromArgb(25,32,48),ForeColor=Color.FromArgb(218,229,246),Font=new Font("Consolas",9),BorderStyle=BorderStyle.None,WordWrap=true,DetectUrls=false};
  content.Controls.AddRange(new Control[]{stageLabel,progress,elapsedLabel,liveLog});
  back.Visible=false;next.Visible=false;cancel.Visible=false;languages.Enabled=false;
  stopButton=new Button{Left=385,Top=535,Width=155,Height=42,Text=L("stop_install"),FlatStyle=FlatStyle.Flat};
  stopButton.Click+=delegate{RequestStop();};cancel.Parent.Controls.Add(stopButton);
  System.Threading.Interlocked.Exchange(ref lastActivity,DateTime.UtcNow.Ticks);
  lastOperation="";failureReason="";operationEta="";priorSeconds=0;
  try{
   var history=File.ReadAllLines(Path.Combine(installDir,".tools","setup","successful-duration.tsv"));
   if(history.Length==3&&history[0]==compute&&history[1]==Components())Double.TryParse(history[2],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out priorSeconds);
  }catch{}
  elapsed=System.Diagnostics.Stopwatch.StartNew();
  currentStage=L("stage_extract");stageLabel.Text=currentStage;
  activityTimer=new System.Windows.Forms.Timer{Interval=500};
  activityTimer.Tick+=delegate{
   UpdateSlide();
   var quiet=TimeSpan.FromTicks(Math.Max(0,DateTime.UtcNow.Ticks-System.Threading.Interlocked.Read(ref lastActivity)));
   elapsedLabel.Text=L("elapsed")+" "+elapsed.Elapsed.ToString(@"hh\:mm\:ss")+"  |  "+L("last_output")+" "+quiet.ToString(@"hh\:mm\:ss");
   string eta=priorSeconds>elapsed.Elapsed.TotalSeconds?L("eta_previous")+" "+TimeSpan.FromSeconds(priorSeconds-elapsed.Elapsed.TotalSeconds).ToString(@"hh\:mm\:ss"):L("eta_unknown");
   if(operationEta.Length>0)eta+=" | "+L("eta_operation")+" "+operationEta;
   elapsedLabel.Text+="\n"+eta;
   elapsedLabel.ForeColor=quiet.TotalMinutes>=2?Color.FromArgb(175,83,20):Color.FromArgb(90,100,118);
   body.Text=stopRequested?L("stopping_install"):quiet.TotalMinutes>=2?L("quiet_warning"):L("installing_body");
   if(!stopRequested&&lastOperation.Length>0)body.Text=L("current_operation")+" "+lastOperation+(quiet.TotalMinutes>=2?"\n"+L("quiet_short"):"");
  };
  activityTimer.Start();
 }
 async void Install(){
  if(busy)return;
  string dir;try{dir=Destination();if(Directory.Exists(dir)&&Directory.GetFileSystemEntries(dir).Length!=0&&!Existing(dir)){MessageBox.Show(L("exists"));return;}if(Existing(dir)&&MessageBox.Show(L("confirm_repair")+"\n"+dir,"Ember Video",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;}catch(Exception e){MessageBox.Show(e.Message);return;}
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
    try{File.WriteAllLines(Path.Combine(dir,".tools","setup","successful-duration.tsv"),new[]{compute,Components(),elapsed.Elapsed.TotalSeconds.ToString(System.Globalization.CultureInfo.InvariantCulture)});}catch{}
   }
   cancel.Visible=true;cancel.Enabled=true;cancel.Text=L("close");
   var logs=new Button{Left=30,Top=535,Width=210,Height=42,Text=L("open_log"),FlatStyle=FlatStyle.Flat};
   logs.Click+=delegate{string log=Path.Combine(dir,".tools","setup","installer-live.log");if(File.Exists(log))Process.Start(new ProcessStartInfo("notepad.exe","\""+log+"\""){UseShellExecute=true});else MessageBox.Show(L("log_missing"));};
   cancel.Parent.Controls.Add(logs);Picture("screens/"+(result==0&&!partial?"ready":"repair"));
  }
 }
 int ExtractAndInstall(string dir){
  if(!LocalDestination(dir))throw new IOException(L("local_destination_required"));
  Directory.CreateDirectory(dir);
  string logDir=Path.Combine(dir,".tools","setup");Directory.CreateDirectory(logDir);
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
   info.EnvironmentVariables["PYTHONUTF8"]="1";info.EnvironmentVariables["PYTHONUNBUFFERED"]="1";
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
