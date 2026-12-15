using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
class Setup {
 [STAThread] static int Main() {
  try {
   Application.EnableVisualStyles();
   using (var picker=new FolderBrowserDialog()) {
    picker.Description="Select the parent folder for Ember Video 0.3.440-rc1";
    picker.SelectedPath=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    if(picker.ShowDialog()!=DialogResult.OK)return 0;
    string dir=Path.Combine(picker.SelectedPath,"EmberVideo-0.3.440-rc1");
    if(Directory.Exists(dir) && Directory.GetFileSystemEntries(dir).Length!=0) {
     MessageBox.Show("Select a parent with no existing EmberVideo-0.3.440-rc1 folder. Existing data is not overwritten.");return 1;
    }
    Directory.CreateDirectory(dir);
    using(Stream input=Assembly.GetExecutingAssembly().GetManifestResourceStream("EmberPayload"))
    using(var zip=new ZipArchive(input,ZipArchiveMode.Read)){
     foreach(var entry in zip.Entries){
      string path=Path.GetFullPath(Path.Combine(dir,entry.FullName));
      if(!path.StartsWith(Path.GetFullPath(dir)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException("Invalid payload path");
      if(String.IsNullOrEmpty(entry.Name)){Directory.CreateDirectory(path);continue;}
      Directory.CreateDirectory(Path.GetDirectoryName(path));
      using(var src=entry.Open())using(var dst=new FileStream(path,FileMode.CreateNew))src.CopyTo(dst);
     }
    }
    var mode=MessageBox.Show("Install full CUDA edition? No installs the core only. GPU engines require a compatible NVIDIA driver and GPU.","Ember Video",MessageBoxButtons.YesNoCancel,MessageBoxIcon.Question);
    if(mode==DialogResult.Cancel)return 0;
    var process=Process.Start(new ProcessStartInfo("powershell.exe","-NoProfile -ExecutionPolicy Bypass -File \""+Path.Combine(dir,"Setup.ps1")+"\" -Components "+(mode==DialogResult.Yes?"all":"core")){WorkingDirectory=dir,UseShellExecute=true});
    process.WaitForExit();return process.ExitCode;
   }
  }catch(Exception ex){MessageBox.Show(ex.Message,"Ember Video setup");return 1;}
 }
}
