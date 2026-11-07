$projectRoot=Split-Path -Parent $PSScriptRoot
$catalog=Get-Content -LiteralPath (Join-Path $projectRoot 'app/locales/he.json') -Encoding UTF8 -Raw | ConvertFrom-Json
$videoRoot=Join-Path (Split-Path -Parent (Get-Item -LiteralPath (Join-Path $projectRoot '.tools/voice')).Target) ''
if (-not $videoRoot -or -not (Test-Path -LiteralPath $videoRoot)) { throw $catalog.'server.video.invalid' }
$videoRoot=(Resolve-Path -LiteralPath $videoRoot).Path
$python=Join-Path $projectRoot '.venv/Scripts/pythonw.exe'
if (-not (Test-Path -LiteralPath $python)) { throw $catalog.'server.video.invalid' }
$shell=New-Object -ComObject WScript.Shell
foreach ($destination in @($videoRoot,[Environment]::GetFolderPath('Desktop'))) {
  $shortcut=$shell.CreateShortcut((Join-Path $destination 'Ember Video.lnk'))
  $shortcut.TargetPath=$python
  $shortcut.Arguments='"'+(Join-Path $projectRoot 'ember_video/manage.py')+'" open'
  $shortcut.WorkingDirectory=$projectRoot
  $shortcut.Description=$catalog.'server.video.hub_shortcut'
  $shortcut.WindowStyle=7
  $shortcut.Save()
}
$shortcut=$shell.CreateShortcut((Join-Path $videoRoot 'Application.lnk'))
$shortcut.TargetPath=$projectRoot
$shortcut.Description=$catalog.'server.video.hub_folder_note'
$shortcut.Save()
