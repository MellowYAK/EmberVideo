param([switch]$Start)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$python=$null
foreach($candidate in @('python','python3')) {
    if(Get-Command $candidate -ErrorAction SilentlyContinue) {
        & $candidate -c 'import sys;sys.exit(0 if sys.version_info>=(3,12) else 1)' 2>$null
        if($LASTEXITCODE -eq 0){$python=$candidate;break}
    }
}
if(-not $python) {
    winget install --id Python.Python.3.12 --exact --source winget
    if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
    $python=Join-Path $env:LOCALAPPDATA 'Programs/Python/Python312/python.exe'
    if(-not (Test-Path -LiteralPath $python)){
        $python=Join-Path $env:ProgramFiles 'Python312/python.exe'
    }
}
$argsList=@('scripts/bootstrap.py')
if($Start){$argsList+='--start'}
& $python @argsList
exit $LASTEXITCODE
