import pytest
from ember_video.voice_selection import select_voice

def test_current_reference_and_default_alias_keep_owner():
    voices=[dict(id='old',name='MIKERU',language='ru',training_engine='espeech_ru'),
            dict(id='new',name='MIKERU CosyVoice3',selection_aliases=['MIKERU'],reference_revision='sample',language='ru',training_engine='cosyvoice3')]
    for value in ('sample','mikeru','MIKERU CosyVoice3','new'):
        assert select_voice(value,voices,'ru')=='new'
    assert select_voice('MIKERU',voices,'ru','espeech_ru')=='old'
    with pytest.raises(ValueError):select_voice('stale-sample',voices)
