from ember_video.voice_russian import RussianFrontend

class Model:
    def __init__(self,value):self.value=value
    def process_all(self,text):return self.value


def test_context_stress_and_yo_preserve_punctuation_and_latin():
    front=RussianFrontend(Model('Ст+арый з+амок. На двери зам+ок. Ёжик, John!'))
    assert front.stress_text('Старый замок. На двери замок. Ежик, John!')=='Ста́рый за́мок. На двери замо́к. Ёжик, John!'


def test_manual_stress_yo_and_decomposed_unicode_win():
    import unicodedata
    front=RussianFrontend(Model('зам+ок елка'))
    assert front.stress_text(unicodedata.normalize('NFKD','за́мок ёлка'))=='за́мок ёлка'


def test_no_word_or_latin_rewriting():
    front=RussianFrontend(Model('совсем другая фраза'))
    assert front.stress_text('Моя фраза, Jobs!')=='Моя фраза, Jobs!'


def test_plus_manual_stress():
    front=RussianFrontend(Model('з+амок'))
    assert front.stress_text('зам+ок')=='замо́к'

def test_accent_tokenizer_follows_onnx_required_inputs():
    from types import SimpleNamespace
    from ember_video.voice_russian import configure_accent_inputs
    names=['input_ids','attention_mask','token_type_ids']
    model=SimpleNamespace(tokenizer=SimpleNamespace(model_input_names=names[:2]),session=SimpleNamespace(get_inputs=lambda:[SimpleNamespace(name=n) for n in names]))
    configure_accent_inputs(model)
    assert model.tokenizer.model_input_names==names

def test_hook_records_actual_output_and_does_not_swallow_failure(monkeypatch,tmp_path):
    import json
    from types import SimpleNamespace
    from ember_video import voice_russian as ru
    monkeypatch.setattr(ru,'frontend',lambda home:RussianFrontend(Model('зам+ок')))
    tokenizer=SimpleNamespace()
    ru.install(tokenizer,tmp_path,tmp_path)
    assert tokenizer.add_russian_stress('замок')=='замо́к'
    data=json.loads((tmp_path/'russian-pronunciation.json').read_text(encoding='utf-8'))
    assert data['segments']==[dict(input='замок',output='замо́к')]
    def broken(text):raise ValueError('broken')
    monkeypatch.setattr(RussianFrontend,'stress_text',lambda self,text:broken(text))
    import pytest
    with pytest.raises(RuntimeError,match='russian_frontend_failed'):
        tokenizer.add_russian_stress('замок')


def test_chatterbox_hook_preserves_training_unicode_form(monkeypatch,tmp_path):
    import unicodedata
    from types import SimpleNamespace
    from ember_video import voice_russian as ru
    text='мой голос, мои слова, спокойный ёжик'
    monkeypatch.setattr(ru,'frontend',lambda home:RussianFrontend(Model(text)))
    tokenizer=SimpleNamespace()
    ru.install(tokenizer,tmp_path,tmp_path)
    result=tokenizer.add_russian_stress(unicodedata.normalize('NFKD',text))
    assert result==unicodedata.normalize('NFKD',text)
    assert 'и\u0306' in result and 'е\u0308' in result
    assert unicodedata.normalize('NFC',result)==text
