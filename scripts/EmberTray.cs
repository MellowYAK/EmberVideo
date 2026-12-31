using System;
using System.IO;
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
 readonly string root;readonly NotifyIcon tray;readonly System.Windows.Forms.Timer timer;readonly EventWaitHandle open,stop;IntPtr job;bool closing;int pending;int ticks;bool checking;string lastIndicator="";ToolStripMenuItem updateAction;ToolStripMenuItem statusAction;Icon currentIcon;
 bool approvalBusy=false;readonly System.Collections.Generic.HashSet<string> approvalSeen=new System.Collections.Generic.HashSet<string>();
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
  menu.Items.Add(L("oauth_approve"),null,delegate{ApproveConnection();});
  menu.Items.Add(L("uninstall_menu"),null,delegate{try{EmberUninstall.Start(root);}catch(Exception e){MessageBox.Show(e.Message,"Ember Video");}});
  menu.Items.Add(L("exit"),null,delegate{Shutdown(true);});tray.ContextMenuStrip=menu;
  tray.DoubleClick+=delegate{RequestOpen();};
  tray.BalloonTipClicked+=delegate{ApproveConnection();};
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
    tray.ShowBalloonTip(10000,L("oauth_request"),L("oauth_notification"),ToolTipIcon.Info);
    ApproveConnection();
   }
  }catch{}finally{approvalBusy=false;}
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
    Color color=state=="error"?Color.FromArgb(214,38,53):state=="warning"?Color.FromArgb(240,149,30):state=="ok"?Color.FromArgb(35,172,82):Color.Gray;
    using(var paint=new SolidBrush(color)){g.FillEllipse(paint,21,21,10,10);}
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
     return new[]{state,Flag(update,"available")?"available":Field(update,"status")};
    }catch{return new[]{"unknown","unknown"};}
   });
   if(closing)return;
   string connection=result[0],updates=result[1];
   string iconState=connection=="error"?"error":updates=="available"?"warning":connection=="ok"?"ok":connection=="warning"?"warning":"unknown";
   if(iconState!=lastIndicator){var old=currentIcon;currentIcon=BrandedIcon(iconState);tray.Icon=currentIcon;lastIndicator=iconState;if(old!=null)old.Dispose();}
   string tip="Ember Video "+Version()+" | "+L("connection_"+connection);
   if(updates=="available")tip+=" | "+L("update_available");
   tray.Text=tip.Length>63?tip.Substring(0,63):tip;
   if(statusAction!=null)statusAction.Text=L("connection_"+connection);
   if(updateAction!=null){updateAction.Enabled=updates=="available";updateAction.Text=updates=="available"?L("update_install"):L("update_unavailable");}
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
 static readonly string[] Models={".tools/voice/models",".tools/i2v",".tools/t2i",".tools/cutout"};
 static readonly string[] AppFolders={"app","assets","docs","ember_video","examples","requirements-windows","scripts","tests",".github"};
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
  string path=Path.Combine(root,relative.Replace('/','\\'));
  if(!Directory.Exists(path))return;
  // Never reach through a link into a folder outside this installation.
  for(string up=Path.GetDirectoryName(path);up.Length>root.Length;up=Path.GetDirectoryName(up))if(Link(up))return;
  if(Link(path)){Directory.Delete(path);return;}
  Command(Path.Combine(Environment.SystemDirectory,"cmd.exe"),"/d /c rd /s /q \"\\\\?\\"+path+"\"",3600000);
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
 static void Remove(string root,bool models,bool personal,Action<string> show){
  string tray=Path.Combine(root,"EmberTray.exe"),py=Path.Combine(root,".venv","Scripts","python.exe");
  show("uninstall_stopping");
  if(Command(tray,"--exit",45000)!=0)throw new IOException("service_stop_error");
  if(File.Exists(py)&&Command(py,"\""+Path.Combine(root,"ember_video","manage.py")+"\" shutdown",45000)!=0)throw new IOException("service_stop_error");
  show("uninstall_removing");
  string options=Path.Combine(root,".tools","setup","attempt-options.json");
  byte[] remembered=File.Exists(options)&&!(models&&personal)?File.ReadAllBytes(options):null;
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
  if(models)foreach(string folder in Models)DeleteFolder(root,folder);
  if(personal){
   if(models)DeleteFolder(root,".tools");
   else{DeleteFolder(root,".tools/ember-video");
    string voice=Path.Combine(root,".tools","voice");
    if(Directory.Exists(voice)&&!Link(voice)){
     foreach(string child in Directory.GetDirectories(voice))if(!String.Equals(Path.GetFileName(child),"models",StringComparison.OrdinalIgnoreCase))DeleteFolder(root,child.Substring(root.Length+1));
     foreach(string file in Directory.GetFiles(voice))try{File.Delete(file);}catch(IOException){}catch(UnauthorizedAccessException){}
    }
   }
   try{File.Delete(Path.Combine(root,".env"));}catch(IOException){}catch(UnauthorizedAccessException){}
  }
  if(File.Exists(tray))File.Delete(tray);
  Shortcuts(root);
  using(var key=Microsoft.Win32.Registry.CurrentUser.OpenSubKey(RegistryPath)){
   if(key!=null&&String.Equals(Convert.ToString(key.GetValue("InstallLocation")).TrimEnd('\\'),root,StringComparison.OrdinalIgnoreCase)){key.Close();Microsoft.Win32.Registry.CurrentUser.DeleteSubKeyTree(RegistryPath,false);}
  }
  foreach(string folder in AppFolders)Prune(Path.Combine(root,folder));
  Prune(Path.Combine(root,".tools"));
  if(Directory.Exists(root)&&Directory.GetFileSystemEntries(root).Length==0)Directory.Delete(root);
  // The next setup then recognises the folder and offers the same choices.
  if(remembered!=null&&Directory.Exists(Path.Combine(root,".tools"))){Directory.CreateDirectory(Path.GetDirectoryName(options));File.WriteAllBytes(options,remembered);}
 }
 public static int Run(string root,string language){
  Func<string,string> L=k=>EmberBrand.L(k,language);
  int result=1;bool working=false;
  if(!Valid(root)){MessageBox.Show(L("uninstall_invalid")+"\r\n"+root,"Ember Video");return 1;}
  using(var form=new Form{Text=L("uninstall_title"),ClientSize=new Size(600,330),StartPosition=FormStartPosition.CenterScreen,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false,Font=new Font("Segoe UI",10)}){
   var note=new Label{Left=20,Top=18,Width=560,Height=120,Text=L("uninstall_note")+"\r\n\r\n"+root};
   var models=new CheckBox{Left=20,Top=145,Width=560,Height=28,Text=L("uninstall_models")};
   var personal=new CheckBox{Left=20,Top=178,Width=560,Height=28,Text=L("uninstall_personal")};
   var status=new Label{Left=20,Top=215,Width=560,Height=50};
   var go=new Button{Left=20,Top=275,Width=200,Height=38,Text=L("uninstall_go")};
   var close=new Button{Left=235,Top=275,Width=150,Height=38,Text=L("uninstall_cancel"),DialogResult=DialogResult.Cancel};
   form.Controls.AddRange(new Control[]{note,models,personal,status,go,close});form.CancelButton=close;
   form.FormClosing+=delegate(object sender,FormClosingEventArgs e){if(working)e.Cancel=true;};
   go.Click+=async delegate{
    if(result==0){form.Close();return;}
    if(personal.Checked&&MessageBox.Show(L("uninstall_personal_confirm"),"Ember Video",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
    bool m=models.Checked,p=personal.Checked;working=true;go.Enabled=close.Enabled=models.Enabled=personal.Enabled=false;
    try{
     await System.Threading.Tasks.Task.Run(()=>Remove(root,m,p,k=>form.BeginInvoke(new Action(delegate{status.Text=L(k);}))));
     result=0;status.Text=L("uninstall_done")+(Directory.Exists(root)?"\r\n"+L("uninstall_left")+" "+root:"");
     go.Text=L("uninstall_close");close.Visible=false;
    }catch(Exception e){status.Text=L(e.Message);close.Enabled=true;}
    finally{working=false;go.Enabled=true;}
   };
   form.ShowDialog();
  }
  // Remove the temporary copy after this process ends.
  try{Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"cmd.exe"),"/d /c ping -n 4 127.0.0.1 >nul & rd /s /q \""+Path.GetDirectoryName(Application.ExecutablePath)+"\""){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Environment.SystemDirectory});}catch{}
  return result;
 }
}
