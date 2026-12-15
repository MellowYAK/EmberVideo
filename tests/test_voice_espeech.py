import pytest
from ember_video.voice_espeech import model_text
from ember_video.voice_processing import Processing
from ember_video.voice_models import validate,ESPEECH_FOLDER

def test_stress_notation_keeps_cyrillic_and_explicit_stress():
    from ember_video.voice_russian import RussianFrontend
    class Model:
        def process_all(self,text):return 'Он см+отрит на зам+ок. Ёжик.'
    assert model_text('Он смотрит на за́мок. Ёжик.',RussianFrontend(Model()))=='Он см+отрит на з+амок. Ёжик.'

def test_espeech_preflight_and_profile(tmp_path):
    spec=Processing(model='espeech_ru').model_dump()|{'language':'ru'}
    with pytest.raises(ValueError,match='model_unavailable'):validate(spec,tmp_path,'ref')
    for name in ['espeech-venv/Scripts/python.exe',f'models/{ESPEECH_FOLDER}/espeech_tts_rlv2.pt',f'models/{ESPEECH_FOLDER}/vocab.txt','models/vocos-mel-24khz/config.yaml','models/vocos-mel-24khz/pytorch_model.bin']:
        p=tmp_path/name;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
    validate(spec,tmp_path,'ref')
    with pytest.raises(ValueError,match='model_language'):validate(spec|{'language':'he'},tmp_path,'ref')
    with pytest.raises(ValueError,match='model_reference'):validate(spec,tmp_path,None)
