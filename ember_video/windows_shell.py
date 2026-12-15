"""Resolve Windows PowerShell without requiring an optional PS7 install."""
import os
import shutil
from pathlib import Path

def powershell_executable():
    modern=shutil.which('pwsh')
    if modern:
        return modern
    root=os.environ.get('SystemRoot',r'C:\\Windows')
    builtin=Path(root)/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    if builtin.is_file():
        return str(builtin)
    raise FileNotFoundError('PowerShell is required for Windows credential protection')
