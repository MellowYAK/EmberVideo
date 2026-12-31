"""Shared model inventory and preflight; model IDs never select arbitrary paths."""
from pathlib import Path
import json
from ember_video.library_paths import find,folder

ROOT=Path(__file__).resolve().parents[1]

def snapshot_status(home,name):
    home=Path(home)
    spec=json.loads((ROOT/'requirements-windows/snapshot-models.json').read_text(encoding='utf-8'))[name]
    path=folder(home,name.removeprefix('model-'))
    present=all((path/f).is_file() for f in spec['required'])
    verified=False
    try:
        ledger=json.loads((home.parent/'setup/installed-items.json').read_text(encoding='utf-8-sig'))
        files=ledger.get('items',ledger).get(name,{}).get('files',{})
        verified=present and all(files.get((path/f).relative_to(ROOT).as_posix())==digest for f,digest in spec['sha256'].items())
    except (OSError,ValueError,AttributeError,TypeError):pass
    return path,spec['revision'],('verified_installation' if verified else 'present_unverified' if present else 'missing')

def snapshot_path(home,name):
    path,_,status=snapshot_status(home,name)
    if status!='missing':return path
    if (Path(home).parent/'setup/online-install.json').exists():raise ValueError('model_unavailable')
    return None

QWEN_FOLDER='Qwen3-TTS-12Hz-1.7B-Base'
ESPEECH_FOLDER='ESpeech-TTS-1_RL-V2'

def inventory(home):
    home=Path(home)
    ready=(home/'qwen-venv/Scripts/python.exe').is_file() and find(home,'qwen') is not None
    _,revision,status=snapshot_status(home,'model-chatterbox')
    result=[dict(id='chatterbox',label_key='ui.local_voice.model_chatterbox',languages=['he','ru','en'],available=status!='missing',model_revision=revision,verification=status,runtime_verified=False),
            dict(id='qwen3_1_7b',label_key='ui.local_voice.model_qwen',languages=['ru','en'],available=ready),
            dict(id='espeech_ru',label_key='ui.local_voice.model_espeech',languages=['ru'],available=(home/'espeech-venv/Scripts/python.exe').is_file() and all(find(home,'espeech',p) for p in ('files','vocoder')))]
    cosy=dict(id='cosyvoice3',label_key='ui.local_voice.model_cosy',languages=['ru','en'],available=(home/'cosyvoice-venv/Scripts/python.exe').is_file() and (home/'cosyvoice-source/cosyvoice/cli/cosyvoice.py').is_file() and find(home,'cosyvoice') is not None)
    from ember_video.voice_cosy_control import STYLES,EVENTS
    cosy.update(instruction_control=True,styles=list(STYLES),native_events=list(EVENTS),experimental=True)
    return result+[cosy]


def validate(spec,home,reference):
    if spec.get('mode','tts')!='tts':return
    from ember_video.voice_training import voice_adapter
    voice_adapter(spec.get('voice','general'),spec.get('model','chatterbox'),spec.get('language','he'))
    row=next((m for m in inventory(home) if m['id']==spec.get('model','chatterbox')),None)
    if row is None or not row['available']:raise ValueError('model_unavailable')
    if spec.get('language','he') not in row['languages']:raise ValueError('model_language')
    if row['id']=='chatterbox' and spec.get('language','he')=='he':
        # Report missing vowelizer files before queueing instead of failing mid-job.
        from ember_video.voice_hebrew import available
        if not available(spec.get('hebrew_frontend') or 'dicta',home):raise ValueError('model_unavailable')
    if row['id'] in ('qwen3_1_7b','espeech_ru','cosyvoice3') and not reference:raise ValueError('model_reference')
