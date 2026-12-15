import numpy as np
from ember_video.voice_tail import clean_tail,tokens,inspect_tail


def sample():
    sr=1000
    wav=np.zeros(3000,dtype=np.float32)
    wav[:1700]=.2
    wav[2500:2800]=.15
    words=[dict(word='Привет',end=.8,probability=.99),dict(word='друзья.',end=1.65,probability=.99)]
    return wav,sr,words


def test_removes_only_separated_tail_preserving_final_word():
    wav,sr,words=sample()
    out,report=clean_tail(wav,sr,'Привет друзья!',words)
    assert report['action']=='trimmed'
    assert len(out)>=1850
    np.testing.assert_array_equal(out[:1700],wav[:1700])
    assert out[-1]==0
    assert len(wav)==3000


def test_uncertain_missing_final_word_and_continuous_speech_never_cut():
    wav,sr,words=sample()
    for expected,observed in [('Привет друзья навсегда',words),('Привет друзья',words[:1]),('Привет друзья',[dict(w,probability=.5) for w in words])]:
        out,report=clean_tail(wav,sr,expected,observed)
        assert report['action']=='kept'
        np.testing.assert_array_equal(out,wav)
    wav[1700:]=.05
    out,report=clean_tail(wav,sr,'Привет друзья',words)
    assert report['action']=='kept'
    np.testing.assert_array_equal(out,wav)


def test_long_final_consonant_is_preserved_even_with_early_asr_end():
    wav,sr,words=sample();wav[1700:2350]=.015;wav[2500:]=0
    out,report=clean_tail(wav,sr,'Привет друзья',words)
    np.testing.assert_array_equal(out[:2350],wav[:2350])
    assert len(out)>=2470


def test_russian_letters_are_not_decomposed():
    assert tokens('мо́й, идёт')==['мой','идет']


def test_espeech_groups_short_sentences_and_ignores_unsupported_style_boundaries():
    from ember_video.voice_espeech import speech_plan
    from ember_video.voice_engine import chunks
    spec=dict(text='[calm] Привет. [happy] Как дела. Всё хорошо.',speed=1,auto_pause_scale=1)
    plan=speech_plan(spec,chunks,'а'*240,12)
    assert len(plan)==1
    assert plan[0]['text']=='Привет. Как дела. Всё хорошо.'
    spec['text']='Привет. [pause=1.2] Как дела.'
    plan=speech_plan(spec,chunks,'а'*240,12)
    assert len(plan)==2 and plan[0]['pause_after']==1.2


def test_espeech_keeps_sentence_boundary_before_next_sentence_overflows():
    from ember_video.voice_espeech import connected_chunks
    from ember_video.voice_engine import chunks
    sentences=['Первый короткий рассказ.', 'Речь о романе Бориса Пастернака.', 'Следующий рассказ.']
    result=connected_chunks(' '.join(sentences),45,chunks)
    assert result==sentences
    assert all(len(s)<=45 for s in result)


def test_espeech_long_sentence_prefers_clauses_and_preserves_every_word():
    from ember_video.voice_espeech import connected_chunks
    from ember_video.voice_engine import chunks
    text='Первая длинная часть, затем другая длинная часть, и последняя часть.'
    result=connected_chunks(text,35,chunks)
    assert ' '.join(result)==text
    assert all(len(s)<=35 for s in result)
    assert all(s.endswith((',', '.')) for s in result)
