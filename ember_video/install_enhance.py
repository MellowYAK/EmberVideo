"""Pinned inference-only Windows installation; original upstream source retained."""
from pathlib import Path
import subprocess,shutil,re,sys
ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/'.tools/voice'
SOURCE='8e978149bfe8abab3eb77d965d579a111afdb0ff'

def install_runtime():
    source=HOME/'resemble-source'
    if not source.exists():subprocess.run(['git','clone','https://github.com/resemble-ai/resemble-enhance.git',str(source)],check=True)
    subprocess.run(['git','-C',str(source),'checkout',SOURCE],check=True)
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
    p=runtime/'source-revision'
    p.write_text(SOURCE,encoding='ascii')

def main():
    # Keep direct provisioning on the same integrity and repair path as the installer.
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT/'scripts'))
    from online_setup import check_cancel, event, fetch, voice_engine
    from component_state import Inventory, repair_enhance, enhance_issues
    inventory=Inventory('system',set(),event,check_cancel)
    inventory.component='voice-enhance'
    repair_enhance(fetch,inventory)
    voice_engine(HOME/'venv/Scripts/python.exe','enhance',inventory)
    issues=enhance_issues(inventory)
    if issues:
        raise ValueError('Enhance integrity mismatch: '+str(issues))

if __name__=='__main__':main()
