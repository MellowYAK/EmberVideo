"""Shared model inventory and preflight; model IDs never select arbitrary paths."""
from pathlib import Path

QWEN_FOLDER='Qwen3-TTS-12Hz-1.7B-Base'
ESPEECH_FOLDER='ESpeech-TTS-1_RL-V2'
COSY_FOLDER='Fun-CosyVoice3-0.5B-2512'

def inventory(home):
    home=Path(home)
    ready=(home/'qwen-venv/Scripts/python.exe').is_file() and all(
        (home/'models'/QWEN_FOLDER/p).is_file() for p in ('model.safetensors','config.json','speech_tokenizer/model.safetensors'))
    result=[dict(id='chatterbox',label_key='ui.local_voice.model_chatterbox',languages=['he','ru','en'],available=True),
            dict(id='qwen3_1_7b',label_key='ui.local_voice.model_qwen',languages=['ru','en'],available=ready),
            dict(id='espeech_ru',label_key='ui.local_voice.model_espeech',languages=['ru'],available=(home/'espeech-venv/Scripts/python.exe').is_file() and all((home/'models'/p).is_file() for p in (ESPEECH_FOLDER+'/espeech_tts_rlv2.pt',ESPEECH_FOLDER+'/vocab.txt','vocos-mel-24khz/config.yaml','vocos-mel-24khz/pytorch_model.bin')))]
    cosy=dict(id='cosyvoice3',label_key='ui.local_voice.model_cosy',languages=['ru','en'],available=(home/'cosyvoice-venv/Scripts/python.exe').is_file() and (home/'cosyvoice-source/cosyvoice/cli/cosyvoice.py').is_file() and all((home/'models'/COSY_FOLDER/p).is_file() for p in ('llm.pt','flow.pt','hift.pt','cosyvoice3.yaml','campplus.onnx','speech_tokenizer_v3.onnx','CosyVoice-BlankEN/model.safetensors')))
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
    if row['id'] in ('qwen3_1_7b','espeech_ru','cosyvoice3') and not reference:raise ValueError('model_reference')
