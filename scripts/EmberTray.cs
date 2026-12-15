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
 readonly string root;readonly NotifyIcon tray;readonly System.Windows.Forms.Timer timer;readonly EventWaitHandle open,stop;IntPtr job;bool closing;int pending;
 static string Key(string root){using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(root.ToUpperInvariant()))).Replace("-","").Substring(0,24);}
 static string Language(string root){try{return File.ReadAllText(Path.Combine(root,".tools","setup","language.txt")).Trim();}catch{return System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?"ru":"en";}}
 string L(string k){return EmberBrand.L(k,Language(root));}
 [STAThread] static int Main(string[] args){
  Application.EnableVisualStyles();
  string root=Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory).TrimEnd(Path.DirectorySeparatorChar);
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
   Extended limit=new Extended();limit.basic.flags=0x2000;
   if(!SetInformationJobObject(job,9,ref limit,(uint)Marshal.SizeOf(typeof(Extended))))throw new System.ComponentModel.Win32Exception();
   if(Directory.Exists(Path.Combine(root,".tools","services"))&&Directory.GetFiles(Path.Combine(root,".tools","services"),"video_*.json").Length>0)StopExisting(false);
   StartPanel();
  }catch{CloseHandle(job);job=IntPtr.Zero;throw;}
  tray=new NotifyIcon();tray.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);tray.Text="Ember Video";tray.Visible=true;
  var menu=new ContextMenuStrip();menu.Items.Add(L("open"),null,delegate{RequestOpen();});
  menu.Items.Add(L("exit"),null,delegate{Shutdown(true);});tray.ContextMenuStrip=menu;
  tray.DoubleClick+=delegate{RequestOpen();};
  timer=new System.Windows.Forms.Timer();timer.Interval=300;
  timer.Tick+=delegate{if(stop.WaitOne(0)){Shutdown(false);return;}if(open.WaitOne(0))RequestOpen();
   if(pending>0){pending--;if(PanelReady()){pending=0;Process.Start(new ProcessStartInfo("http://127.0.0.1:8892/"){UseShellExecute=true});}else if(pending==0)MessageBox.Show(L("panel_error"),"Ember Video");}};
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
 protected override void Dispose(bool disposing){if(job!=IntPtr.Zero){CloseHandle(job);job=IntPtr.Zero;}if(disposing){timer.Dispose();tray.Dispose();}base.Dispose(disposing);}
}