def test_text_chunks_do_not_drop_words():
    from ember_video.voice_engine import chunks
    text='שלום עולם. '*100
    result=chunks(text,100)
    assert ' '.join(result).split()==text.split()
    assert max(map(len,result))<=100

