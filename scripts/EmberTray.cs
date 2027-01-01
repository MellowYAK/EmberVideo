using System;
using System.IO;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Drawing;
class EmberTray : ApplicationContext {
 const uint SUSPENDED=4, NO_WINDOW=0x08000000;
 [StructLayout(LayoutKind.Sequential)] struct Basic {public long a,b;public uint flags;public UIntPtr min,max;public uint active;public UIntPtr affinity;public uint priority,scheduling;}
 [StructLayout(LayoutKind.Sequential)] struct IO {public ulong a,b,c,d,e,f;}
 [StructLayout(LayoutKind.Sequential)] struct Extended {public Basic basic;public IO io;public UIntPtr a,b,c,d;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] struct Startup {public uint cb;public string reserved,desktop,title;public uint x,y,xs,ys,xc,yc,fill,flags;public ushort show,reserved2;public IntPtr p,stdin,stdout,stderr;}
 [StructLayout(LayoutKind.Sequential)] struct PI {public IntPtr process,thread;public uint pid,tid;}
 [DllImport("kernel32.dll",SetLastError=true)] static extern IntPtr CreateJobObject(IntPtr a,string n);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool SetInformationJobObject(IntPtr j,int c,ref Extended i,uint s);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool AssignProcessToJobObject(IntPtr j,IntPtr p);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool TerminateJobObject(IntPtr j,uint c);
 [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
 [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr h);
 [DllImport("kernel32.dll")] static extern bool TerminateProcess(IntPtr h,uint c);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool CreateProcess(string app,StringBuilder cmd,IntPtr a,IntPtr b,bool inherit,uint flags,IntPtr env,string cwd,ref Startup s,out PI p);
 readonly string root;readonly NotifyIcon tray;readonly System.Windows.Forms.Timer timer;readonly EventWaitHandle open,stop;IntPtr job;bool closing;int pending;int ticks;bool checking;string lastIndicator="";ToolStripMenuItem updateAction;string updateShown="";bool updateBalloon;ToolStripMenuItem statusAction;Icon currentIcon;
 bool approvalBusy=false;bool approvalTip,promptBusy;readonly System.Collections.Generic.HashSet<string> approvalSeen=new System.Collections.Generic.HashSet<string>();
 static string Key(string root){using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(root.ToUpperInvariant()))).Replace("-","").Substring(0,24);}
 static string Language(string root){try{return File.ReadAllText(Path.Combine(root,".tools","setup","language.txt")).Trim();}catch{return System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?"ru":"en";}}
 string L(string k){return EmberBrand.L(k,Language(root));}
 [STAThread] static int Main(string[] args){
  Application.EnableVisualStyles();
  string root=Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory).TrimEnd(Path.DirectorySeparatorChar);
  try{
   int run=Array.IndexOf(args,"--uninstall-run");
   if(run>=0&&run+1<args.Length){string target=Path.GetFullPath(args[run+1]).TrimEnd(Path.DirectorySeparatorChar);return EmberUninstall.Run(target,Language(target));}
   if(Array.IndexOf(args,"--uninstall")>=0)return EmberUninstall.Start(root);
  }catch(Exception e){MessageBox.Show(e.Message,"Ember Video");return 1;}
  string key="Local\\EmberVideo_"+Key(root);
  bool first;
  using(var mutex=new Mutex(true,key,out first))
  using(var o=new EventWaitHandle(false,EventResetMode.AutoReset,key+"_open"))
  using(var s=new EventWaitHandle(false,EventResetMode.AutoReset,key+"_stop")){
   bool quit=Array.IndexOf(args,"--exit")>=0;
   if(!first){if(quit){s.Set();try{if(mutex.WaitOne(30000))mutex.ReleaseMutex();else return 1;}catch(AbandonedMutexException){mutex.ReleaseMutex();}}else o.Set();return 0;}
   if(quit)return 0;
   try{using(var ctx=new EmberTray(root,o,s))Application.Run(ctx);return 0;}catch(Exception e){MessageBox.Show(e.Message,"Ember Video");return 1;}
  }
 }
 EmberTray(string r,EventWaitHandle o,EventWaitHandle s){
  root=r;open=o;stop=s;
  job=CreateJobObject(IntPtr.Zero,null);
  if(job==IntPtr.Zero)throw new System.ComponentModel.Win32Exception();
  try{
   Extended limit=new Extended();limit.basic.flags=0x2000|0x800; // KILL_ON_JOB_CLOSE plus BREAKAWAY_OK, needed only by the updater installer
   if(!SetInformationJobObject(job,9,ref limit,(uint)Marshal.SizeOf(typeof(Extended))))throw new System.ComponentModel.Win32Exception();
   if(Directory.Exists(Path.Combine(root,".tools","services"))&&Directory.GetFiles(Path.Combine(root,".tools","services"),"video_*.json").Length>0)StopExisting(false);
   StartPanel();
  }catch{CloseHandle(job);job=IntPtr.Zero;throw;}
  tray=new NotifyIcon();tray.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);tray.Text="Ember Video "+Version();tray.Visible=true;
  var menu=new ContextMenuStrip();menu.Items.Add("Ember Video "+Version()).Enabled=false;menu.Items.Add(L("open"),null,delegate{RequestOpen();});statusAction=new ToolStripMenuItem(L("connection_unknown")){Enabled=false};menu.Items.Add(statusAction);menu.Items.Add(L("update_check"),null,delegate{UpdateCheck();});updateAction=new ToolStripMenuItem(L("update_install")){Enabled=false};updateAction.Click+=delegate{InstallUpdate();};menu.Items.Add(updateAction);
  menu.Items.Add(L("prompt_copy"),null,delegate{CopyPrompt();});
  menu.Items.Add(L("oauth_approve"),null,delegate{ApproveConnection();});
  menu.Items.Add(L("uninstall_menu"),null,delegate{try{EmberUninstall.Start(root);}catch(Exception e){MessageBox.Show(e.Message,"Ember Video");}});
  menu.Items.Add(L("exit"),null,delegate{Shutdown(true);});tray.ContextMenuStrip=menu;
  tray.DoubleClick+=delegate{RequestOpen();};
  tray.BalloonTipClicked+=delegate{if(updateBalloon)OpenUpdates();else if(approvalTip)ApproveConnection();};
  timer=new System.Windows.Forms.Timer();timer.Interval=300;
  timer.Tick+=delegate{if(stop.WaitOne(0)){Shutdown(false);return;}if(open.WaitOne(0))RequestOpen();
   if(++ticks%20==0)PollApprovals();if(ticks%100==0)RefreshIndicator();if(pending>0){pending--;if(PanelReady()){pending=0;Process.Start(new ProcessStartInfo("http://127.0.0.1:8892/"){UseShellExecute=true});}else if(pending==0)MessageBox.Show(L("panel_error"),"Ember Video");}};
  timer.Start();RequestOpen();
 }
 void StopExisting(bool force){
  string py=Path.Combine(root,".venv","Scripts","python.exe"),script=Path.Combine(root,"ember_video","manage.py");
  if(!File.Exists(py)||!File.Exists(script))throw new FileNotFoundException(py);
  string log=Path.Combine(root,".tools","services","tray-lifecycle.log");
  Directory.CreateDirectory(Path.GetDirectoryName(log));
  var info=new ProcessStartInfo(py,"\""+script+"\" "+(force?"shutdown":"stop")){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true};
  using(var p=Process.Start(info)){
   var output=p.StandardOutput.ReadToEndAsync();var errors=p.StandardError.ReadToEndAsync();
   if(!p.WaitForExit(25000)){try{p.Kill();}catch{}throw new IOException(L("service_stop_error"));}
   File.AppendAllText(log,DateTime.Now.ToString("o")+Environment.NewLine+output.GetAwaiter().GetResult()+Environment.NewLine+errors.GetAwaiter().GetResult()+Environment.NewLine);
   if(p.ExitCode!=0)throw new IOException(L("service_stop_error"));
  }
 }
 void StartPanel(){
  string py=Path.Combine(root,".venv","Scripts","python.exe"), script=Path.Combine(root,"ember_video","manage.py");
  if(!File.Exists(py))throw new FileNotFoundException(py);
  // Suspended child joins the job before it can spawn any descendant.
  Startup st=new Startup();st.cb=(uint)Marshal.SizeOf(typeof(Startup));PI p;
  var cmd=new StringBuilder("\""+py+"\" \""+script+"\" open --no-browser");
  if(!CreateProcess(py,cmd,IntPtr.Zero,IntPtr.Zero,false,SUSPENDED|NO_WINDOW,IntPtr.Zero,root,ref st,out p))throw new System.ComponentModel.Win32Exception();
  try{if(!AssignProcessToJobObject(job,p.process)){TerminateProcess(p.process,1);throw new System.ComponentModel.Win32Exception();}if(ResumeThread(p.thread)==0xffffffff){TerminateProcess(p.process,1);throw new System.ComponentModel.Win32Exception();}}
  finally{CloseHandle(p.thread);CloseHandle(p.process);}
 }
 bool PanelReady(){
  // Require this installation's panel receipt and its PID to be a member of this job.
  try{
   string path=Path.Combine(root,".tools","services","video_panel.json");
   string data=File.ReadAllText(path);
   var m=System.Text.RegularExpressions.Regex.Match(data,"\"pid\"\\s*:\\s*(\\d+)");
   if(!m.Success)return false;
   using(var p=Process.GetProcessById(Int32.Parse(m.Groups[1].Value))){bool member;if(!IsProcessInJob(p.Handle,job,out member)||!member)return false;}
   var req=(System.Net.HttpWebRequest)System.Net.WebRequest.Create("http://127.0.0.1:8892/status");req.Timeout=250;
   using(var response=req.GetResponse())return true;
  }catch{return false;}
 }
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool IsProcessInJob(IntPtr p,IntPtr j,out bool member);
 string Version(){try{return File.ReadAllText(Path.Combine(root,"VERSION")).Trim();}catch{return "unknown";}}
 static string ReadHttp(string endpoint,bool post){
  var req=(System.Net.HttpWebRequest)System.Net.WebRequest.Create("http://127.0.0.1:8892/"+endpoint);
  req.Timeout=3500;req.ReadWriteTimeout=3500;
  if(post){req.Method="POST";req.ContentType="application/json";req.Headers["X-Ember-Request"]="1";using(var writer=new StreamWriter(req.GetRequestStream()))writer.Write("{}");}
  using(var reply=req.GetResponse())using(var reader=new StreamReader(reply.GetResponseStream()))return reader.ReadToEnd();
 }
 static string Field(string data,string name){
  var m=System.Text.RegularExpressions.Regex.Match(data,"\""+System.Text.RegularExpressions.Regex.Escape(name)+"\"\\s*:\\s*\"([^\"]*)\"");
  return m.Success?m.Groups[1].Value:"";
 }
 static bool Flag(string data,string name){
  return System.Text.RegularExpressions.Regex.IsMatch(data,"\""+System.Text.RegularExpressions.Regex.Escape(name)+"\"\\s*:\\s*true");
 }

 async void PollApprovals(){
  if(approvalBusy||closing)return;approvalBusy=true;
  try{
   string data=await System.Threading.Tasks.Task.Run(()=>ReadHttp("oauth-pending",false));
   string id=Field(data,"id");
   if(id.Length>0&&approvalSeen.Add(id)){
    updateBalloon=false;approvalTip=true;tray.ShowBalloonTip(10000,L("oauth_request"),L("oauth_notification"),ToolTipIcon.Info);
    ApproveConnection();
   }
  }catch{}finally{approvalBusy=false;}
 }
 // Spark writes the text from this installation, so it names the tools Ember has now. No service is needed.
 string ReadPrompt(){
  string py=Path.Combine(root,".venv","Scripts","python.exe"),script=Path.Combine(root,"spark.py");
  if(!File.Exists(py)||!File.Exists(script))throw new FileNotFoundException(script);
  var info=new ProcessStartInfo(py,"-B -X utf8 \""+script+"\" --root \""+root+"\" prompt"){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
  using(var p=Process.Start(info)){
   var output=p.StandardOutput.ReadToEndAsync();var errors=p.StandardError.ReadToEndAsync();
   if(!p.WaitForExit(60000)){try{p.Kill();}catch{}throw new IOException("timeout");}
   string text=output.GetAwaiter().GetResult();
   if(p.ExitCode!=0||text.Trim().Length==0)throw new IOException(errors.GetAwaiter().GetResult());
   return text;
  }
 }
 async void CopyPrompt(){
  if(promptBusy||closing)return;promptBusy=true;
  try{
   string text=await System.Threading.Tasks.Task.Run(()=>ReadPrompt());
   if(closing)return;
   Clipboard.SetDataObject(text,true,10,200); // another program can hold the clipboard for a moment
   approvalTip=false;updateBalloon=false;tray.ShowBalloonTip(8000,L("prompt_copied"),L("prompt_copied_note"),ToolTipIcon.Info);
  }catch(Exception){if(!closing)MessageBox.Show(L("prompt_error"),"Ember Video");}
  finally{promptBusy=false;}
 }
 void ApproveConnection(){
  if(closing)return;
  using(var form=new Form{Text=L("oauth_request"),Width=540,Height=320,StartPosition=FormStartPosition.CenterScreen,TopMost=true,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false}){
   var note=new Label{Left=18,Top=15,Width=490,Height=80,Text=L("oauth_code_note")};
   var input=new TextBox{Left=18,Top=105,Width=485,MaxLength=32};
   var approve=new Button{Left=18,Top=160,Width=150,Height=38,Text=L("oauth_allow")};
   var deny=new Button{Left=180,Top=160,Width=150,Height=38,Text=L("oauth_deny")};
   var status=new Label{Left=18,Top=210,Width=490,Height=50};
   form.Controls.AddRange(new Control[]{note,input,approve,deny,status});
   Action<bool> decide=async delegate(bool allow){
    string code=input.Text.Trim().Replace("-","").Replace(" ","").ToUpperInvariant();
    if(!System.Text.RegularExpressions.Regex.IsMatch(code,"^[0-9A-F]{12}$")){status.Text=L("oauth_invalid");return;}
    approve.Enabled=false;deny.Enabled=false;
    try{
     string waiting=await System.Threading.Tasks.Task.Run(()=>PostDecision(code,allow,true));
     // The local form displays client and callback before the final decision.
     if(MessageBox.Show(DecodeField(waiting,"client_name_base64")+"\r\n"+DecodeField(waiting,"redirect_uri_base64")+"\r\n\r\n"+L(allow?"oauth_confirm":"oauth_deny_confirm"),"Ember Video",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
     await System.Threading.Tasks.Task.Run(()=>PostDecision(code,allow));
     MessageBox.Show(L("oauth_done"),"Ember Video");form.Close();
    }catch{status.Text=L("oauth_invalid");}finally{if(!form.IsDisposed){approve.Enabled=true;deny.Enabled=true;}}
   };
   approve.Click+=delegate{decide(true);};deny.Click+=delegate{decide(false);};
   form.ShowDialog();
  }
 }
 static string DecodeField(string data,string name){
  return Encoding.UTF8.GetString(Convert.FromBase64String(Field(data,name)));
 }
 static string PostDecision(string code,bool allow,bool preview=false){
  var req=(System.Net.HttpWebRequest)System.Net.WebRequest.Create("http://127.0.0.1:8892/"+(preview?"oauth-preview":"oauth-decision"));
  req.Timeout=5000;req.ReadWriteTimeout=5000;req.Method="POST";req.ContentType="application/json";req.Headers["X-Ember-Request"]="1";
  using(var writer=new StreamWriter(req.GetRequestStream()))writer.Write("{\"code\":\""+code+"\",\"allow\":"+(allow?"true":"false")+"}");
  using(var reply=req.GetResponse())using(var reader=new StreamReader(reply.GetResponseStream()))return reader.ReadToEnd();
 }

 void UpdateCheck(){
  if(checking||closing)return;
  System.Threading.Tasks.Task.Run(()=>{try{ReadHttp("update-check",true);}catch{}})
   .ContinueWith(delegate{if(!closing&&tray!=null)try{tray.ContextMenuStrip.BeginInvoke(new Action(delegate{RefreshIndicator();}));}catch{}});
 }
 void OpenUpdates(){try{Process.Start(new ProcessStartInfo("http://127.0.0.1:8892/#updates"){UseShellExecute=true});}catch{}}
 void InstallUpdate(){
  if(MessageBox.Show(L("update_confirm"),"Ember Video",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
  System.Threading.Tasks.Task.Run(()=>{
   try{string stage=ReadHttp("update-stage",true);if(Field(stage,"status")!="staged")throw new IOException("Update could not be staged");string installed=ReadHttp("update-install",true);if(Field(installed,"status")!="installer_started")throw new IOException("Update installer could not be opened");}
   catch(Exception e){try{BeginInvokeError(e.GetType().Name);}catch{}}
  });
 }
 void BeginInvokeError(string message){
  if(tray.ContextMenuStrip!=null)tray.ContextMenuStrip.BeginInvoke(new Action(delegate{MessageBox.Show(message,"Ember Video");}));
 }
 Icon BrandedIcon(string state){
  using(var art=EmberBrand.IconArt(32)){
   using(var g=Graphics.FromImage(art)){
    Color color=state=="update"?Color.FromArgb(214,38,53):state=="warning"?Color.FromArgb(240,149,30):state=="ok"?Color.FromArgb(35,172,82):Color.Gray;
    int size=state=="update"?17:11;g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
    using(var paint=new SolidBrush(color)){g.FillEllipse(Brushes.White,31-size-1,31-size-1,size+1,size+1);g.FillEllipse(paint,31-size,31-size,size-1,size-1);}
   }
   IntPtr handle=art.GetHicon();
   try{using(var temp=Icon.FromHandle(handle))return (Icon)temp.Clone();}
   finally{DestroyIcon(handle);}
  }
 }
 [DllImport("user32.dll",SetLastError=true)]static extern bool DestroyIcon(IntPtr handle);
 async void RefreshIndicator(){
  if(checking||closing)return;checking=true;
  try{
   var result=await System.Threading.Tasks.Task.Run(()=>{
    try{
     string state=Field(ReadHttp("connection-summary",false),"state");
     string update=ReadHttp("update-status",false);
     return new[]{state,Field(update,"signal"),Field(update,"version")};
    }catch{return new[]{"unknown","unknown",""};}
   });
   if(closing)return;
   string connection=result[0],updates=result[1];
   // Red always means a new version. Green needs both a working connection and a successful update check.
   string iconState=updates=="new"?"update":connection=="error"||connection=="warning"?"warning":connection=="ok"&&updates=="current"?"ok":"unknown";
   if(iconState!=lastIndicator){var old=currentIcon;currentIcon=BrandedIcon(iconState);tray.Icon=currentIcon;lastIndicator=iconState;if(old!=null)old.Dispose();}
   string tip="Ember Video "+Version()+" | "+L("connection_"+connection);
   tip+=" | "+L(updates=="new"?"update_available":updates=="current"?"update_current":"update_unknown");
   tray.Text=tip.Length>63?tip.Substring(0,63):tip;
   if(statusAction!=null)statusAction.Text=L("connection_"+connection);
   if(updateAction!=null){updateAction.Enabled=updates=="new";updateAction.Text=updates=="new"?L("update_install")+" "+result[2]:L(updates=="current"?"update_current":"update_unknown");updateAction.ForeColor=updates=="new"?Color.FromArgb(200,30,45):SystemColors.ControlText;}
   if(updates=="new"&&updateShown!=result[2]){updateShown=result[2];updateBalloon=true;tray.ShowBalloonTip(10000,L("update_available"),"Ember Video "+result[2],ToolTipIcon.Info);}
  }finally{checking=false;}
 }
 void RequestOpen(){pending=80;}
 void Shutdown(bool confirm){
  if(closing)return;
  if(confirm&&MessageBox.Show(L("confirm_exit"),"Ember Video",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
  closing=true;timer.Stop();
  // Closing the job terminates all owned service trees, including background workers.
  if(job!=IntPtr.Zero){TerminateJobObject(job,0);CloseHandle(job);job=IntPtr.Zero;}
  try{StopExisting(true);}catch(Exception ex){MessageBox.Show(ex.Message,"Ember Video");}
  tray.Visible=false;ExitThread();
 }
 protected override void Dispose(bool disposing){if(job!=IntPtr.Zero){CloseHandle(job);job=IntPtr.Zero;}if(disposing){timer.Dispose();tray.Dispose();if(currentIcon!=null)currentIcon.Dispose();}base.Dispose(disposing);}
}
static class EmberUninstall {
 const string RegistryPath=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\EmberVideo";
 // Generated by setup. Voices, trainings, projects, settings and unknown files are never in this list.
 static readonly string[] Programs={".venv",".tools/python312",".tools/cache",".tools/setup",
  ".tools/voice/venv",".tools/voice/espeech-venv",".tools/voice/qwen-venv",".tools/voice/cosyvoice-venv",".tools/voice/enhance-venv",".tools/voice/dubbing-venv",
  ".tools/voice/cosyvoice-source",".tools/voice/resemble-source",".tools/voice/resemble-runtime",".tools/voice/source",".tools/voice/pip-cache",".tools/voice/cache",".tools/voice/tmp",
  ".tools/i2v/venv",".tools/i2v/source",".tools/cutout/venv"};
 static readonly string[] Models={".tools/voice/models",".tools/i2v",".tools/t2i",".tools/visual",".tools/cutout"};
 static readonly string[] AppFolders={"app","assets","docs","ember_video","examples","requirements-windows","scripts","tests",".github"};
 // What the user can choose to delete. All also clears the rest of .tools.
 const int Voices=1,Training=2,Projects=4,Settings=8,ModelFiles=16,All=32|31;
 class Kind {public int Flag;public string Key;public string[] Folders,Files;}
 // Files are name patterns directly inside a folder. Anything not named here is kept unless All is chosen.
 static readonly Kind[] Kinds={
  new Kind{Flag=Voices,Key="uninstall_voices",Folders=new[]{".tools/voice/voices",".tools/voice/designs",".tools/voice/presets",".tools/voice/uploads"},Files=new string[0]},
  new Kind{Flag=Training,Key="uninstall_training",Folders=new[]{".tools/voice/training"},Files=new string[0]},
  new Kind{Flag=Projects,Key="uninstall_projects",Folders=new[]{".tools/ember-video/projects",".tools/ember-video/media",".tools/ember-video/jobs",".tools/ember-video/activity",".tools/ember-video/chat-recovery",".tools/voice/jobs",".tools/voice/batches",Before},Files=new string[0]},
  new Kind{Flag=Settings,Key="uninstall_settings",Folders=new[]{".tools/services",".tools/ember-video/diagnostics",".tools/ember-video/word-avoidance-history",Before},
   Files=new[]{".tools/voice/*.json",".tools/voice/*.log",".tools/ember-video/*.json",".tools/ember-video/*.key",".tools/ember-video/*.sqlite",".tools/ember-video/*.sqlite-*",".tools/setup/attempt-options.json",".env"}},
  new Kind{Flag=ModelFiles,Key="uninstall_models",Folders=Models,Files=new string[0]}};
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFile(string path,uint access,uint share,IntPtr security,uint mode,uint flags,IntPtr template);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern uint GetFinalPathNameByHandle(Microsoft.Win32.SafeHandles.SafeFileHandle handle,StringBuilder path,uint size,uint flags);
 static string Final(string path){
  using(var handle=CreateFile(path,0,7,IntPtr.Zero,3,0x02000000,IntPtr.Zero)){
   if(handle.IsInvalid)return null;
   var text=new StringBuilder(1024);uint length=GetFinalPathNameByHandle(handle,text,1024,0);
   return length==0||length>=1024?null:text.ToString();
  }
 }
 // Setup keeps projects, media and accounts in AppData and leaves a link in .tools. Only a link to exactly that folder is followed.
 const string Media=".tools/ember-video",Before=".tools/ember-video-before-appdata";
 static string DataHome(string root){
  string link=Path.Combine(root,".tools","ember-video"),home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"EmberVideo","data");
  if(Link(Path.Combine(root,".tools"))||!Link(link)||!Directory.Exists(home)||Link(home))return null;
  string leads=Final(link);
  return leads!=null&&String.Equals(leads,Final(home),StringComparison.OrdinalIgnoreCase)?home:null;
 }
 // Where a relative path really starts, and what is left of it.
 static string Base(string root,ref string relative){
  if(relative!=Media&&!relative.StartsWith(Media+"/",StringComparison.Ordinal))return root;
  string home=DataHome(root);if(home==null)return root;
  relative=relative.Substring(Media.Length).TrimStart('/');return home;
 }
 static string Full(string root,string relative){root=Base(root,ref relative);return relative.Length==0?root:Path.Combine(root,relative.Replace('/','\\'));}
 static bool Link(string path){try{return (File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0;}catch{return false;}}
 static bool Valid(string root){
  return root.Length>3&&!root.StartsWith(@"\\")&&root.IndexOfAny(new[]{'%','"'})<0&&!String.Equals(Path.GetPathRoot(root).TrimEnd('\\'),root,StringComparison.OrdinalIgnoreCase)
   &&File.Exists(Path.Combine(root,"EmberTray.exe"))&&File.Exists(Path.Combine(root,"ember_video","manage.py"))&&File.Exists(Path.Combine(root,"VERSION"));
 }
 // A running program cannot delete its own folder, so a copy in the temporary folder does the work.
 public static int Start(string root){
  string dir=Path.Combine(Path.GetTempPath(),"EmberVideo-uninstall-"+Guid.NewGuid().ToString("N"));
  Directory.CreateDirectory(dir);string copy=Path.Combine(dir,"EmberUninstall.exe");
  File.Copy(Application.ExecutablePath,copy);
  Process.Start(new ProcessStartInfo(copy,"--uninstall-run \""+root+"\""){UseShellExecute=false,WorkingDirectory=dir});
  return 0;
 }
 static int Command(string file,string arguments,int timeout){
  using(var p=Process.Start(new ProcessStartInfo(file,arguments){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Path.GetTempPath()})){
   if(!p.WaitForExit(timeout))return -1;
   return p.ExitCode;
  }
 }
 static void DeleteFolder(string root,string relative){
  root=Base(root,ref relative);if(relative.Length==0)return;
  string path=Path.Combine(root,relative.Replace('/','\\'));
  if(!Directory.Exists(path))return;
  // Never reach through a link into a folder outside this installation.
  for(string up=Path.GetDirectoryName(path);up.Length>root.Length;up=Path.GetDirectoryName(up))if(Link(up))return;
  if(Link(path)){Directory.Delete(path);return;}
  Command(Path.Combine(Environment.SystemDirectory,"cmd.exe"),"/d /c rd /s /q \"\\\\?\\"+path+"\"",3600000);
 }
 // The first link on the way from the installation to a path, or null. Data behind it is never touched.
 static string LinkOn(string root,string relative){
  root=Base(root,ref relative);if(relative.Length==0)return null;
  string path=root;
  foreach(string part in relative.Split('/')){path=Path.Combine(path,part);if(Link(path))return path;}
  return null;
 }
 static List<string> Matches(string root,string pattern){
  int cut=pattern.LastIndexOf('/');string folder=cut<0?"":pattern.Substring(0,cut),dir=Full(root,folder);
  var found=new List<string>();
  if(Directory.Exists(dir)&&(cut<0||LinkOn(root,folder)==null))found.AddRange(Directory.GetFiles(dir,pattern.Substring(cut+1)));
  return found;
 }
 static void DeleteFiles(string root,Kind kind){
  foreach(string pattern in kind.Files)foreach(string file in Matches(root,pattern))
   try{File.SetAttributes(file,FileAttributes.Normal);File.Delete(file);}catch(IOException){}catch(UnauthorizedAccessException){}
 }
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] struct Found {
  public uint attributes;public System.Runtime.InteropServices.ComTypes.FILETIME created,accessed,written;public uint high,low,a,b;
  [MarshalAs(UnmanagedType.ByValTStr,SizeConst=260)] public string name;[MarshalAs(UnmanagedType.ByValTStr,SizeConst=14)] public string alternate;}
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern IntPtr FindFirstFile(string path,out Found data);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool FindNextFile(IntPtr handle,out Found data);
 [DllImport("kernel32.dll")] static extern bool FindClose(IntPtr handle);
 // Bytes in a category. Long paths work and links are not followed.
 static long Measure(string root,Kind kind,Func<bool> cancelled){
  long total=0;var pending=new Stack<string>();
  foreach(string folder in kind.Folders)if(LinkOn(root,folder)==null)pending.Push("\\\\?\\"+Full(root,folder));
  while(pending.Count>0&&!cancelled()){
   string dir=pending.Pop();Found f;IntPtr handle=FindFirstFile(dir+"\\*",out f);
   if(handle==new IntPtr(-1))continue;
   try{do{
    if(f.name=="."||f.name=="..")continue;
    if((f.attributes&(uint)FileAttributes.Directory)==0)total+=((long)f.high<<32)|f.low;
    else if((f.attributes&(uint)FileAttributes.ReparsePoint)==0)pending.Push(dir+"\\"+f.name);
   }while(!cancelled()&&FindNextFile(handle,out f));}finally{FindClose(handle);}
  }
  foreach(string pattern in kind.Files)foreach(string file in Matches(root,pattern))try{total+=new FileInfo(file).Length;}catch(IOException){}
  return total;
 }
 static bool Present(string root,Kind kind){
  foreach(string folder in kind.Folders)if(LinkOn(root,folder)==null&&Directory.Exists(Full(root,folder)))return true;
  foreach(string pattern in kind.Files)if(Matches(root,pattern).Count>0)return true;
  return false;
 }
 static string Size(long bytes,Func<string,string> L){
  string[] units=L("uninstall_units").Split(' ');double value=bytes;int unit=0;
  while(value>=1024&&unit<units.Length-1){value/=1024;unit++;}
  return value.ToString(unit==0||value>=100?"0":"0.0")+" "+units[unit];
 }
 // For example ".tools\voice: voices, designs". Only folders and files that exist here are named.
 static string Places(string root,Kind kind){
  var parents=new List<string>();var names=new Dictionary<string,List<string>>();
  var all=new List<string>();
  foreach(string folder in kind.Folders)if(LinkOn(root,folder)==null&&Directory.Exists(Full(root,folder)))all.Add(folder);
  foreach(string pattern in kind.Files)if(Matches(root,pattern).Count>0)all.Add(pattern);
  if(all.Count==0)all.Add(kind.Folders[0]);
  foreach(string item in all){
   int cut=item.LastIndexOf('/');string parent=cut<0?"":item.Substring(0,cut).Replace('/','\\');
   if(!names.ContainsKey(parent)){names[parent]=new List<string>();parents.Add(parent);}
   names[parent].Add(item.Substring(cut+1));
  }
  var text=new List<string>();string home=DataHome(root),media=Media.Replace('/','\\');
  foreach(string parent in parents)text.Add((parent.Length==0?"":(home!=null&&parent==media?home:parent)+(names[parent].Count==1?"\\":": "))+String.Join(", ",names[parent].ToArray()));
  return String.Join("; ",text.ToArray());
 }
 static bool Inside(string path,string folder){return (path+"\\").StartsWith(folder+"\\",StringComparison.OrdinalIgnoreCase);}
 // Folders the user selected in library-paths.json and links that lead elsewhere, with the reason they stay.
 static string Stays(string root,int data,Func<string,string> L){
  var lines=new List<string>();var engines=new List<string>();
  string saved=Path.Combine(root,".tools","voice","library-paths.json");
  try{if(File.Exists(saved))foreach(System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(File.ReadAllText(saved),"\"([\\w-]+)\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"")){
   string path=System.Text.RegularExpressions.Regex.Unescape(m.Groups[2].Value).Replace('/','\\').TrimEnd('\\'),kind=m.Groups[1].Value;
   bool own=data==All&&Inside(path,Path.Combine(root,".tools"));
   foreach(Kind k in Kinds)foreach(string folder in k.Folders)own=own||Inside(path,Path.Combine(root,folder.Replace('/','\\')));
   if(path.Length==0||own)continue;
   if(kind=="voices"||kind=="training")lines.Add(String.Format(L("uninstall_"+kind+"_outside"),path));
   else if(!engines.Contains(path))engines.Add(path);
  }}catch(IOException){}catch(UnauthorizedAccessException){}catch(ArgumentException){}
  if(engines.Count>0)lines.Add(String.Format(L("uninstall_engines_outside"),String.Join("; ",engines.ToArray())));
  var links=new List<string>();
  foreach(Kind k in Kinds)foreach(string folder in k.Folders){string link=LinkOn(root,folder);if(link!=null&&!links.Contains(link))links.Add(link);}
  if(links.Count>0)lines.Add(String.Format(L("uninstall_link_outside"),String.Join("; ",links.ToArray())));
  return String.Join("\r\n",lines.ToArray());
 }
 // The question before voices, trainings, projects or settings are deleted, or null when none are.
 static string Question(string root,int data,long[] sizes,Func<string,string> L){
  if((data&(Voices|Training|Projects|Settings))==0)return null;
  var text=new StringBuilder(L("uninstall_confirm")+"\r\n"+root+"\r\n");bool any=data==All;
  for(int i=0;i<Kinds.Length;i++)if((data&Kinds[i].Flag)!=0&&Present(root,Kinds[i])){
   any=any||Kinds[i].Flag!=ModelFiles;
   text.Append("\r\n\u2022 "+L(Kinds[i].Key)+(sizes[i]>=0?" \u2014 "+Size(sizes[i],L):"")+"\r\n   "+Places(root,Kinds[i]));
  }
  if(!any)return null;
  if(data==All)text.Append("\r\n\u2022 "+L("uninstall_rest"));
  if((data&Training)!=0&&(data&Voices)==0&&Present(root,Kinds[1]))text.Append("\r\n\r\n"+L("uninstall_trained_warning"));
  return text.Append("\r\n\r\n"+L("uninstall_continue")).ToString();
 }
 static void Prune(string path){
  if(!Directory.Exists(path)||Link(path))return;
  foreach(string child in Directory.GetDirectories(path))Prune(child);
  if(Directory.GetFileSystemEntries(path).Length==0)try{Directory.Delete(path);}catch(IOException){}catch(UnauthorizedAccessException){}
 }
 static void Shortcuts(string root){
  foreach(var special in new[]{Environment.SpecialFolder.Desktop,Environment.SpecialFolder.Programs}){
   string link=Path.Combine(Environment.GetFolderPath(special),"Start Ember Video.lnk");
   if(!File.Exists(link))continue;
   try{
    var type=Type.GetTypeFromProgID("WScript.Shell");object shell=Activator.CreateInstance(type);
    object item=type.InvokeMember("CreateShortcut",System.Reflection.BindingFlags.InvokeMethod,null,shell,new object[]{link});
    string target=Convert.ToString(item.GetType().InvokeMember("TargetPath",System.Reflection.BindingFlags.GetProperty,null,item,null));
    if(String.Equals(target,Path.Combine(root,"EmberTray.exe"),StringComparison.OrdinalIgnoreCase))File.Delete(link);
   }catch{}
  }
 }
 static void Remove(string root,int data,Action<string> show){
  string tray=Path.Combine(root,"EmberTray.exe"),py=Path.Combine(root,".venv","Scripts","python.exe");
  show("uninstall_stopping");
  if(Command(tray,"--exit",45000)!=0)throw new IOException("service_stop_error");
  if(File.Exists(py)&&Command(py,"\""+Path.Combine(root,"ember_video","manage.py")+"\" shutdown",45000)!=0)throw new IOException("service_stop_error");
  show("uninstall_removing");
  string options=Path.Combine(root,".tools","setup","attempt-options.json");
  byte[] remembered=File.Exists(options)&&(data&Settings)==0?File.ReadAllBytes(options):null;
  // Files that setup wrote, by the list it saved. Older installations have no list.
  string list=Path.Combine(root,".tools","setup","installed-files.txt");
  if(File.Exists(list))foreach(string line in File.ReadAllLines(list)){
   string relative=line.Trim().Replace('/','\\');
   if(relative.Length==0||relative.Contains("..")||Path.IsPathRooted(relative)||relative.StartsWith(".tools",StringComparison.OrdinalIgnoreCase))continue;
   string file=Path.Combine(root,relative);bool linked=false;
   for(string up=Path.GetDirectoryName(file);up.Length>root.Length;up=Path.GetDirectoryName(up))linked=linked||Link(up);
   if(linked||!File.Exists(file))continue;
   try{File.SetAttributes(file,FileAttributes.Normal);File.Delete(file);}catch(IOException){}catch(UnauthorizedAccessException){}
  }
  foreach(string folder in AppFolders)if(Directory.Exists(Path.Combine(root,folder))&&!Link(Path.Combine(root,folder)))
   foreach(string cache in Directory.GetDirectories(Path.Combine(root,folder),"__pycache__",SearchOption.AllDirectories))DeleteFolder(root,cache.Substring(root.Length+1));
  foreach(string folder in Programs)DeleteFolder(root,folder);
  // The next setup then recognises the folder and offers the same choices.
  if(remembered!=null&&LinkOn(root,".tools/setup")==null){Directory.CreateDirectory(Path.GetDirectoryName(options));File.WriteAllBytes(options,remembered);}
  foreach(Kind kind in Kinds)if((data&kind.Flag)!=0){foreach(string folder in kind.Folders)DeleteFolder(root,folder);DeleteFiles(root,kind);}
  if(data==All){
   // Removing .tools removes only the link, so the folder it leads to is deleted by its own path.
   string home=DataHome(root);
   if(home!=null){string parent=Path.GetDirectoryName(home);DeleteFolder(parent,Path.GetFileName(home));}
   DeleteFolder(root,".tools");
  }
  if(File.Exists(tray))File.Delete(tray);
  Shortcuts(root);
  using(var key=Microsoft.Win32.Registry.CurrentUser.OpenSubKey(RegistryPath)){
   if(key!=null&&String.Equals(Convert.ToString(key.GetValue("InstallLocation")).TrimEnd('\\'),root,StringComparison.OrdinalIgnoreCase)){key.Close();Microsoft.Win32.Registry.CurrentUser.DeleteSubKeyTree(RegistryPath,false);}
  }
  foreach(string folder in AppFolders)Prune(Path.Combine(root,folder));
  Prune(Path.Combine(root,".tools"));
  if(Directory.Exists(root)&&Directory.GetFileSystemEntries(root).Length==0)Directory.Delete(root);
 }
 // result[0] becomes 0 after a finished removal.
 static Form Dialog(string root,string language,int[] result){
  Func<string,string> L=k=>EmberBrand.L(k,language);
  const int Wide=620;int y=16;bool working=false,cancelled=false,changing=false;
  var form=new Form{Text=L("uninstall_title"),StartPosition=FormStartPosition.CenterScreen,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false,Font=new Font("Segoe UI",10)};
  var small=new Font("Segoe UI",8.5f);var tips=new ToolTip();form.Disposed+=delegate{small.Dispose();tips.Dispose();};
  Func<string,Font,int> tall=(text,font)=>TextRenderer.MeasureText(text,font,new Size(Wide-10,0),TextFormatFlags.WordBreak|TextFormatFlags.TextBoxControl).Height+6;
  string intro=L("uninstall_note")+"\r\n"+root;
  var note=new Label{Left=20,Top=y,Width=Wide,Height=tall(intro,form.Font),Text=intro};form.Controls.Add(note);y=note.Bottom+8;
  var modes=new RadioButton[3];string[] names={"uninstall_program_only","uninstall_everything","uninstall_choose"};
  for(int i=0;i<3;i++){modes[i]=new RadioButton{Left=20,Top=y,Width=Wide,Height=26,Text=L(names[i]),Checked=i==0};y+=28;}
  // The rows have their own container, so the choices above stay one radio group.
  var rows=new Panel{Left=20,Top=y+4,Width=Wide,Height=Kinds.Length*44};y=rows.Bottom+6;
  var boxes=new CheckBox[Kinds.Length];var totals=new Label[Kinds.Length];var chosen=new bool[Kinds.Length];var sizes=new long[Kinds.Length];
  for(int i=0;i<Kinds.Length;i++){
   int n=i;string places=Places(root,Kinds[i]);sizes[i]=-1;
   boxes[i]=new CheckBox{Left=20,Top=i*44,Width=450,Height=24,Text=L(Kinds[i].Key),Enabled=false};
   totals[i]=new Label{Left=475,Top=i*44+2,Width=Wide-475,Height=22,TextAlign=ContentAlignment.TopRight,Text=L("uninstall_measuring")};
   var place=new Label{Left=38,Top=i*44+23,Width=Wide-38,Height=18,Font=small,ForeColor=SystemColors.GrayText,AutoEllipsis=true,UseMnemonic=false,Text=places};
   tips.SetToolTip(place,places);rows.Controls.AddRange(new Control[]{boxes[i],totals[i],place});
   boxes[i].CheckedChanged+=delegate{if(!changing)chosen[n]=boxes[n].Checked;};
  }
  form.Controls.AddRange(modes);form.Controls.Add(rows);
  string outside=Stays(root,0,L);
  var stays=new Label{Left=20,Top=y,Width=Wide,Height=outside.Length==0?0:Math.Min(230,tall(outside,form.Font)),AutoEllipsis=true,UseMnemonic=false,Text=outside};y=stays.Bottom+6;tips.SetToolTip(stays,outside);
  var status=new Label{Left=20,Top=y,Width=Wide,Height=44,UseMnemonic=false};y=status.Bottom+6;
  var go=new Button{Left=20,Top=y,Width=200,Height=38,Text=L("uninstall_go")};
  var close=new Button{Left=235,Top=y,Width=150,Height=38,Text=L("uninstall_cancel"),DialogResult=DialogResult.Cancel};
  form.Controls.AddRange(new Control[]{stays,status,go,close});form.CancelButton=close;form.ClientSize=new Size(Wide+40,go.Bottom+16);
  Func<int> selected=delegate{
   if(modes[1].Checked)return All;
   int data=0;if(modes[2].Checked)for(int i=0;i<Kinds.Length;i++)if(boxes[i].Checked)data|=Kinds[i].Flag;
   return data;
  };
  EventHandler mode=delegate{
   changing=true;
   for(int i=0;i<Kinds.Length;i++){boxes[i].Enabled=modes[2].Checked;boxes[i].Checked=modes[1].Checked||modes[2].Checked&&chosen[i];}
   changing=false;stays.Text=Stays(root,modes[1].Checked?All:0,L);
  };
  foreach(var m in modes)m.CheckedChanged+=mode;
  System.Threading.Tasks.Task sizing=null;
  form.Shown+=delegate{sizing=System.Threading.Tasks.Task.Run(()=>{
   for(int i=0;i<Kinds.Length&&!cancelled;i++){
    int n=i;long size=-1;try{size=Measure(root,Kinds[n],()=>cancelled);}catch(Exception){}
    if(cancelled)return;
    try{form.BeginInvoke(new Action(delegate{sizes[n]=size;totals[n].Text=size<0?"?":Present(root,Kinds[n])?Size(size,L):L("uninstall_none");}));}catch(InvalidOperationException){return;}
   }
  });};
  form.FormClosing+=delegate(object sender,FormClosingEventArgs e){if(working)e.Cancel=true;else cancelled=true;};
  go.Click+=async delegate{
   if(result[0]==0){form.Close();return;}
   int data=selected();string question=Question(root,data,sizes,L);
   if(question!=null&&MessageBox.Show(form,question,"Ember Video",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
   working=cancelled=true;go.Enabled=close.Enabled=rows.Enabled=false;foreach(var m in modes)m.Enabled=false;
   try{
    if(sizing!=null)await sizing;
    await System.Threading.Tasks.Task.Run(()=>Remove(root,data,k=>form.BeginInvoke(new Action(delegate{status.Text=L(k);}))));
    result[0]=0;status.Text=L("uninstall_done")+(Directory.Exists(root)?"\r\n"+L("uninstall_left")+" "+root:"");
    go.Text=L("uninstall_close");close.Visible=false;
   }catch(Exception e){status.Text=L(e.Message);close.Enabled=true;}
   finally{working=false;go.Enabled=true;}
  };
  return form;
 }
 public static int Run(string root,string language){
  var result=new[]{1};
  if(!Valid(root)){MessageBox.Show(EmberBrand.L("uninstall_invalid",language)+"\r\n"+root,"Ember Video");return 1;}
  using(var form=Dialog(root,language,result))form.ShowDialog();
  // Remove the temporary copy after this process ends.
  try{Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"cmd.exe"),"/d /c ping -n 4 127.0.0.1 >nul & rd /s /q \""+Path.GetDirectoryName(Application.ExecutablePath)+"\""){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Environment.SystemDirectory});}catch{}
  return result[0];
 }
}
