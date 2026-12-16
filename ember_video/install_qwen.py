"""Install isolated Qwen overlay without replacing the working audio environment."""
from pathlib import Path
import subprocess,sys,json

ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/'.tools/voice'
REPO='Qwen/Qwen3-TTS-12Hz-1.7B-Base'
REVISION='fd4b254389122332181a7c3db7f27e918eec64e3'

def main():
    base=HOME/'venv/Scripts/python.exe';target=HOME/'qwen-venv'
    if not (target/'Scripts/python.exe').exists():subprocess.run([str(base),'-m','venv',str(target)],check=True)
    (target/'Lib/site-packages/shared_audio.pth').write_text(str(HOME/'venv/Lib/site-packages')+'\n',encoding='utf-8')
    subprocess.run([str(target/'Scripts/python.exe'),str(ROOT/'scripts/setup_pip_progress.py'),'install','qwen-tts==0.1.1'],check=True)
    code='import os; from huggingface_hub import snapshot_download; snapshot_download('+repr(REPO)+',revision='+repr(REVISION)+',local_dir='+repr(str(HOME/'models'/REPO.split('/')[-1]))+",max_workers=1 if os.environ.get('EMBER_SETUP_LOW_RESOURCE') else 8)"
    subprocess.run([str(base),'-c',code],check=True)

if __name__=='__main__':main()
