"""Pinned inference-only Windows installation; original upstream source retained."""
from pathlib import Path
import subprocess,shutil,re
ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/'.tools/voice'
SOURCE='8e978149bfe8abab3eb77d965d579a111afdb0ff'
MODEL='4e3510ce4a8391159f665903544c5150bee7b2cb'

def main():
    source=HOME/'resemble-source';target=HOME/'enhance-venv'
    if not source.exists():subprocess.run(['git','clone','https://github.com/resemble-ai/resemble-enhance.git',str(source)],check=True)
    subprocess.run(['git','-C',str(source),'checkout',SOURCE],check=True)
    if not (target/'Scripts/python.exe').exists():subprocess.run([str(HOME/'venv/Scripts/python.exe'),'-m','venv',str(target)],check=True)
    runtime=HOME/'resemble-runtime'
    shutil.copytree(source/'resemble_enhance',runtime/'resemble_enhance',dirs_exist_ok=True)
    shutil.copy2(source/'LICENSE',runtime/'LICENSE')
    # Training imports are unused at inference; remove them from the separate copy.
    for kind,cls in [('denoiser','Denoiser'),('enhancer','Enhancer')]:
        p=runtime/'resemble_enhance'/kind/'inference.py';s=p.read_text(encoding='utf-8')
        s=s.replace('from .train import '+cls+', HParams','from .'+kind+' import '+cls+'\nfrom .hparams import HParams')
        s=s.replace('torch.load(path, map_location="cpu")','torch.load(path, map_location="cpu", weights_only=False)')
        p.write_text(s,encoding='utf-8')
    p=runtime/'resemble_enhance/enhancer/enhancer.py';s=p.read_text(encoding='utf-8')
    s=s.replace('from ..utils.distributed import global_leader_only\n','').replace('from ..utils.train_loop import TrainLoop\n','')
    s=re.sub(r'    @global_leader_only\n.*?(?=    def _may_denoise)', '    def _visualize(self, original_mel, denoised_mel):\n        return\n\n',s,flags=re.S)
    p.write_text(s,encoding='utf-8')
    (target/'Lib/site-packages/shared_audio.pth').write_text('\n'.join(map(str,[HOME/'espeech-venv/Lib/site-packages',HOME/'venv/Lib/site-packages',runtime]))+'\n',encoding='utf-8')
    subprocess.run([str(target/'Scripts/python.exe'),str(ROOT/'scripts/setup_pip_progress.py'),'install','omegaconf==2.3.0','resampy==0.4.3','tabulate==0.9.0'],check=True)
    code="import os; from huggingface_hub import snapshot_download; snapshot_download('ResembleAI/resemble-enhance',revision="+repr(MODEL)+",local_dir="+repr(str(HOME/'models/resemble-enhance'))+",allow_patterns=['enhancer_stage2/*','README.md'],max_workers=1 if os.environ.get('EMBER_SETUP_LOW_RESOURCE') else 8)"
    subprocess.run([str(HOME/'venv/Scripts/python.exe'),'-c',code],check=True)
    hp=HOME/'models/resemble-enhance/enhancer_stage2/hparams.yaml'
    original=hp.with_suffix('.upstream.yaml')
    if not original.exists():shutil.copy2(hp,original)
    config=original.read_text(encoding='utf-8')
    config=re.sub(r'(fg_dir|bg_dir|rir_dir): !!python/object/apply:pathlib.PosixPath\n- data\n- (fg|bg|rir)',r'\1: data/\2',config)
    hp.write_text(config,encoding='utf-8')

if __name__=='__main__':main()
