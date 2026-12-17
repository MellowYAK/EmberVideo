param([Parameter(Mandatory=$true)][string]$OutputDirectory,[switch]$SkipSyntaxValidation)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
if(-not $SkipSyntaxValidation){
foreach($relative in @('Setup.ps1','scripts/windows_preflight.ps1','scripts/build_windows_release.ps1')){
 $tokens=$null;$parseErrors=$null
 [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $root $relative),[ref]$tokens,[ref]$parseErrors)
 if($parseErrors.Count -gt 0){throw ("PowerShell syntax error in "+$relative+": "+(($parseErrors|ForEach-Object {$_.ToString()}) -join [Environment]::NewLine))}
 Write-Output ("Syntax verified: "+$relative)
}

$py=Get-Command python.exe -ErrorAction Stop
& $py.Source (Join-Path $root 'scripts/check_python_syntax.py')
if($LASTEXITCODE -ne 0){throw 'Python syntax validation failed'}
}
$py=Get-Command python.exe -ErrorAction Stop
$version=(Get-Content -LiteralPath (Join-Path $root VERSION) -Raw).Trim()
if($version -notmatch '^\d+\.\d+\.\d+(?:-rc\d+)?$'){throw 'Invalid VERSION'}
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if(-not (Test-Path $compiler)){throw 'C# compiler unavailable'}
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$out=(Resolve-Path -LiteralPath $OutputDirectory).Path
$manifestPath=Join-Path $out 'release-manifest.json'
$checksumsPath=Join-Path $out 'SHA256SUMS.txt'
if((Test-Path -LiteralPath $manifestPath) -or (Test-Path -LiteralPath $checksumsPath)){
 throw 'Output already has release metadata. Build into a new output directory.'
}
$defender=Get-MpComputerStatus -ErrorAction Stop
if(!$defender.AntivirusEnabled -or !$defender.RealTimeProtectionEnabled -or !$defender.AMServiceEnabled -or $defender.DefenderSignaturesOutOfDate -or !$defender.AntivirusSignatureVersion){
 throw 'Release validation requires active Microsoft Defender and current security intelligence.'
}
$platformRoot=Join-Path $env:ProgramData 'Microsoft\Windows Defender\Platform'
$platformScanner=Get-ChildItem -LiteralPath $platformRoot -Directory -ErrorAction SilentlyContinue |
 Where-Object { $_.Name -eq $defender.AMProductVersion -or $_.Name -like ($defender.AMProductVersion+'-*') } |
 ForEach-Object { Join-Path $_.FullName 'MpCmdRun.exe' } |
 Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
