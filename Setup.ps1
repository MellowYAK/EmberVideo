param(
 [ValidatePattern('^(all|core|(audio|dubbing|image|video|training)(,(audio|dubbing|image|video|training))*)[string]$Components='all',
 [ValidateSet('auto','cuda','amd','intel','generic','cpu')][string]$Compute='auto',
 [ValidateSet('en','ru')][string]$Language='en',
 [switch]$Resume,
 [string]$BridgeConfig=''
)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$OutputEncoding=[Console]::OutputEncoding
$env:PYTHONUTF8='1'
$env:PYTHONUNBUFFERED='1'
function Stage([string]$Key){
 $state=Join-Path $PSScriptRoot '.tools/setup'
 New-Item -ItemType Directory -Force -Path $state|Out-Null
 if(Test-Path -LiteralPath (Join-Path $state 'cancel.request')){throw 'Installation stop requested by user'}
 Write-Output ('EMBER_STAGE:'+ $Key)
 $line=(Get-Date -Format o)+' '+$Key+[Environment]::NewLine
 $f=[IO.File]::Open((Join-Path $state 'setup-stages.log'),[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
 try{$bytes=[Text.Encoding]::UTF8.GetBytes($line);$f.Write($bytes,0,$bytes.Length);$f.Flush($true)}finally{$f.Dispose()}
}
Set-Location -LiteralPath $PSScriptRoot
$journalDir=Join-Path $PSScriptRoot '.tools/setup'
New-Item -ItemType Directory -Force -Path $journalDir|Out-Null
if($Resume){
 $previous=Join-Path $journalDir 'attempt-options.json'
 if(Test-Path -LiteralPath $previous){
  $saved=Get-Content -LiteralPath $previous -Raw|ConvertFrom-Json
  if(-not $PSBoundParameters.ContainsKey('Components')){$Components=$saved.components}
  if(-not $PSBoundParameters.ContainsKey('Compute')){$Compute=$saved.compute}
  if(-not $PSBoundParameters.ContainsKey('Language')){$Language=$saved.language}
 }
 $cancelMarker=Join-Path $journalDir 'cancel.request'
 if(Test-Path -LiteralPath $cancelMarker){Remove-Item -LiteralPath $cancelMarker}
}
@{components=$Components;compute=$Compute;language=$Language}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $journalDir 'attempt-options.json') -Encoding UTF8
# Source-only retry also gets its own console transcript; the EXE separately captures output.
$transcript=Join-Path $journalDir ('setup-console-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'.log')
try{Start-Transcript -Path $transcript -ErrorAction Stop|Out-Null}catch{Write-Output ('Transcript unavailable: '+$_.Exception.Message)}

$tools=Join-Path $PSScriptRoot '.tools'
$downloads=Join-Path $tools 'downloads'
$pythonHome=Join-Path $tools 'python312'
New-Item -ItemType Directory -Force -Path $downloads,$pythonHome | Out-Null
$python=Join-Path $pythonHome 'python.exe'
. (Join-Path $PSScriptRoot 'scripts\windows_preflight.ps1')
Stage 'stage_detect'
$inventory=Get-EmberInventory $python
if($Compute -eq 'auto'){$Compute=$inventory.profile}
$setupDir=Join-Path $tools 'setup'
New-Item -ItemType Directory -Force -Path $setupDir|Out-Null
$inventory|Add-Member -NotePropertyName selected_profile -NotePropertyValue $Compute -Force
$inventory|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $setupDir 'hardware-inventory.json') -Encoding UTF8
Write-Output ('Selected hardware profile: '+$Compute+'; graphics drivers unchanged.')
if($inventory.python.status -eq 'reuse'){$python=$inventory.python.path;Write-Output ('Reusing Python '+$inventory.python.version+' at '+$python)}

function Fetch-Signed([string]$Url,[string]$Path,[string]$Publisher){
 if(-not (Test-Path -LiteralPath $Path)){Write-Output ('Downloading '+[IO.Path]::GetFileName($Path));Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -Uri $Url -OutFile "$Path.part";Move-Item -LiteralPath "$Path.part" -Destination $Path -Force}
 Write-Output ('Checking publisher signature: '+[IO.Path]::GetFileName($Path))
 $sig=Get-AuthenticodeSignature -LiteralPath $Path
 if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch $Publisher){throw "Invalid installer signature: $Path"}
}
Stage 'stage_python'
if($inventory.python.status -ne 'reuse'){
 $python=Join-Path $pythonHome 'python.exe'
 $file=Join-Path $downloads 'python-3.12.10-amd64.exe'
 Fetch-Signed 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' $file 'Python Software Foundation'
 $p=Start-Process -FilePath $file -ArgumentList @('/quiet','InstallAllUsers=0',('TargetDir="'+$pythonHome+'"'),'Include_launcher=0','Include_test=0','Include_doc=0','Include_pip=1','PrependPath=0','Shortcuts=0') -Wait -PassThru
 if($p.ExitCode -notin @(0,3010)){throw "Python installation failed: $($p.ExitCode)"}
}
$resolvedPython=Get-EmberPython $python
if($resolvedPython.status -ne 'reuse'){throw 'Compatible Python 3.12 x64 with venv and ensurepip is required'}
$python=$resolvedPython.path
Write-Output ('COMPLETED Python '+$resolvedPython.version)
Stage 'stage_vc'
if($inventory.vc.status -eq 'reuse'){Write-Output ('Reusing Visual C++ '+$inventory.vc.version)}else{
$vc=Join-Path $downloads 'vc_redist.x64.exe'
Fetch-Signed 'https://aka.ms/vc14/vc_redist.x64.exe' $vc 'Microsoft Corporation'
$p=Start-Process -FilePath $vc -ArgumentList '/install /quiet /norestart' -Wait -PassThru
if($p.ExitCode -notin @(0,1638,3010)){throw "VC++ runtime installation failed: $($p.ExitCode)"}
}
Write-Output 'COMPLETED Visual C++ prerequisite'
Stage 'stage_git'
if(($Components -split ',') | Where-Object {$_ -in @('all','audio','dubbing','video','training')}){
 if($inventory.git.status -eq 'reuse'){$env:Path=(Split-Path $inventory.git.path -Parent)+';'+$env:Path;Write-Output ('Reusing '+$inventory.git.version)}else{
  if(-not (Get-Command winget.exe -ErrorAction SilentlyContinue)){throw 'Git for Windows required for source engines. Install Git or use core setup.'}
  & winget install --id Git.Git --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
  if($LASTEXITCODE -ne 0){throw "Git installation failed: $LASTEXITCODE"}
  $installedGit=Get-EmberGit
  if($installedGit.status -ne 'reuse'){throw 'Compatible Git not found after installation'}
  $env:Path=(Split-Path $installedGit.path -Parent)+';'+$env:Path
 }
}
Write-Output 'COMPLETED Git prerequisite decision'
Stage 'stage_dependencies'
& $python 'scripts/online_setup.py' --components $Components --compute $Compute
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
Write-Output 'COMPLETED dependency provisioning'
if($BridgeConfig){
 Stage 'stage_bridge'
 & $python 'scripts/configure_legacy_bridge.py' $BridgeConfig
 if($LASTEXITCODE -ne 0){throw 'Private secure bridge configuration failed; completed dependencies have been preserved'}
}
Stage 'stage_shortcuts'
$setupDir=Join-Path $tools 'setup'
New-Item -ItemType Directory -Force -Path $setupDir | Out-Null
[IO.File]::WriteAllText((Join-Path $setupDir 'language.txt'),$Language)
$tray=Join-Path $PSScriptRoot 'EmberTray.exe'
if(-not (Test-Path -LiteralPath $tray)){
 $compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
 if(-not (Test-Path $compiler)){throw 'Windows .NET Framework compiler is required for source-only installation'}
 & $compiler /nologo /target:winexe /main:EmberTray /platform:x64 "/out:$tray" "/win32icon:$PSScriptRoot\assets\installer\ember.ico" "/resource:$PSScriptRoot\scripts\setup-strings.tsv,EmberStrings" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "$PSScriptRoot\scripts\EmberTray.cs" "$PSScriptRoot\scripts\EmberBrand.cs"
 if($LASTEXITCODE -ne 0){throw 'Tray compilation failed'}
}
$desktop=[Environment]::GetFolderPath('Desktop')
$programs=[Environment]::GetFolderPath('Programs')
foreach($location in @($desktop,$programs)){
 if($location){
  $w=New-Object -ComObject WScript.Shell
  $s=$w.CreateShortcut((Join-Path $location 'Start Ember Video.lnk'))
  $s.TargetPath=$tray
  $s.IconLocation="$tray,0"
  $s.WorkingDirectory=$PSScriptRoot;$s.Save()
 }
}
Stage 'stage_done'
Write-Host 'Ember Video installation completed. Application not started.'
try{Stop-Transcript|Out-Null}catch{}
)][string]$Components='all',
 [ValidateSet('auto','cuda','amd','intel','generic','cpu')][string]$Compute='auto',
 [ValidateSet('en','ru')][string]$Language='en',
 [switch]$Resume
)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$OutputEncoding=[Console]::OutputEncoding
$env:PYTHONUTF8='1'
$env:PYTHONUNBUFFERED='1'
function Stage([string]$Key){
 $state=Join-Path $PSScriptRoot '.tools/setup'
 New-Item -ItemType Directory -Force -Path $state|Out-Null
 if(Test-Path -LiteralPath (Join-Path $state 'cancel.request')){throw 'Installation stop requested by user'}
 Write-Output ('EMBER_STAGE:'+ $Key)
 $line=(Get-Date -Format o)+' '+$Key+[Environment]::NewLine
 $f=[IO.File]::Open((Join-Path $state 'setup-stages.log'),[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
 try{$bytes=[Text.Encoding]::UTF8.GetBytes($line);$f.Write($bytes,0,$bytes.Length);$f.Flush($true)}finally{$f.Dispose()}
}
Set-Location -LiteralPath $PSScriptRoot
$journalDir=Join-Path $PSScriptRoot '.tools/setup'
New-Item -ItemType Directory -Force -Path $journalDir|Out-Null
if($Resume){
 $previous=Join-Path $journalDir 'attempt-options.json'
 if(Test-Path -LiteralPath $previous){
  $saved=Get-Content -LiteralPath $previous -Raw|ConvertFrom-Json
  if(-not $PSBoundParameters.ContainsKey('Components')){$Components=$saved.components}
  if(-not $PSBoundParameters.ContainsKey('Compute')){$Compute=$saved.compute}
  if(-not $PSBoundParameters.ContainsKey('Language')){$Language=$saved.language}
 }
 $cancelMarker=Join-Path $journalDir 'cancel.request'
 if(Test-Path -LiteralPath $cancelMarker){Remove-Item -LiteralPath $cancelMarker}
}
@{components=$Components;compute=$Compute;language=$Language}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $journalDir 'attempt-options.json') -Encoding UTF8
# Source-only retry also gets its own console transcript; the EXE separately captures output.
$transcript=Join-Path $journalDir ('setup-console-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'.log')
try{Start-Transcript -Path $transcript -ErrorAction Stop|Out-Null}catch{Write-Output ('Transcript unavailable: '+$_.Exception.Message)}

$tools=Join-Path $PSScriptRoot '.tools'
$downloads=Join-Path $tools 'downloads'
$pythonHome=Join-Path $tools 'python312'
New-Item -ItemType Directory -Force -Path $downloads,$pythonHome | Out-Null
$python=Join-Path $pythonHome 'python.exe'
. (Join-Path $PSScriptRoot 'scripts\windows_preflight.ps1')
Stage 'stage_detect'
$inventory=Get-EmberInventory $python
if($Compute -eq 'auto'){$Compute=$inventory.profile}
$setupDir=Join-Path $tools 'setup'
New-Item -ItemType Directory -Force -Path $setupDir|Out-Null
$inventory|Add-Member -NotePropertyName selected_profile -NotePropertyValue $Compute -Force
$inventory|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $setupDir 'hardware-inventory.json') -Encoding UTF8
Write-Output ('Selected hardware profile: '+$Compute+'; graphics drivers unchanged.')
if($inventory.python.status -eq 'reuse'){$python=$inventory.python.path;Write-Output ('Reusing Python '+$inventory.python.version+' at '+$python)}

function Fetch-Signed([string]$Url,[string]$Path,[string]$Publisher){
 if(-not (Test-Path -LiteralPath $Path)){Write-Output ('Downloading '+[IO.Path]::GetFileName($Path));Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -Uri $Url -OutFile "$Path.part";Move-Item -LiteralPath "$Path.part" -Destination $Path -Force}
 Write-Output ('Checking publisher signature: '+[IO.Path]::GetFileName($Path))
 $sig=Get-AuthenticodeSignature -LiteralPath $Path
 if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch $Publisher){throw "Invalid installer signature: $Path"}
}
Stage 'stage_python'
if($inventory.python.status -ne 'reuse'){
 $python=Join-Path $pythonHome 'python.exe'
 $file=Join-Path $downloads 'python-3.12.10-amd64.exe'
 Fetch-Signed 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' $file 'Python Software Foundation'
 $p=Start-Process -FilePath $file -ArgumentList @('/quiet','InstallAllUsers=0',('TargetDir="'+$pythonHome+'"'),'Include_launcher=0','Include_test=0','Include_doc=0','Include_pip=1','PrependPath=0','Shortcuts=0') -Wait -PassThru
 if($p.ExitCode -notin @(0,3010)){throw "Python installation failed: $($p.ExitCode)"}
}
$resolvedPython=Get-EmberPython $python
if($resolvedPython.status -ne 'reuse'){throw 'Compatible Python 3.12 x64 with venv and ensurepip is required'}
$python=$resolvedPython.path
Write-Output ('COMPLETED Python '+$resolvedPython.version)
Stage 'stage_vc'
if($inventory.vc.status -eq 'reuse'){Write-Output ('Reusing Visual C++ '+$inventory.vc.version)}else{
$vc=Join-Path $downloads 'vc_redist.x64.exe'
Fetch-Signed 'https://aka.ms/vc14/vc_redist.x64.exe' $vc 'Microsoft Corporation'
$p=Start-Process -FilePath $vc -ArgumentList '/install /quiet /norestart' -Wait -PassThru
if($p.ExitCode -notin @(0,1638,3010)){throw "VC++ runtime installation failed: $($p.ExitCode)"}
}
Write-Output 'COMPLETED Visual C++ prerequisite'
Stage 'stage_git'
if($Components -in @('all','audio','video','training')){
 if($inventory.git.status -eq 'reuse'){$env:Path=(Split-Path $inventory.git.path -Parent)+';'+$env:Path;Write-Output ('Reusing '+$inventory.git.version)}else{
  if(-not (Get-Command winget.exe -ErrorAction SilentlyContinue)){throw 'Git for Windows required for source engines. Install Git or use core setup.'}
  & winget install --id Git.Git --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
  if($LASTEXITCODE -ne 0){throw "Git installation failed: $LASTEXITCODE"}
  $installedGit=Get-EmberGit
  if($installedGit.status -ne 'reuse'){throw 'Compatible Git not found after installation'}
  $env:Path=(Split-Path $installedGit.path -Parent)+';'+$env:Path
 }
}
Write-Output 'COMPLETED Git prerequisite decision'
Stage 'stage_dependencies'
& $python 'scripts/online_setup.py' --components $Components --compute $Compute
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
Write-Output 'COMPLETED dependency provisioning'
Stage 'stage_shortcuts'
$setupDir=Join-Path $tools 'setup'
New-Item -ItemType Directory -Force -Path $setupDir | Out-Null
[IO.File]::WriteAllText((Join-Path $setupDir 'language.txt'),$Language)
$tray=Join-Path $PSScriptRoot 'EmberTray.exe'
if(-not (Test-Path -LiteralPath $tray)){
 $compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
 if(-not (Test-Path $compiler)){throw 'Windows .NET Framework compiler is required for source-only installation'}
 & $compiler /nologo /target:winexe /main:EmberTray /platform:x64 "/out:$tray" "/win32icon:$PSScriptRoot\assets\installer\ember.ico" "/resource:$PSScriptRoot\scripts\setup-strings.tsv,EmberStrings" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "$PSScriptRoot\scripts\EmberTray.cs" "$PSScriptRoot\scripts\EmberBrand.cs"
 if($LASTEXITCODE -ne 0){throw 'Tray compilation failed'}
}
$desktop=[Environment]::GetFolderPath('Desktop')
$programs=[Environment]::GetFolderPath('Programs')
foreach($location in @($desktop,$programs)){
 if($location){
  $w=New-Object -ComObject WScript.Shell
  $s=$w.CreateShortcut((Join-Path $location 'Start Ember Video.lnk'))
  $s.TargetPath=$tray
  $s.IconLocation="$tray,0"
  $s.WorkingDirectory=$PSScriptRoot;$s.Save()
 }
}
Stage 'stage_done'
Write-Host 'Ember Video installation completed. Application not started.'
try{Stop-Transcript|Out-Null}catch{}
