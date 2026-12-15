"""Selectable offline Hebrew vocalization; no IPA is fed to a text tokenizer."""
import re
import json
from pathlib import Path
_MODELS={}
WORD=re.compile(r"[א-ת][א-ת\u05b0-\u05c7'׳’]*")
MARKS=re.compile(r'[\u05b0-\u05c7]')

def spelling(word):
    return MARKS.sub('',word).replace("'",'׳').replace('’','׳')

def consonant_geresh(word):
    return re.sub(r"([גזצ][\u05b0-\u05c7]*)['’]",r'\1׳',word)

class PronunciationFrontend:
    """Shared final pass for all voices and both Hebrew vocalizers."""
    def __init__(self,model):self.model=model

    def add_diacritics(self,text):
        result=self.model.add_diacritics(text)
        original=list(WORD.finditer(text));generated=list(WORD.finditer(result))
        lexicon=json.loads((Path(__file__).with_name('hebrew_pronunciations.json')).read_text(encoding='utf-8'))
        aligned=len(original)==len(generated) and all(spelling(a[0])==spelling(b[0]) for a,b in zip(original,generated))
        index=0
        def replace(match):
            nonlocal index
            source=original[index][0] if aligned else '';index+=1
            # Explicit authored nikud wins over the shared dictionary and model.
            if MARKS.search(source):return consonant_geresh(source)
            return consonant_geresh(lexicon.get(spelling(match[0]),match[0]))
        return WORD.sub(replace,result)

class PhonikudAdapter:
    def __init__(self, path):
        from phonikud_onnx import Phonikud
        from phonikud import lexicon
        self.model=Phonikud(str(path))
        # ASCII geresh is meaningful in Hebrew loan consonants (ג', ז', צ').
        # Phonikud groups it with nonstandard marks, but deleting it changes words.
        self.unsupported=lexicon.NON_STANDARD_DIAC.replace("'",'')

    def add_diacritics(self,text):
        # Chatterbox accepts standard nikud, not Phonikud stress/IPA symbols.
        return re.sub('['+re.escape(self.unsupported)+']','',self.model.add_diacritics(text))

def frontend(name,home):
    if name not in ('dicta','phonikud'):raise ValueError('hebrew_frontend_invalid')
    key=(name,str(home))
    if key not in _MODELS:
        if name=='phonikud':model=PhonikudAdapter(home/'models/phonikud-1.0.int8.onnx')
        else:
            from dicta_onnx import Dicta
            model=Dicta(str(home/'models/dicta-1.0.int8.onnx'))
        _MODELS[key]=PronunciationFrontend(model)
    return _MODELS[key]
