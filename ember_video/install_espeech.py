"""Install pinned Russian ESpeech model in an isolated audio overlay."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/'.tools/voice'
SOURCES={'ESpeech/ESpeech-TTS-1_RL-V2':'f582b6e5897fe8a5835059405a8439d13bdf7684','charactr/vocos-mel-24khz':'0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21'}

def main():
    base=HOME/'venv/Scripts/python.exe';target=HOME/'espeech-venv'
    if not (target/'Scripts/python.exe').exists():subprocess.run([str(base),'-m','venv',str(target)],check=True)
    (target/'Lib/site-packages/shared_audio.pth').write_text(str(HOME/'venv/Lib/site-packages')+'\n',encoding='utf-8')
    subprocess.run([str(target/'Scripts/python.exe'),str(ROOT/'scripts/setup_pip_progress.py'),'install','f5-tts==1.1.22','numpy==1.26.4','matplotlib==3.10.3','contourpy==1.3.2','pyarrow==20.0.0','datasets==3.6.0'],check=True)
    for repo,revision in SOURCES.items():
        code='import os; from huggingface_hub import snapshot_download; snapshot_download('+repr(repo)+',revision='+repr(revision)+',local_dir='+repr(str(HOME/'models'/repo.split('/')[-1]))+",max_workers=1 if os.environ.get('EMBER_SETUP_LOW_RESOURCE') else 8)"
        subprocess.run([str(base),'-c',code],check=True)

if __name__=='__main__':main()
