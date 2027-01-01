import sys
from types import SimpleNamespace
import pytest
from scripts.voice_hebrew import PhonikudAdapter


@pytest.mark.parametrize('text',["ג'ובס",'ג׳ובס',"פייג'", "ג'אז", "צ'יפ", "ז'אנר", "John's"])
def test_phonikud_preserves_geresh_while_removing_phonetic_marks(monkeypatch,text):
    class Model:
        def __init__(self,path):pass
        def add_diacritics(self,value):return value+'\u05ab\u05af\u05bd|'
    monkeypatch.setitem(sys.modules,'phonikud_onnx',SimpleNamespace(Phonikud=Model))
    monkeypatch.setitem(sys.modules,'phonikud',SimpleNamespace(lexicon=SimpleNamespace(NON_STANDARD_DIAC="\u05ab\u05af\u05bd|'")))
    assert PhonikudAdapter('unused').add_diacritics(text)==text

@pytest.mark.parametrize('name',["פייג'",'פייג׳','פייג’'])
def test_shared_name_override_preserves_p_consonant(name):
    from scripts.voice_hebrew import PronunciationFrontend
    model=SimpleNamespace(add_diacritics=lambda text:text.replace(name,"פַיְיג'"))
    assert PronunciationFrontend(model).add_diacritics('לארי '+name)=='לארי פֵּייג׳'

def test_explicit_nikud_wins_and_other_pe_words_are_unchanged():
    from scripts.voice_hebrew import PronunciationFrontend
    model=SimpleNamespace(add_diacritics=lambda text:"פַיְיג' פִיל פַקְס")
    assert PronunciationFrontend(model).add_diacritics("פֵּייג' פיל פקס")=="פֵּייג׳ פִיל פַקְס"

@pytest.mark.parametrize('word',["ג'ובס",'ג׳ובס','ג’ובס'])
def test_jobs_uses_user_verified_english_spelling(word):
    from scripts.voice_hebrew import PronunciationFrontend
    model=SimpleNamespace(add_diacritics=lambda text:text)
    assert PronunciationFrontend(model).add_diacritics(word)=='Jobs'

def test_loan_consonants_canonicalize_without_touching_english_quotes():
    from scripts.voice_hebrew import PronunciationFrontend
    model=SimpleNamespace(add_diacritics=lambda text:text)
    assert PronunciationFrontend(model).add_diacritics("ג'אז ז'אנר צ'יפ John's")=="ג׳אז ז׳אנר צ׳יפ John's"

def test_phonikud_uses_the_installed_tokenizer_offline(tmp_path,monkeypatch):
    """The voice service runs offline, so a request to the Hub by name fails there."""
    import sys,types
    from ember_video import voice_hebrew
    tokenizer=tmp_path/'tokenizer.json';tokenizer.write_text('{}',encoding='utf-8')
    class Hub:
        @staticmethod
        def from_pretrained(name):raise OSError('offline')
    class Local:
        @staticmethod
        def from_file(path):return path
    package=types.ModuleType('phonikud_onnx');module=types.ModuleType('phonikud_onnx.model');module.Tokenizer=Hub;package.model=module
    tokenizers=types.ModuleType('tokenizers');tokenizers.Tokenizer=Local
    for name,value in (('phonikud_onnx',package),('phonikud_onnx.model',module),('tokenizers',tokenizers)):monkeypatch.setitem(sys.modules,name,value)
    monkeypatch.setattr(voice_hebrew,'model_file',lambda home,part,name:tokenizer)
    monkeypatch.setattr(voice_hebrew,'PhonikudAdapter',lambda path:module.Tokenizer.from_pretrained('by name'))
    assert voice_hebrew.phonikud(tmp_path)==str(tokenizer)
    assert module.Tokenizer is Hub
