param(
 [ValidateSet('all','core','audio','dubbing','image','video','training')][string]$Components='all',
 [ValidateSet('cuda','cpu')][string]$Compute='cuda'
)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$tools=Join-Path $PSScriptRoot '.tools'
$downloads=Join-Path $tools 'downloads'
$pythonHome=Join-Path $tools 'python312'
New-Item -ItemType Directory -Force -Path $downloads,$pythonHome | Out-Null
$python=Join-Path $pythonHome 'python.exe'
function Fetch-Signed([string]$Url,[string]$Path,[string]$Publisher){
 if(-not (Test-Path -LiteralPath $Path)){Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile "$Path.part";Move-Item -LiteralPath "$Path.part" -Destination $Path -Force}
 $sig=Get-AuthenticodeSignature -LiteralPath $Path
 if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch $Publisher){throw "Invalid installer signature: $Path"}
}
if(-not (Test-Path -LiteralPath $python)){
 $file=Join-Path $downloads 'python-3.12.10-amd64.exe'
 Fetch-Signed 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' $file 'Python Software Foundation'
 $p=Start-Process -FilePath $file -ArgumentList @('/quiet','InstallAllUsers=0',('TargetDir="'+$pythonHome+'"'),'Include_launcher=0','Include_test=0','Include_doc=0','Include_pip=1','PrependPath=0','Shortcuts=0') -Wait -PassThru
 if($p.ExitCode -notin @(0,3010)){throw "Python installation failed: $($p.ExitCode)"}
}
if(-not (Test-Path -LiteralPath $python)){throw 'Local Python installation not found'}
$vc=Join-Path $downloads 'vc_redist.x64.exe'
Fetch-Signed 'https://aka.ms/vc14/vc_redist.x64.exe' $vc 'Microsoft Corporation'
$p=Start-Process -FilePath $vc -ArgumentList '/install /quiet /norestart' -Wait -PassThru
if($p.ExitCode -notin @(0,1638,3010)){throw "VC++ runtime installation failed: $($p.ExitCode)"}
if($Components -in @('all','audio','video','training')){
 if(-not (Get-Command git.exe -ErrorAction SilentlyContinue)){
  if(-not (Get-Command winget.exe -ErrorAction SilentlyContinue)){throw 'Git for Windows required for source engines. Install Git or use core setup.'}
  & winget install --id Git.Git --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
  if($LASTEXITCODE -ne 0){throw "Git installation failed: $LASTEXITCODE"}
  foreach($path in @("$env:ProgramFiles\Git\cmd","$env:LOCALAPPDATA\Programs\Git\cmd")){if(Test-Path "$path\git.exe"){$env:Path="$path;$env:Path"}}
 }
}
& $python 'scripts/online_setup.py' --components $Components --compute $Compute
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
$desktop=[Environment]::GetFolderPath('Desktop')
if($desktop){
 $w=New-Object -ComObject WScript.Shell
 $s=$w.CreateShortcut((Join-Path $desktop 'Ember Video.lnk'))
 $s.TargetPath='powershell.exe'
 $s.Arguments='-NoProfile -ExecutionPolicy Bypass -File "'+(Join-Path $PSScriptRoot 'start.ps1')+'"'
 $s.WorkingDirectory=$PSScriptRoot;$s.Save()
}
Write-Host 'Ember Video installation completed. Application not started.'
