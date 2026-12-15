param([ValidateSet('start','open','stop','restart','status')][string]$Action='start')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$tray=Join-Path $PSScriptRoot 'EmberTray.exe'
if($Action -in @('start','open')){Start-Process -FilePath $tray -WorkingDirectory $PSScriptRoot;exit}
if($Action -eq 'stop'){Start-Process -FilePath $tray -ArgumentList '--exit' -Wait;exit}
if($Action -eq 'restart'){Start-Process -FilePath $tray -ArgumentList '--exit' -Wait;Start-Process -FilePath $tray -WorkingDirectory $PSScriptRoot;exit}
& '.venv/Scripts/python.exe' 'ember_video/manage.py' status
exit $LASTEXITCODE
