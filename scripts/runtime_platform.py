"""Platform-specific executable paths and detached process options."""
import os,subprocess
from pathlib import Path

def python_in(folder,platform=None):
    return Path(folder)/('Scripts/python.exe' if (platform or os.name)=='nt' else 'bin/python')

def detached_options(platform=None):
    if (platform or os.name)!='nt':return {'start_new_session':True}
    startup=subprocess.STARTUPINFO()
    startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow=0
    return {'startupinfo':startup,'creationflags':subprocess.CREATE_NO_WINDOW}
