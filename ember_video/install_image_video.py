"""Reproducible workstation-only install, all downloads and caches on voice volume."""
import json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HOME=(ROOT/'.tools/voice').resolve().parent/'i2v'
SOURCE='4b2d053057623ddd4d0a1d3e9cd28890e9ef487f'

def main():
    import json
    profile_path=Path(__file__).resolve().parents[1]/'.tools/setup/compute.json'
    if profile_path.exists():
        profile=json.loads(profile_path.read_text(encoding='utf-8-sig'))
        package_test=profile.get('package_only') is True and profile.get('package_profile')=='cuda' and os.environ.get('EMBER_SETUP_PROFILE')=='cuda'
        if profile.get('profile')!='cuda' and not package_test:
            raise SystemExit('Local video engine requires NVIDIA CUDA or explicit VM package test; skipped for this profile')
    HOME.mkdir(parents=True,exist_ok=True);(HOME/'tmp').mkdir(exist_ok=True)
    env=os.environ.copy();env.update(TEMP=str(HOME/'tmp'),TMP=str(HOME/'tmp'),PIP_CACHE_DIR=str(HOME/'pip-cache'),HF_HOME=str(HOME/'cache'))
    source=HOME/'source';base=ROOT/'.tools/voice/venv/Scripts/python.exe';py=HOME/'venv/Scripts/python.exe'
    def run(args):subprocess.run([str(x) for x in args],check=True,env=env)
    if not source.exists():
        env['GIT_LFS_SKIP_SMUDGE']='1'
        run(['git','clone','https://github.com/Lightricks/LTX-Video.git',source]);run(['git','-C',source,'checkout',SOURCE])
    if subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=SOURCE:raise RuntimeError('source_revision_mismatch')
    if not py.exists():run([base,'-m','venv',HOME/'venv'])
    (HOME/'venv/Lib/site-packages/shared_torch.pth').write_text(str((ROOT/'.tools/voice/venv/Lib/site-packages').resolve())+'\n',encoding='utf-8')
    run([py,str(ROOT/'scripts/setup_pip_progress.py'),'install','--no-deps','torchvision==0.21.0+cu124','--index-url','https://download.pytorch.org/whl/cu124'])
    run([py,str(ROOT/'scripts/setup_pip_progress.py'),'install','diffusers==0.32.2','transformers==4.51.3','accelerate==1.6.0','huggingface-hub==0.30.2','timm==1.0.15','imageio==2.37.0','imageio-ffmpeg==0.6.0','pyyaml==6.0.2'])
    run([py,str(ROOT/'scripts/setup_pip_progress.py'),'install','--no-deps','--no-build-isolation','-e',source])
    # Explicit revisions are retained with the installation; never silently upgrade weights.
    pins=json.loads((ROOT/'ember_video/image_video_models.json').read_text())
    code='''from huggingface_hub import hf_hub_download,snapshot_download
from pathlib import Path
import json,os,sys
r=Path(sys.argv[1]);pins=json.loads(sys.argv[2])
hf_hub_download('Lightricks/LTX-Video-2B-0.9.6-Distilled-04-25','LICENSE',revision='416c86a16b0186b4fde93fbf57070fe0b7139716',local_dir=str(r/'models/distilled-license'))
for name in ['ltxv-2b-0.9.6-distilled-04-25.safetensors','ltx-video-2b-v0.9.5.license.txt','README.md']:
 hf_hub_download('Lightricks/LTX-Video',name,revision=pins['Lightricks/LTX-Video'],local_dir=str(r/'models/ltx'))
snapshot_download('PixArt-alpha/PixArt-XL-2-1024-MS',revision=pins['PixArt-alpha/PixArt-XL-2-1024-MS'],local_dir=str(r/'models/text'),allow_patterns=['text_encoder/*','tokenizer/*','README.md'],max_workers=1 if os.environ.get('EMBER_SETUP_LOW_RESOURCE') else 8)
'''
    run([base,'-c',code,HOME,json.dumps(pins)])
    (HOME/'model-revisions.json').write_text(json.dumps(pins,indent=2))
    (HOME/'installed.json').write_text(json.dumps(dict(model='ltxv-2b-0.9.6-distilled',source_revision=SOURCE,validated=False)))

if __name__=='__main__':main()
