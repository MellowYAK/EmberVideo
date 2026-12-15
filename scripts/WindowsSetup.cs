using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;
class Setup:Form {
 int page=0;string lang="en";string folder=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);string compute="cuda";bool full=true,busy=false;int result=0;
 PictureBox art;Panel content;ComboBox languages;Button back,next,cancel;Label heading,body,step;TextBox path;
 string L(string key){return EmberBrand.L(key,lang);}
 [STAThread] static int Main(){Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);using(var f=new Setup()){Application.Run(f);return f.result;}}
 Setup(){
  Text="Ember Video • Setup";Size=new Size(940,650);MinimumSize=new Size(940,650);MaximumSize=new Size(940,650);StartPosition=FormStartPosition.CenterScreen;FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;BackColor=Color.White;Font=new Font("Segoe UI",10);Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
  art=new PictureBox{Dock=DockStyle.Left,Width=325,SizeMode=PictureBoxSizeMode.StretchImage};Controls.Add(art);
  var right=new Panel{Dock=DockStyle.Fill,Padding=new Padding(32,20,32,20)};Controls.Add(right);right.BringToFront();
  languages=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=135,Left=405,Top=15};languages.Items.AddRange(new object[]{"English","Русский"});languages.SelectedIndex=System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru"?1:0;lang=languages.SelectedIndex==1?"ru":"en";right.Controls.Add(languages);
  step=new Label{Left=30,Top=26,Width=320,Height=25,ForeColor=Color.FromArgb(102,112,130)};right.Controls.Add(step);
  heading=new Label{Left=30,Top=75,Width=525,Height=85,Font=new Font("Segoe UI",25,FontStyle.Bold),ForeColor=EmberBrand.Ink};right.Controls.Add(heading);
  body=new Label{Left=32,Top=165,Width=515,Height=130,ForeColor=Color.FromArgb(68,79,99),Font=new Font("Segoe UI",11)};right.Controls.Add(body);
  content=new Panel{Left=30,Top=295,Width=525,Height=220};right.Controls.Add(content);
  back=new Button{Left=30,Top=535,Width=110,Height=42,FlatStyle=FlatStyle.Flat};next=new Button{Left=390,Top=535,Width=150,Height=42,FlatStyle=FlatStyle.Flat,BackColor=EmberBrand.Ink,ForeColor=Color.White};cancel=new Button{Left=260,Top=535,Width=120,Height=42,FlatStyle=FlatStyle.Flat};
  right.Controls.AddRange(new Control[]{back,next,cancel});back.Click+=delegate{SavePage();page--;DrawPage();};next.Click+=delegate{SavePage();if(page<3){page++;DrawPage();}else Install();};cancel.Click+=delegate{Close();};languages.SelectedIndexChanged+=delegate{SavePage();lang=languages.SelectedIndex==1?"ru":"en";DrawPage();};FormClosing+=delegate(object sender,FormClosingEventArgs e){if(busy)e.Cancel=true;};DrawPage();
 }
 void SavePage(){if(page==0&&path!=null)folder=path.Text.Trim();}
 void DrawPage(){
  if(art.Image!=null)art.Image.Dispose();art.Image=EmberBrand.Art(page);step.Text="EMBER VIDEO    /    0"+(page+1)+" — 04";
  string[] keys={"welcome","hardware","components","finish"};heading.Text=L(keys[page]);body.Text=L(keys[page]+"_body");back.Text=L("back");back.Enabled=page>0;next.Text=L(page==3?"install":"next");cancel.Text=L("cancel");
  while(content.Controls.Count>0)content.Controls[0].Dispose();path=null;
  if(page==0){content.Controls.Add(new Label{Text=L("path"),Top=8,Width=510});path=new TextBox{Left=0,Top=38,Width=370,Text=folder};content.Controls.Add(path);var b=new Button{Text=L("browse"),Left=380,Top=35,Width=130,Height=32};b.Click+=delegate{using(var f=new FolderBrowserDialog()){f.SelectedPath=folder;if(f.ShowDialog()==DialogResult.OK)path.Text=f.SelectedPath;}};content.Controls.Add(b);}
  if(page==1){string[] ids={"cuda","amd","intel","generic","cpu"};string[] labels={"nvidia","amd","intel","generic","cpu"};for(int i=0;i<ids.Length;i++){string value=ids[i];var b=new RadioButton{Text=L(labels[i]),Left=3,Top=i*35,Width=510,Checked=compute==value};b.CheckedChanged+=delegate{if(b.Checked)compute=value;};content.Controls.Add(b);}}
  if(page==2){var a=new RadioButton{Text=L("full"),Width=510,Top=5,Checked=full};var b=new RadioButton{Text=L("core"),Width=510,Top=45,Checked=!full};a.CheckedChanged+=delegate{if(a.Checked)full=true;};b.CheckedChanged+=delegate{if(b.Checked)full=false;};content.Controls.AddRange(new Control[]{a,b});}
  if(page==3){content.Controls.Add(new Label{Text=Path.Combine(folder,"EmberVideo-0.3.440-rc3")+"\n\n"+compute.ToUpperInvariant()+"  •  "+L(full?"full":"core"),Width=510,Height=150,Font=new Font("Segoe UI",12)});}
 }
 async void Install(){
  string dir;try{dir=Path.GetFullPath(Path.Combine(folder,"EmberVideo-0.3.440-rc3"));if(Directory.Exists(dir)&&Directory.GetFileSystemEntries(dir).Length!=0){MessageBox.Show(L("exists"));return;}}catch(Exception e){MessageBox.Show(e.Message);return;}
  busy=true;back.Enabled=next.Enabled=cancel.Enabled=languages.Enabled=false;body.Text=L("running");
  try{result=await Task.Run(()=>ExtractAndInstall(dir));body.Text=L(result==0?"success":"failed");}
  catch(Exception e){result=1;body.Text=L("failed");MessageBox.Show(e.Message);}
  finally{busy=false;cancel.Enabled=true;cancel.Text=lang=="ru"?"Закрыть":"Close";}
 }
 int ExtractAndInstall(string dir){
  Directory.CreateDirectory(dir);
  using(Stream input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberPayload"))
  using(var zip=new ZipArchive(input,ZipArchiveMode.Read)){foreach(var entry in zip.Entries){string p=Path.GetFullPath(Path.Combine(dir,entry.FullName));if(!p.StartsWith(dir+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();if(String.IsNullOrEmpty(entry.Name)){Directory.CreateDirectory(p);continue;}Directory.CreateDirectory(Path.GetDirectoryName(p));using(var src=entry.Open())using(var dst=new FileStream(p,FileMode.CreateNew))src.CopyTo(dst);}}
  using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberTrayBinary"))using(var dst=File.Create(Path.Combine(dir,"EmberTray.exe")))input.CopyTo(dst);
  string args="-NoProfile -ExecutionPolicy Bypass -File \""+Path.Combine(dir,"Setup.ps1")+"\" -Components "+(full?"all":"core")+" -Compute "+compute+" -Language "+lang;
  using(var p=Process.Start(new ProcessStartInfo("powershell.exe",args){WorkingDirectory=dir,UseShellExecute=true})){p.WaitForExit();return p.ExitCode;}
 }
}