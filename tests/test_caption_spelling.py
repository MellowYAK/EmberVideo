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


def test_narration_from_a_script_corrects_misheard_words(tmp_path,monkeypatch):
    import json
    from ember_video import caption_spelling,media
    monkeypatch.setattr(media,'AUDIO_HOME',tmp_path)
    def job(ident,**spec):
        (tmp_path/'jobs'/ident).mkdir(parents=True);(tmp_path/'jobs'/ident/'spec.json').write_text(json.dumps(spec),encoding='utf-8')
    script='[happy] הוּא מֵאִיר את הדרך לכל מי שחוזר הביתה.'
    job('a',mode='tts',text=script);job('b',mode='transcribe',text=script)
    heard=words('הוא מעיל את הדרך לכל מי שחוזר הביתה.')
    fixed=caption_spelling.for_audio(heard,'a')
    assert ' '.join(w['text'] for w in fixed)=='הוא מאיר את הדרך לכל מי שחוזר הביתה.'
    assert fixed[1]['recognized_text']=='מעיל' and [(w['start'],w['end']) for w in fixed]==[(w['start'],w['end']) for w in heard]
    assert caption_spelling.for_audio(heard,'b')==heard and caption_spelling.for_audio(heard,'missing')==heard


def test_script_correction_needs_agreement_and_equal_length():
    from ember_video.caption_spelling import from_script
    for said,script in (('something else was said','הוא מאיר את הדרך'),('the cat sat down','the big old cat sat down'),('one two x three four','one two a b three four')):
        assert from_script(words(said),script)==words(said)
    assert from_script(words('it costs five now'),'It costs - 5 now!')[2]['text']=='5'


def test_corrected_words_can_still_be_edited(tmp_path,monkeypatch):
    from ember_video import media
    monkeypatch.setattr(media,'STORE',tmp_path);ident='a'*32
    media.write(media.item('jobs',ident)/'spec.json',dict(kind='align'));media.write(media.item('jobs',ident)/'status.json',dict(status='ready',kind='align'))
    rows=words('one two');rows[1].update(recognized_text='too',spelling_source='script')
    media.write(media.item('jobs',ident)/'alignment.json',dict(revision=1,words=rows,duration=5))
    saved=media.caption_effect(ident,media.CaptionEffect(revision=1,scope='all',caption={'style':'pop'}))['words']
    assert saved[1]['recognized_text']=='too' and 'recognized_text' not in saved[0]
