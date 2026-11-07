param([ValidateSet('start','stop','restart','status')][string]$Action='start')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
& '.venv/Scripts/python.exe' 'ember_video/manage.py' $Action
exit $LASTEXITCODE
