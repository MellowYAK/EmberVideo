"""Contextual Russian stress adapter; display text and explicit spelling stay intact."""
import re,unicodedata
from functools import lru_cache
WORD=re.compile(r'[А-Яа-яЁё\u0301]+')

def acute(text):
    return re.sub(r'\+([аеёиоуыэюяАЕЁИОУЫЭЮЯ])',lambda m:m[1]+'\u0301',text)

def base(text):
    return text.replace('\u0301','').replace('ё','е').replace('Ё','Е')

class RussianFrontend:
    def __init__(self,model):self.model=model
    @lru_cache(maxsize=256)
    def stress_text(self,text):
        original=unicodedata.normalize('NFC',text)
        explicit=acute(original)
        source=list(WORD.finditer(explicit))
        # Feed full context, then accept only stress/yo edits at matching words.
        candidate=acute(self.model.process_all(explicit.replace('\u0301','')))
        target=list(WORD.finditer(candidate))
        if len(source)!=len(target):return explicit
        if any(base(a[0])!=base(b[0]) for a,b in zip(source,target)):return explicit
        iterator=iter(zip(source,target))
        def replace(match):
            a,b=next(iterator)
            return a[0] if '\u0301' in a[0] or 'ё' in a[0].lower() else b[0]
        return WORD.sub(replace,explicit)

@lru_cache(maxsize=1)
def frontend(home):
    from ruaccent import RUAccent
    from ember_video.library_paths import folder
    model=RUAccent()
    model.load(omograph_model_size='turbo3.1',use_dictionary=True,device='CPU',workdir=str(folder(home,'ru-stress')))
    configure_accent_inputs(model.accent_model)
    return RussianFrontend(model)

def configure_accent_inputs(model):
    # The cached char-tokenizer configuration omits token_type_ids, but the
    # accent ONNX graph requires them for out-of-dictionary words. Let the
    # tokenizer generate its correctly sized zero segment IDs; retain the
    # graph contract instead of patching installed dependencies.
    model.tokenizer.model_input_names=[item.name for item in model.session.get_inputs()]

def install(tokenizer, home, folder):
    """Fail closed and record the actual Russian tokenizer input per job."""
    import json
    try:
        model=frontend(home)
    except Exception as error:
        raise RuntimeError('russian_frontend_failed') from error
    records=[]
    def stress(text):
        try:
            # Restore the NFKD form used by Chatterbox training preprocessing.
            result=unicodedata.normalize('NFKD',model.stress_text(text))
            records.append(dict(input=text,output=result))
            (folder/'russian-pronunciation.json').write_text(json.dumps(dict(engine='ruaccent',model='turbo3.1',segments=records),ensure_ascii=False,indent=2),encoding='utf-8')
            return result
        except Exception as error:
            raise RuntimeError('russian_frontend_failed') from error
    # Upstream add_russian_stress catches every error and silently returns plain
    # text. Replace that wrapper, not only its lazy model, for our owned worker.
    tokenizer.add_russian_stress=stress


if __name__=='__main__':
    from pathlib import Path
    frontend(Path(__file__).resolve().parents[1]/'.tools/voice')
