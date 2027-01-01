param(
 [string]$Components='audio,dubbing,training',
 # Image and video engines are optional: add zimage, qwen-image, ltx or wan-video with the image or video component.
 [string]$Models='chatterbox,espeech,qwen,cosyvoice,enhance,he-pronunciation,whisper,hebrew-turbo,hebrew-full',
 [string]$Packs='all',
 [ValidateSet('all','required')][string]$Tools='all',
 [ValidateSet('auto','cuda','amd','intel','generic','cpu')][string]$Compute='auto',
 [ValidateSet('en','ru')][string]$Language='en',
 [switch]$Resume,
 [switch]$Focused,
 [string]$Scope='',
 [ValidateSet('standard','low')][string]$ResourceMode='standard',
 [ValidateSet('download','own')][string]$ModelFiles='download',
 [switch]$VerbosePip,
 [switch]$PackageOnly,
 [string]$Repair='',
 [string]$BridgeConfig=''
)
$ErrorActionPreference='Stop'
$targetRoot=$PSScriptRoot
$items=$Scope -split ','
if($Focused){
 if(!$env:EMBER_TARGET -or !$env:EMBER_SETUP_RUN_DIR){throw 'Repair requires a wizard attempt'}
 $targetRoot=$env:EMBER_TARGET
 if(!(Test-Path -LiteralPath (Join-Path $targetRoot 'VERSION') -PathType Leaf) -or !(Test-Path -LiteralPath (Join-Path $targetRoot 'ember_video/manage.py') -PathType Leaf)){throw 'Repair requires the existing Ember Video application directory'}
 $Resume=$false
 $cancelFile=Join-Path $targetRoot '.tools/setup/cancel.request'
 if(Test-Path -LiteralPath $cancelFile){Remove-Item -LiteralPath $cancelFile}
 $Tools=if('git' -in $items){'all'}else{'required'}
}
function Assert-EmberComponents([string]$Value){
 if($Value -in @('all','core')){return}
 $valid=@('audio','dubbing','image','video','training')
 foreach($item in ($Value -split ',')){if($item -notin $valid){throw "Unknown component: $item"}}
}
Assert-EmberComponents $Components
if($Components -eq 'core' -and -not $PSBoundParameters.ContainsKey('Models')){$Models='none'}
if($Components -eq 'core' -and -not $PSBoundParameters.ContainsKey('Packs')){$Packs='none'}
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$OutputEncoding=[Console]::OutputEncoding
$env:PYTHONUTF8='1'
$env:PYTHONUNBUFFERED='1'
function Stage([string]$Key){
 $script:activeStage=$Key
 $state=Join-Path $targetRoot '.tools/setup'
 New-Item -ItemType Directory -Force -Path $state|Out-Null
 if(Test-Path -LiteralPath (Join-Path $state 'cancel.request')){throw 'Installation stop requested by user'}
 Write-Output ('EMBER_STAGE:'+ $Key)
 if(!$script:ownRun){return}
 $line=(Get-Date -Format o)+' '+$Key+[Environment]::NewLine
 $f=[IO.File]::Open((Join-Path $script:runDir 'summary.log'),[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
 try{$bytes=[Text.Encoding]::UTF8.GetBytes($line);$f.Write($bytes,0,$bytes.Length);$f.Flush($true)}finally{$f.Dispose()}
}
$installRoot=[IO.Path]::GetPathRoot([IO.Path]::GetFullPath($targetRoot))
if($installRoot.StartsWith('\\') -or ([IO.DriveInfo]::new($installRoot)).DriveType -ne [IO.DriveType]::Fixed){
 throw 'Ember Video requires a local fixed disk. Choose C: or another local fixed drive, not a VMware shared folder or network drive.'
}
Set-Location -LiteralPath $targetRoot
$journalDir=Join-Path $targetRoot '.tools/setup'
New-Item -ItemType Directory -Force -Path $journalDir|Out-Null
$script:ownRun=!$env:EMBER_SETUP_RUN_DIR
if($script:ownRun){
 $script:runDir=Join-Path $journalDir ('runs/'+(Get-Date -Format 'yyyy-MM-dd_HH-mm-ss')+'_'+[guid]::NewGuid().ToString('N').Substring(0,8))
 $setupLock=[IO.File]::Open((Join-Path $journalDir 'install.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
}else{$script:runDir=$env:EMBER_SETUP_RUN_DIR}
New-Item -ItemType Directory -Force -Path $script:runDir|Out-Null
function Write-RunManifest([string]$Status){
 if(!$script:ownRun){return}
 $target=Join-Path $script:runDir 'manifest.json'
 $tmp=$target+'.tmp'
 $record=@{attempt=(Split-Path $script:runDir -Leaf);status=$Status;resource_mode=$ResourceMode;version=(Get-Content -Raw -LiteralPath (Join-Path $targetRoot 'VERSION')).Trim();timestamp=(Get-Date -Format o)}
 [IO.File]::WriteAllText($tmp,($record|ConvertTo-Json -Compress))
 if([IO.File]::Exists($target)){[IO.File]::Replace($tmp,$target,[NullString]::Value)}else{[IO.File]::Move($tmp,$target)}
}
$finishReceipt=Join-Path $journalDir 'setup-finish.json'
if(!$Focused -and (Test-Path -LiteralPath $finishReceipt)){Move-Item -LiteralPath $finishReceipt -Destination (Join-Path $journalDir ('finish-'+[guid]::NewGuid().ToString('N')+'.json'))}
if($Resume){
 if(Test-Path -LiteralPath (Join-Path $journalDir 'attempt-options.json')){
  Copy-Item -LiteralPath (Join-Path $journalDir 'attempt-options.json') -Destination (Join-Path $journalDir ('options-'+[guid]::NewGuid().ToString('N')+'.json'))
 }
 $previous=Join-Path $journalDir 'attempt-options.json'
 if(Test-Path -LiteralPath $previous){
  try{$saved=Get-Content -LiteralPath $previous -Raw|ConvertFrom-Json}catch{$saved=$null;Write-Warning 'Saved installer options could not be read; using current selections and defaults'}
  if($null -ne $saved){
  if(-not $PSBoundParameters.ContainsKey('Components')){$Components=$saved.components}
  if(-not $PSBoundParameters.ContainsKey('Models') -and $null -ne $saved.models){$Models=$saved.models}
  if(-not $PSBoundParameters.ContainsKey('Packs') -and $null -ne $saved.packs){$Packs=$saved.packs}
  if(-not $PSBoundParameters.ContainsKey('Tools') -and $null -ne $saved.tools){$Tools=$saved.tools}
  if(-not $PSBoundParameters.ContainsKey('Compute')){$Compute=$saved.compute}
  if(-not $PSBoundParameters.ContainsKey('Language')){$Language=$saved.language}
  if(-not $PSBoundParameters.ContainsKey('ModelFiles') -and $saved.model_files -in @('download','own')){$ModelFiles=$saved.model_files}
  if(-not $PSBoundParameters.ContainsKey('ResourceMode') -and $saved.resource_mode -in @('standard','low')){$ResourceMode=$saved.resource_mode}
  }
 }
 $cancelMarker=Join-Path $journalDir 'cancel.request'
 if(Test-Path -LiteralPath $cancelMarker){Remove-Item -LiteralPath $cancelMarker}
}
function Save-AttemptOptions($Options){
 if($Focused){return}
 $target=Join-Path $journalDir 'attempt-options.json'
 $tmp=$target+'.tmp'
 [IO.File]::WriteAllText($tmp,($Options|ConvertTo-Json -Compress))
 if([IO.File]::Exists($target)){[IO.File]::Replace($tmp,$target,[NullString]::Value)}else{[IO.File]::Move($tmp,$target)}
}
Assert-EmberComponents $Components
Write-RunManifest 'running'
$runStatus='failed'
Save-AttemptOptions (@{components=$Components;models=$Models;packs=$Packs;tools=$Tools;compute=$Compute;language=$Language;resource_mode=$ResourceMode;model_files=$ModelFiles})
# The GUI writes sanitized stdout. Avoid a second raw transcript with credentials.
Write-Output ('INSTALL_PLAN '+(@{components=$Components;models=$Models;model_files=$ModelFiles;packs=$Packs;tools=$Tools;compute=$Compute;repair=$Repair;reason='explicit_parameters_then_saved_defaults'}|ConvertTo-Json -Compress))
$toolsRoot=Join-Path $targetRoot '.tools'
$tempRoot=if($ResourceMode -eq 'low'){$script:runDir}else{[IO.Path]::GetTempPath()}
$downloads=Join-Path $tempRoot ('setup-'+[guid]::NewGuid().ToString('N').Substring(0,8))
if(([IO.DriveInfo]::new([IO.Path]::GetPathRoot($downloads))).AvailableFreeSpace -lt 2GB){
 throw 'Insufficient space for prerequisite downloads and extraction'
}
$oldTemp=$env:TEMP;$oldTmp=$env:TMP
New-Item -ItemType Directory -Force -Path $downloads|Out-Null
$env:TEMP=$downloads;$env:TMP=$downloads
try{
$pythonHome=Join-Path $toolsRoot 'python312'
if(!$Focused -or 'python' -in $items){New-Item -ItemType Directory -Force -Path $downloads,$pythonHome | Out-Null}
$python=Join-Path $pythonHome 'python.exe'
. (Join-Path $PSScriptRoot 'scripts\windows_preflight.ps1')
Stage 'stage_detect'
if($Focused){
 $inventory=@{}
 if($Components -ne 'core' -or $Models -notin @('none','he-pronunciation')){
  $hw=Get-EmberInventory -HardwareOnly
  $hw|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $script:runDir 'hardware-inventory.json') -Encoding UTF8
  if($Compute -notin $hw.available_profiles -or ![IO.File]::Exists((Join-Path $targetRoot '.tools/setup/attempt-options.json'))){$Compute=$hw.profile}
 }
 $env:EMBER_SETUP_PROFILE=$Compute
 if('python' -in $items){$inventory.python=Get-EmberPython $python}
 if('vc' -in $items){$inventory.vc=Get-EmberVC}
 if('git' -in $items){$inventory.git=Get-EmberGit}
 Write-Output ('REPAIR_PREREQUISITES '+($inventory|ConvertTo-Json -Compress))
}else{
$inventory=Get-EmberInventory $python
Write-Output ('DEPENDENCIES '+($inventory | ConvertTo-Json -Depth 6 -Compress))
foreach($tool in @('ffmpeg','ffprobe','blender','magick','sox','git','chrome','msedge','firefox','node','nvidia-smi','vulkaninfo','yt-dlp')){
 $cmd=Get-Command ($tool+'.exe') -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
 $candidate=if($cmd){$cmd.Source}else{$null}
 if(!$candidate){
  $key="SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\$tool.exe"
  foreach($scope in @('HKCU','HKLM')){
   $reg=Get-Item -LiteralPath ("${scope}:\$key") -ErrorAction SilentlyContinue
   if($reg){$candidate=$reg.GetValue('');if($candidate){break}}
  }
 }
 if($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)){
  Write-Output ('TOOL '+$tool+' version='+(Get-Item -LiteralPath $candidate).VersionInfo.FileVersion+' path='+$candidate)
 }else{Write-Output ('TOOL '+$tool+' not_detected_in_path_or_registry')}
}
$requestedCompute=$Compute
if($PackageOnly -and -not $inventory.virtual_machine){throw 'Package-only test requires a detected virtual machine.'}
if($PackageOnly -and $Compute -eq 'auto'){throw 'Select an explicit package profile for VM testing.'}
if(-not $PackageOnly -and ($Compute -eq 'auto' -or $Compute -notin $inventory.available_profiles)){
 $Compute=$inventory.profile
 if($Compute -notin $inventory.available_profiles){$Compute='cpu'}
 if($requestedCompute -ne 'auto'){Write-Output ('EMBER_HARDWARE_FALLBACK: '+$requestedCompute+' -> '+$Compute+' (compatible GPU not detected)')}
}
$env:EMBER_SETUP_PROFILE=$Compute
if($PackageOnly){Write-Output ('VM PACKAGE-ONLY TEST: '+$Compute+'; accelerator not validated; no driver installation or inference.')}
$env:MAX_JOBS='2';$env:OMP_NUM_THREADS='2';$env:MKL_NUM_THREADS='2'
Save-AttemptOptions (@{components=$Components;models=$Models;packs=$Packs;tools=$Tools;compute=$Compute;requested_compute=$requestedCompute;package_only=[bool]$PackageOnly;language=$Language;resource_mode=$ResourceMode;model_files=$ModelFiles})
$setupDir=Join-Path $toolsRoot 'setup'
New-Item -ItemType Directory -Force -Path $setupDir|Out-Null
$inventory|Add-Member -NotePropertyName selected_profile -NotePropertyValue $Compute -Force
$inventory|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $setupDir 'hardware-inventory.json') -Encoding UTF8
Write-Output ('Selected hardware profile: '+$Compute+'; graphics drivers unchanged.')
}
if($inventory.python.status -eq 'reuse'){$python=$inventory.python.path;Write-Output ('Reusing Python '+$inventory.python.version+' at '+$python)}

function Fetch-Signed([string]$Url,[string]$Path,[string]$Publisher){
 $cache=Join-Path $toolsRoot 'cache/signed-prerequisites'
 New-Item -ItemType Directory -Force -Path $cache|Out-Null
 $name=[IO.Path]::GetFileName($Path)
 $saved=Join-Path $cache $name
 for($attempt=0;$attempt -le 3;$attempt++){
  $candidate=if($attempt -eq 0){$saved}else{"$Path.part.exe"}
  if($attempt -eq 0 -and !(Test-Path -LiteralPath $saved -PathType Leaf)){continue}
  try{
   if($attempt -gt 0){
    Write-Output ("DOWNLOAD name=$name attempt=$attempt")
    Write-Output 'EMBER_TRANSFER: 0|1|closed'
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -Uri $Url -OutFile $candidate
   }
   $sig=Get-AuthenticodeSignature -LiteralPath $candidate
   if($sig.Status -ne 'Valid' -or !$sig.SignerCertificate -or !$sig.SignerCertificate.Subject.Contains($Publisher)){throw 'Invalid prerequisite signature'}
   $item=Get-Item -LiteralPath $candidate
   if($attempt -eq 0 -and $Publisher -eq 'Microsoft Corporation' -and $item.LastWriteTimeUtc -lt [DateTime]::UtcNow.AddDays(-7)){continue}
   $hash=(Get-FileHash -Algorithm SHA256 -LiteralPath $candidate).Hash
   Copy-Item -LiteralPath $candidate -Destination $Path -Force
   if((Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash -ne $hash){throw 'Staging integrity mismatch'}
   if($attempt -gt 0){Copy-Item -LiteralPath $Path -Destination $saved -Force}
   Write-Output ("PREREQUISITE name=$name bytes="+$item.Length+" sha256=$hash signature=valid publisher=$Publisher attempt=$attempt")
   Write-Output 'EMBER_TRANSFER: 1|1|closed'
   return
  }catch{
   Write-Output ("PREREQUISITE_FAILED name=$name attempt=$attempt reason="+$_.Exception.GetType().Name)
   if($attempt -eq 3){throw "Signed prerequisite unavailable: $name"}
   if($attempt -gt 0){Start-Sleep -Seconds (2*$attempt)}
  }
 }
}
if(!$Focused -or 'python' -in $items){
Write-Output 'EMBER_COUNT: prerequisites|0|3|0'
Stage 'stage_python'
$env:EMBER_PYTHON_PROBE_LOG=Join-Path $script:runDir 'python-probe.log'
Write-Output 'EMBER_CATEGORY: system|0|3|0'
Write-Output 'EMBER_INSTALL_BATCH: 0|1|closed'
function Resolve-SetupPython {
 $result=Get-EmberPython $python
 for($attempt=0;$result.status -ne 'reuse' -and $attempt -lt 5;$attempt++){
  Start-Sleep -Seconds 2
  $result=Get-EmberPython $python
 }
 return $result
}
if($inventory.python.status -ne 'reuse'){
 $python=Join-Path $pythonHome 'python.exe'
 $file=Join-Path $downloads 'python-3.12.10-amd64.exe'
 Fetch-Signed 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' $file 'Python Software Foundation'
 $log=Join-Path $script:runDir ('python-install-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
 $argsPython=@('/quiet','/norestart','/log',('"'+$log+'"'),'InstallAllUsers=0',('TargetDir="'+$pythonHome+'"'),'Include_launcher=0','Include_test=0','Include_doc=0','Include_exe=1','Include_lib=1','Include_pip=1','PrependPath=0','Shortcuts=0')
 $p=Start-Process -FilePath $file -ArgumentList $argsPython -Wait -PassThru
 Write-Output ("Python installer exit="+$p.ExitCode+" log="+$log)
 if($p.ExitCode -notin @(0,3010)){throw "Python installation failed: $($p.ExitCode); see $log"}
}
$resolvedPython=Resolve-SetupPython
if($resolvedPython.status -ne 'reuse' -and $inventory.python.status -ne 'reuse'){
 $repairLog=Join-Path $script:runDir ('python-repair-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
 Write-Output 'Python verification failed; attempting installer repair'
 $p=Start-Process -FilePath $file -ArgumentList @('/repair','/quiet','/norestart','/log',('"'+$repairLog+'"')) -Wait -PassThru
 Write-Output ("Python repair exit="+$p.ExitCode+" log="+$repairLog)
 $resolvedPython=Resolve-SetupPython
}
if($resolvedPython.status -ne 'reuse'){throw "Compatible Python 3.12 x64 with venv and ensurepip is required; expected $python; see Python installer and probe logs in $script:runDir"}
$python=$resolvedPython.path
Write-Output ('COMPLETED Python '+$resolvedPython.version)
Write-Output 'EMBER_INSTALL_BATCH: 1|1|closed'
Write-Output 'EMBER_CATEGORY: system|1|3|0'
Write-Output 'EMBER_COUNT: prerequisites|1|3|0'
}
if(!$Focused -or 'vc' -in $items){
Stage 'stage_vc'
Write-Output 'EMBER_CATEGORY: system|1|3|0'
Write-Output 'EMBER_INSTALL_BATCH: 0|1|closed'
if($inventory.vc.status -eq 'reuse'){Write-Output ('Reusing Visual C++ '+$inventory.vc.version)}else{
$vc=Join-Path $downloads 'vc_redist.x64.exe'
Fetch-Signed 'https://aka.ms/vc14/vc_redist.x64.exe' $vc 'Microsoft Corporation'
$vcLog=Join-Path $script:runDir ('vc-install-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
$p=Start-Process -FilePath $vc -ArgumentList @('/install','/quiet','/norestart','/log',('"'+$vcLog+'"')) -Wait -PassThru
Write-Output ('VC++ installer exit='+$p.ExitCode+' log='+$vcLog)
if($p.ExitCode -notin @(0,1638,3010)){throw "VC++ runtime installation failed: $($p.ExitCode)"}
}
Write-Output 'COMPLETED Visual C++ prerequisite'
Write-Output 'EMBER_INSTALL_BATCH: 1|1|closed'
Write-Output 'EMBER_CATEGORY: system|2|3|0'
Write-Output 'EMBER_COUNT: prerequisites|2|3|0'
}
if(!$Focused -or 'git' -in $items){
Stage 'stage_git'
Write-Output 'EMBER_CATEGORY: system|2|3|0'
Write-Output 'EMBER_INSTALL_BATCH: 0|1|closed'
$requiresGit=($Models -eq 'all' -and $Components -in @('all')) -or ((($Models -eq 'all') -or (($Models -split ',') | Where-Object {$_ -in @('cosyvoice','enhance')})) -and (($Components -split ',') | Where-Object {$_ -in @('all','audio','training')})) -or ($Compute -eq 'cuda' -and (($Components -split ',') | Where-Object {$_ -in @('all','video')}) -and ($Models -eq 'all' -or 'ltx' -in ($Models -split ',')))
if($Tools -eq 'all' -or $requiresGit){
 if($inventory.git.status -eq 'reuse'){$env:Path=(Split-Path $inventory.git.path -Parent)+';'+$env:Path;Write-Output ('Reusing '+$inventory.git.version)}else{
  if(-not (Get-Command winget.exe -ErrorAction SilentlyContinue)){throw 'Git for Windows required for source engines. Install Git or use core setup.'}
  & winget install --id Git.Git --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity --log (Join-Path $script:runDir ('git-install-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log'))
  if($LASTEXITCODE -ne 0){throw "Git installation failed: $LASTEXITCODE"}
  $installedGit=Get-EmberGit
  if($installedGit.status -ne 'reuse'){throw 'Compatible Git not found after installation'}
  $env:Path=(Split-Path $installedGit.path -Parent)+';'+$env:Path
 }
}
Write-Output 'COMPLETED Git prerequisite decision'
Write-Output 'EMBER_INSTALL_BATCH: 1|1|closed'
Write-Output 'EMBER_CATEGORY: system|3|3|0'
Write-Output 'EMBER_COUNT: prerequisites|3|3|0'
}
if($Focused){
 foreach($toolId in @('python','vc','git')){
  if($toolId -in $items){
   $action=if($inventory[$toolId].status -eq 'reuse'){'reused'}else{'installed'}
   Write-Output ("REPAIR_TOOL component=$toolId outcome=$action")
  }
 }
}
if($Focused -and $Components -eq 'core' -and $Models -eq 'none' -and $Packs -eq 'none' -and 'core' -notin $items -and 'media' -notin $items){exit 0}
Stage 'stage_dependencies'
$setupArgs=@('scripts/online_setup.py','--components',$Components,'--compute',$Compute,'--models',$Models,'--packs',$Packs,'--resource-mode',$ResourceMode,'--model-files',$ModelFiles,'--run-dir',$script:runDir)
if($VerbosePip){$setupArgs+='--verbose-pip'}
if($Repair){$setupArgs+=@('--repair',$Repair)}
if($PackageOnly){$setupArgs+='--package-only'}
if($Focused){
 $setupArgs[0]=Join-Path $PSScriptRoot 'scripts/online_setup.py'
 $setupArgs+='--focused'
 if('core' -in $items){$setupArgs+='--include-core'}
 if('media' -in $items){$setupArgs+='--media-tools'}
}
& $python @setupArgs
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
Write-Output 'COMPLETED dependency provisioning'
if($Focused){exit 0}
$bridgeWarning=''
if(!$BridgeConfig){
 $localBridge=Join-Path $targetRoot 'EmberVideo-PrivateBridge.json'
 if(Test-Path -LiteralPath $localBridge -PathType Leaf){$BridgeConfig=$localBridge}
}
if($BridgeConfig){
 Stage 'stage_bridge'
 & $python 'scripts/configure_legacy_bridge.py' $BridgeConfig *> $null
 if($LASTEXITCODE -ne 0){$bridgeWarning='Private secure bridge configuration failed; local MCP remains available';Write-Warning $bridgeWarning}
}
$finishWarnings=@()
$summary=Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $setupDir 'online-install.json') | ConvertFrom-Json
if($summary.status -ne 'installed'){$finishWarnings+=('Provisioning '+$summary.status+' failed='+($summary.failed -join ','))}
Write-Output ('PROVISIONING_RESULT '+$summary.status+' completed='+($summary.completed -join ',')+' failed='+($summary.failed -join ','))
if($bridgeWarning){$finishWarnings+=$bridgeWarning}
Stage 'stage_shortcuts'
try{
$setupDir=Join-Path $toolsRoot 'setup'
New-Item -ItemType Directory -Force -Path $setupDir | Out-Null
[IO.File]::WriteAllText((Join-Path $setupDir 'language.txt'),$Language)
$tray=Join-Path $targetRoot 'EmberTray.exe'
if(-not (Test-Path -LiteralPath $tray)){
 $compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
 if(-not (Test-Path $compiler)){throw 'Windows .NET Framework compiler is required for source-only installation'}
 & $compiler /nologo /target:winexe /main:EmberTray /platform:x64 "/out:$tray" "/win32icon:$targetRoot\assets\installer\ember.ico" "/resource:$targetRoot\scripts\setup-strings.tsv,EmberStrings" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "$targetRoot\scripts\EmberTray.cs" "$targetRoot\scripts\EmberBrand.cs"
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
  $s.WorkingDirectory=$targetRoot;$s.Save()
 }
}
}catch{
 $finishWarnings+=('Shortcut setup: '+$_.Exception.Message)
 Write-Warning $finishWarnings[-1]
}
try{
 # Lists Ember in Windows Settings > Installed apps, for this user only.
 $entry='HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EmberVideo'
 $app=Join-Path $targetRoot 'EmberTray.exe'
 New-Item -Path $entry -Force | Out-Null
 $version=([IO.File]::ReadAllText((Join-Path $targetRoot 'VERSION'))).Trim()
 foreach($pair in @(@('DisplayName','Ember Video'),@('DisplayVersion',$version),@('Publisher','Ember Video'),@('InstallLocation',[string]$targetRoot),@('DisplayIcon',"$app,0"),@('UninstallString',('"'+$app+'" --uninstall')))){
  New-ItemProperty -Path $entry -Name $pair[0] -Value $pair[1] -PropertyType String -Force | Out-Null
 }
 foreach($name in @('NoModify','NoRepair')){New-ItemProperty -Path $entry -Name $name -Value 1 -PropertyType DWord -Force | Out-Null}
}catch{
 $finishWarnings+=('Uninstall entry: '+$_.Exception.Message)
 Write-Warning $finishWarnings[-1]
}
$finishStatus=if($finishWarnings.Count){'installed_with_warnings'}else{'installed'}
@{status=$finishStatus;warnings=@($finishWarnings);timestamp=(Get-Date -Format o)}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath (Join-Path $setupDir 'setup-finish.json') -Encoding UTF8
Write-Output ('INSTALL_SUMMARY status='+$finishStatus+' version='+(Get-Content -LiteralPath (Join-Path $targetRoot 'VERSION') -Raw).Trim())
Stage 'stage_done'
$runStatus=$finishStatus
Write-Host 'Ember Video installation completed. Application not started.'

exit 0
}catch{
 Write-Output ("EMBER_FAILURE: prerequisites / "+$script:activeStage)
 throw
}finally{
 if(Test-Path -LiteralPath (Join-Path $journalDir 'cancel.request')){$runStatus='interrupted'}
 try{Write-RunManifest $runStatus}finally{if($setupLock){$setupLock.Dispose()}}
 $env:TEMP=$oldTemp;$env:TMP=$oldTmp
 try{Remove-Item -LiteralPath $downloads -Recurse -Force -ErrorAction Stop}catch{Write-Warning ('Temporary setup cleanup: '+$_.Exception.Message)}
}
