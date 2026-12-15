"""Install pinned ivrit.ai CT2 weights without executing model repository code."""
import sys,json,hashlib,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ember_video.transcription import HEBREW_REPO,HEBREW_REVISION,FULL_REPO,FULL_REVISION,AUDIO_HOME

def main():
    from huggingface_hub import snapshot_download
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--full',action='store_true');parser.add_argument('--directory');parser.add_argument('--activate',action='store_true')
    args=parser.parse_args()
    repo,revision=(FULL_REPO,FULL_REVISION) if args.full else (HEBREW_REPO,HEBREW_REVISION)
    folder=Path(args.directory) if args.directory else AUDIO_HOME/'models'/('ivrit-large-v3' if args.full else 'ivrit-large-v3-turbo')
    snapshot_download(repo,revision=revision,local_dir=str(folder),
                      allow_patterns=['*.json','model.bin','README.md'])
    files={}
    for name in ('model.bin','config.json','preprocessor_config.json','tokenizer.json','vocabulary.json','README.md'):
        path=folder/name;digest=hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
        files[name]=dict(bytes=path.stat().st_size,sha256=digest.hexdigest())
    receipt=dict(repository=repo,revision=revision,files=files)
    (folder/'installation.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    if args.activate:(AUDIO_HOME/'hebrew-asr.json').write_text(json.dumps(dict(repository=repo,revision=revision,path=str(folder.resolve()))),encoding='utf-8')
    print(json.dumps(dict(repository=repo,revision=revision,installed=True)))

if __name__=='__main__':main()
