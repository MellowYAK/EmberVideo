from ember_video.caption_spelling import restore


def words(text):
    return [dict(text=w,start=i,end=i+.8,probability=.9) for i,w in enumerate(text.split())]


def test_alias_spelling_only_preserves_times_and_original_input():
    source=words('Samavo кота передали doctor вчера')
    result=restore(source,'[happy] Самого кота передали доктор вчера',{'Самого':'Samavo','доктор':'doctor'})
    assert [w['text'] for w in result]==['Самого','кота','передали','доктор','вчера']
    assert [(w['start'],w['end']) for w in result]==[(w['start'],w['end']) for w in source]
    assert source[0]['text']=='Samavo'


def test_no_unrelated_transcription_rewrite_or_missing_word_invention():
    assert restore(words('кот ушёл'),'кот пришёл',{'самого':'Samavo'})==words('кот ушёл')
    assert restore(words('кота передали'),'Самого кота передали',{'Самого':'Samavo'})==words('кота передали')


def test_phonetic_asr_and_letter_rules_restore_from_source():
    assert restore(words('Самаво кота'),'Самого кота',{'Самого':'Samavo'})[0]['text']=='Самого'
    assert restore(words('доктар пришёл'),'доктор пришёл',{}, {'тор':'тар'})[0]['text']=='доктор'
