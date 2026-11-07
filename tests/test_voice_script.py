import json
import pytest
from ember_video.voice_script import apply,parse
from ember_video.voice_processing import Processing

def script(**kwargs):
    return json.dumps({'version':1,'rules':[dict(scope='word',when='starts_with',value='Г',action='replace_match',text='А',**kwargs)]})

def test_prefix_and_script_not_code():
    assert apply('Галина Гена. Олег',script())=='Аалина Аена. Олег'
    with pytest.raises(ValueError):parse('import os')
    with pytest.raises(ValueError):parse('{"version":1,"rules":[],"exec":"anything"}')

def test_question_tag_and_placeholder_preserve_words():
    s=json.dumps({'version':1,'rules':[dict(scope='sentence',when='ends_with',value='?',action='replace',text='[curious] {match} [neutral]')]})
    assert apply('  Как дела? Хорошо.',s)=='  [curious] Как дела? [neutral] Хорошо.'
    assert Processing(voice_script=s).voice_script==s

def test_invalid_tags_and_expansion_bounded():
    s=json.dumps({'version':1,'rules':[dict(scope='text',when='contains',value='a',action='prepend',text='[unsupported]')]})
    with pytest.raises(ValueError):parse(s)

def test_existing_tags_protected_from_letter_replacements():
    from ember_video.voice_pronunciation import apply as aliases
    assert aliases('[calm] cat',{}, {'a':'o'})=='[calm] cot'
