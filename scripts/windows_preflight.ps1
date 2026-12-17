# Read-only installation inventory. No GPU inference or driver changes.
function Invoke-EmberProbe([string]$Exe,[string]$Arguments,[int]$Timeout=5000){
 try{
  $i=New-Object Diagnostics.ProcessStartInfo
  $i.FileName=$Exe;$i.Arguments=$Arguments;$i.UseShellExecute=$false;$i.CreateNoWindow=$true
  $i.RedirectStandardOutput=$true;$i.RedirectStandardError=$true
  $p=[Diagnostics.Process]::Start($i)
  try{
   $o=$p.StandardOutput.ReadToEndAsync();$e=$p.StandardError.ReadToEndAsync()
   if(-not $p.WaitForExit($Timeout)){try{$p.Kill()}catch{};return $null}
   if($p.ExitCode -ne 0){if($env:EMBER_PYTHON_PROBE_LOG){Add-Content -LiteralPath $env:EMBER_PYTHON_PROBE_LOG -Value ($Exe+' exit='+ $p.ExitCode+' '+ $e.GetAwaiter().GetResult()) -ErrorAction SilentlyContinue};return $null}
   return $o.GetAwaiter().GetResult().Trim()
  }finally{$p.Dispose()}
 }catch{return $null}
}
function Get-EmberPython([string]$LocalPython=''){
 $paths=@($LocalPython)
 foreach($base in @('HKCU:\Software\Python\PythonCore','HKLM:\Software\Python\PythonCore','HKLM:\SOFTWARE\WOW6432Node\Python\PythonCore')){
  foreach($key in @(Get-ChildItem -LiteralPath $base -ErrorAction SilentlyContinue)){
   if($key.PSChildName -match '^3\.12($|[-.])'){
    try{$k=Get-Item -LiteralPath ($key.PSPath+'\InstallPath') -ErrorAction Stop;$p=$k.GetValue('ExecutablePath');if($p){$paths+=$p};$d=$k.GetValue('');if($d){$paths+=(Join-Path $d 'python.exe')}}catch{}
   }
  }
 }
 foreach($n in @('python3.12.exe','python.exe')){$paths+=@(Get-Command $n -CommandType Application -All -ErrorAction SilentlyContinue|ForEach-Object {$_.Source})}
 $paths+=@("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe","$env:ProgramFiles\Python312\python.exe","$env:SystemDrive\Python312\python.exe")
 $launcher=Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
 if($launcher -and $launcher.Source -notmatch '\\WindowsApps\\'){
  $base=Invoke-EmberProbe $launcher.Source '-3.12 -I -c "import sys; print(sys._base_executable)"'
  if($base){$paths+=$base}
 }
 foreach($p in @($paths|Where-Object {$_}|Select-Object -Unique)){
  if($p -match '\\WindowsApps\\' -or -not (Test-Path -LiteralPath $p -PathType Leaf)){continue}
  $v=Invoke-EmberProbe $p '-I -c "import sys,struct,venv,ensurepip; assert sys.version_info[:2]==(3,12) and struct.calcsize(''P'')==8; assert sys.prefix==sys.base_prefix; print(sys.version.split()[0])"' 30000
  if($v -match '^3\.12\.\d+$'){return [pscustomobject]@{path=$p;version=$v;status='reuse'}}
 }
 return [pscustomobject]@{path='';version='';status='install'}
}
function Get-EmberGit {
 $paths=@(Get-Command git.exe -CommandType Application -All -ErrorAction SilentlyContinue|ForEach-Object {$_.Source})
 $paths+=@("$env:ProgramFiles\Git\cmd\git.exe","$env:LOCALAPPDATA\Programs\Git\cmd\git.exe")
 try{if(Test-Path 'HKLM:\SOFTWARE\GitForWindows'){$g=Get-ItemProperty 'HKLM:\SOFTWARE\GitForWindows' -ErrorAction Stop};if($g.InstallPath){$paths+=(Join-Path $g.InstallPath 'cmd\git.exe')}}catch{}
 foreach($p in @($paths|Where-Object {$_}|Select-Object -Unique)){
  if(-not(Test-Path -LiteralPath $p -PathType Leaf)){continue}
  $v=Invoke-EmberProbe $p '--version'
  if($v -match '^git version (\d+\.\d+(?:\.\d+)?)'){
   if([version]$Matches[1] -ge [version]'2.30'){return [pscustomobject]@{path=$p;version=$v;status='reuse'}}
  }
 }
 return [pscustomobject]@{path='';version='';status='install'}
}
function Get-EmberVC {
 $best=$null
 foreach($key in @('HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64','HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64')){
  try{
   $r=Get-ItemProperty -LiteralPath $key -ErrorAction Stop
   $v=[version]([string]$r.Version).TrimStart('v','V')
   if($r.Installed -eq 1 -and (-not $best -or $v -gt $best)){$best=$v}
  }catch{}
 }
 if($best -and $best -ge [version]'14.40.0' -and (Test-Path "$env:WINDIR\System32\vcruntime140.dll") -and (Test-Path "$env:WINDIR\System32\msvcp140.dll")){
  return [pscustomobject]@{version=$best.ToString();status='reuse'}
 }
 return [pscustomobject]@{version='';status='install'}
}
function Get-EmberInventory([string]$LocalPython='',[switch]$HardwareOnly){
 $gpus=@();$cpu='';$ram=0;$virtualMachine=$false;$profile='cpu';$cuda=@();$vk=Test-Path -LiteralPath "$env:WINDIR\System32\vulkan-1.dll"
 try{$cpu=(@(Get-CimInstance Win32_Processor -OperationTimeoutSec 5 -ErrorAction Stop)[0].Name).Trim()}catch{}
 try{$machine=Get-CimInstance Win32_ComputerSystem -OperationTimeoutSec 5 -ErrorAction Stop;$ram=[math]::Round($machine.TotalPhysicalMemory/1GB,1);$virtualMachine=(([string]$machine.Manufacturer+' '+[string]$machine.Model) -match 'VMware|VirtualBox|Virtual Machine|KVM|QEMU|Parallels|Xen')}catch{}
 try{
  foreach($g in @(Get-CimInstance Win32_VideoController -OperationTimeoutSec 5 -ErrorAction Stop)){
   $id=[string]$g.PNPDeviceID;$name=[string]$g.Name
   $vendor=if($id -match 'VEN_10DE'){'cuda'}elseif($id -match 'VEN_1002'){'amd'}elseif($id -match 'VEN_8086'){'intel'}else{'generic'}
   $virtual=($name -match 'VMware|VirtualBox|Hyper-V|Remote Display|Basic Display|Parallels|Virtual GPU|Microsoft Basic')
   $healthy=($g.ConfigManagerErrorCode -eq 0 -and -not $virtual -and -not [string]::IsNullOrWhiteSpace($g.DriverVersion))
   $gpus+=[pscustomobject]@{name=$name;vendor=$vendor;driver=[string]$g.DriverVersion;healthy=$healthy;virtual=$virtual}
  }
 }catch{}
 $smi=@(Get-Command nvidia-smi.exe -CommandType Application -ErrorAction SilentlyContinue|ForEach-Object {$_.Source})
 $smi+=@("$env:WINDIR\System32\nvidia-smi.exe","$env:ProgramFiles\NVIDIA Corporation\NVSMI\nvidia-smi.exe")
 foreach($p in @($smi|Select-Object -Unique)){
  if(-not(Test-Path -LiteralPath $p -PathType Leaf)){continue}
  $rows=Invoke-EmberProbe $p '--query-gpu=name,driver_version,compute_cap --format=csv,noheader,nounits'
  foreach($row in @($rows -split '\r?\n')){
   $parts=$row -split ',\s*'
   if($parts.Count -ne 3){continue}
   try{if([version]$parts[1] -ge [version]'551.61' -and [version]$parts[2] -ge [version]'5.0' -and [version]$parts[2] -lt [version]'10.0'){$cuda+=$parts[0]}}catch{}
  }
  if($rows){break}
 }
 $available=@('cpu')
 if($cuda.Count){$available+='cuda';$profile='cuda'}
 if($vk){
  foreach($v in @('amd','intel','generic','cuda')){
   if(@($gpus|Where-Object {$_.healthy -and $_.vendor -eq $v}).Count){$supported=if($v -eq 'cuda'){'generic'}else{$v};if($supported -notin $available){$available+=$supported};if($profile -eq 'cpu'){$profile=$supported}}
  }
 }
 if(!$HardwareOnly){$py=Get-EmberPython $LocalPython;$git=Get-EmberGit;$vc=Get-EmberVC}
 return [pscustomobject]@{profile=$profile;virtual_machine=$virtualMachine;available_profiles=@($available);cpu=$cpu;ram_gb=$ram;gpus=$gpus;vulkan_loader=$vk;cuda_candidates=$cuda;python=$py;git=$git;vc=$vc;driver_action='none';acceleration_verified=$false}
}
function Write-EmberInventoryLines {
 $inv=Get-EmberInventory
 $fields=@{profile=$inv.profile;virtual_machine=([string]$inv.virtual_machine).ToLowerInvariant();available=($inv.available_profiles -join ',');cpu=$inv.cpu;ram=[string]$inv.ram_gb;gpu=(($inv.gpus|ForEach-Object {$_.name+' | '+$_.driver}) -join [Environment]::NewLine);python=$inv.python.version;git=$inv.git.version;vc=$inv.vc.version}
 foreach($key in $fields.Keys){Write-Output ($key+'='+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$fields[$key])))}
}
