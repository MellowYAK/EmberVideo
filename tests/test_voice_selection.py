import pytest
from ember_video.voice_selection import select_voice

def test_current_reference_and_default_alias_keep_owner():
    voices=[dict(id='old',name='SAMPLE_VOICE',language='ru',training_engine='espeech_ru'),
            dict(id='new',name='SAMPLE_VOICE CosyVoice3',selection_aliases=['SAMPLE_VOICE'],reference_revision='sample',language='ru',training_engine='cosyvoice3')]
    for value in ('sample','SAMPLE_VOICE','SAMPLE_VOICE CosyVoice3','new'):
        assert select_voice(value,voices,'ru')=='new'
    assert select_voice('SAMPLE_VOICE',voices,'ru','espeech_ru')=='old'
    with pytest.raises(ValueError):select_voice('stale-sample',voices)
