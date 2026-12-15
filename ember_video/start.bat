@echo off
cd /d "%~dp0.."
if "%~1"=="" (start "" "EmberTray.exe") else (powershell.exe -NoProfile -ExecutionPolicy Bypass -File "start.ps1" %*)