$scanner=if($platformScanner){$platformScanner}else{Join-Path $env:ProgramFiles 'Windows Defender\MpCmdRun.exe'}
if(!(Test-Path -LiteralPath $scanner -PathType Leaf)){throw 'Microsoft Defender scan tool unavailable'}
function Get-VerifiedReleaseHash([string]$File){
 $before=(Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
 Write-Host ("DEFENDER_SCAN file="+[IO.Path]::GetFileName($File)+" sha256="+$before)
 # Diagnostic custom scan checks archives and ignores exclusions. Real-time protection stays active.
 $result=@(& $scanner -Scan -ScanType 3 -File $File -DisableRemediation 2>&1)
 $exitCode=$LASTEXITCODE
 foreach($line in $result){Write-Host $line}
 if($exitCode -ne 0){throw ("Defender did not clear this release artifact. Exit "+$exitCode+": "+$File)}
 $after=(Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
 if($before -cne $after){throw ("Artifact changed during validation: "+$File)}
 return $after
}
$assets=Join-Path $root 'assets\installer'
$art=Join-Path $out 'copper.zip'
& $py.Source -c "import pathlib,zipfile,sys; root=pathlib.Path(sys.argv[1]); z=zipfile.ZipFile(sys.argv[2],'w'); [z.write(f,f.relative_to(root).as_posix()) for f in sorted(root.rglob('*')) if f.is_file()]; z.close()" (Join-Path $assets 'copper') $art
if($LASTEXITCODE -ne 0){throw 'Artwork packaging failed'}
$tray=Join-Path $out 'EmberTray.exe'
& $compiler /nologo /codepage:65001 /main:EmberTray /target:winexe /platform:x64 "/out:$tray" "/win32icon:$assets\ember.ico" "/resource:$root\scripts\setup-strings.tsv,EmberStrings" /reference:System.Drawing.dll /reference:System.Windows.Forms.dll "$root\scripts\EmberBrand.cs" "$root\scripts\EmberTray.cs"
if($LASTEXITCODE -ne 0){throw 'Tray compiler failed'}
# The ZIP is created from the committed source. Artwork is versioned as release assets.
$zip=Join-Path $out ("EmberVideo-$version-source.zip")
$commit=$null
if(Test-Path -LiteralPath (Join-Path $root '.git')){
 $commit=(& git rev-parse HEAD | Select-Object -First 1)
 if(!$commit){throw 'Missing source commit'}
 & git archive --format=zip -o $zip HEAD
}else{
 & $py.Source (Join-Path $root 'scripts/archive_delivery.py') $zip
}
if($LASTEXITCODE -ne 0){throw 'Source archive failed'}
$setup=Join-Path $out ("EmberVideo-Setup-$version.exe")
& $compiler /nologo /codepage:65001 /main:Setup /target:winexe /platform:x64 "/out:$setup" "/win32icon:$assets\ember.ico" "/resource:$root\scripts\setup-strings.tsv,EmberStrings" "/resource:$root\scripts\windows_preflight.ps1,EmberPreflight" "/resource:$root\VERSION,EmberVersion" "/resource:$zip,EmberPayload" "/resource:$art,Copper" "/resource:$tray,EmberTrayBinary" /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll "$root\scripts\EmberBrand.cs" "$root\scripts\WindowsSetup.cs" "$root\scripts\Copper.cs"
if($LASTEXITCODE -ne 0){throw 'Setup compiler failed'}

# Optional diagnostic launcher; the EXE remains the normal entry point.
$launcher=Join-Path $out ("Launch-EmberVideo-Setup-$version.cmd")
$launchBody=@'
@echo off
setlocal
set "LOGDIR=%LOCALAPPDATA%\EmberVideo\Logs"
if not defined LOCALAPPDATA set "LOGDIR=%TEMP%\EmberVideo\Logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%" 2>nul
set "LOG=%LOGDIR%\setup-launcher.log"
set "EXE=%~dp0EmberVideo-Setup-__VERSION__.exe"
echo [%date% %time%] START "%EXE%">>"%LOG%"
if not exist "%EXE%" (
 echo Installer not found. Extract the entire ZIP first.
 echo Installer missing>>"%LOG%"
 pause
 exit /b 2
)
start "" /wait "%EXE%"
set "RC=%ERRORLEVEL%"
echo [%date% %time%] EXIT code=%RC%>>"%LOG%"
if not "%RC%"=="0" (
 echo Installer exit code: %RC%
 echo Log: "%LOG%"
 pause
)
exit /b %RC%
'@
[IO.File]::WriteAllText($launcher,$launchBody.Replace('__VERSION__',$version),[Text.Encoding]::ASCII)
$verified=[ordered]@{}
foreach($file in @($setup,$zip,$tray,$launcher)){
 $verified[$file]=Get-VerifiedReleaseHash -File $file
}
foreach($file in $verified.Keys){
 if((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() -cne $verified[$file]){
  throw ("Artifact changed after validation: "+$file)
 }
}
$hashes=foreach($file in $verified.Keys){$verified[$file]+'  '+[IO.Path]::GetFileName($file)}

# A release without this manifest cannot be consumed by the authenticated updater.
# Emit it beside the installer as a mandatory publication artifact.
$setupSha=$verified[$setup]
$manifest=[ordered]@{
 version=$version
 channel='rc'
 filename=[IO.Path]::GetFileName($setup)
 sha256=$setupSha
 git_commit=$commit
 source_sha256=$verified[$zip]
 defender_scan=[ordered]@{
  engine=$defender.AMEngineVersion
  platform=$defender.AMProductVersion
  signatures=$defender.AntivirusSignatureVersion
  scanned_utc=[DateTime]::UtcNow.ToString('o')
  artifacts=@($verified.Keys | ForEach-Object { [IO.Path]::GetFileName($_) })
 }
 size=(Get-Item $setup).Length
 notes=((Get-Content -Encoding UTF8 -LiteralPath (Join-Path $root CHANGELOG.md) -TotalCount 5) -join [Environment]::NewLine)
}
[IO.File]::WriteAllText($manifestPath,($manifest|ConvertTo-Json -Depth 4),(New-Object System.Text.UTF8Encoding($false)))
if(-not (Test-Path -LiteralPath $manifestPath)){throw 'Release manifest was not generated'}
$hashes+=((Get-FileHash -Algorithm SHA256 -LiteralPath $manifestPath).Hash.ToLowerInvariant()+'  release-manifest.json')
$hashes | Set-Content -Encoding ASCII -LiteralPath $checksumsPath
# GitHub release upload must include release-manifest.json along with SHA256SUMS.txt.
# Both files are mandatory: no installer should be published without them.
Get-Item $setup,$zip,$tray,$launcher,$manifestPath|Select-Object FullName,Length