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
    names=('model.bin','config.json','preprocessor_config.json','tokenizer.json','vocabulary.json','README.md')
    try:old=json.loads((folder/'installation.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):old={}
    if not isinstance(old,dict) or old.get('repository')!=repo or old.get('revision')!=revision:old={}
    def inspect(path):
        with path.open('rb') as f:return dict(bytes=path.stat().st_size,sha256=hashlib.file_digest(f,'sha256').hexdigest())
    files={}
    for name in names:
        path=folder/name
        prior=old.get('files',{}).get(name)
        if prior and path.is_file() and path.stat().st_size and inspect(path)==prior:
            files[name]=prior
            print('Reusing verified '+name,flush=True)
            continue
        snapshot_download(repo,revision=revision,local_dir=str(folder),allow_patterns=[name],force_download=bool(prior),max_workers=1)
        files[name]=inspect(path)
        if not files[name]['bytes'] or (prior and prior!=files[name]):raise ValueError('Model integrity mismatch: '+name)
        print('Provisioned '+name+' '+json.dumps(files[name]),flush=True)
    receipt=dict(repository=repo,revision=revision,files=files)
    pending=folder/'installation.json.tmp'
    pending.write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    pending.replace(folder/'installation.json')
    if args.activate:(AUDIO_HOME/'hebrew-asr.json').write_text(json.dumps(dict(repository=repo,revision=revision,path=str(folder.resolve()))),encoding='utf-8')
    print(json.dumps(dict(repository=repo,revision=revision,installed=True)))

if __name__=='__main__':main()
