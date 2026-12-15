import pytest
from ember_video.dubbing_timing import plan,tempo_filter

def seg(ident,start,end):return dict(id=ident,start=start,end=end)

def test_borrows_silence_without_changing_video():
 p=plan(10,[seg('a',0,1),seg('b',5,7)],{'a':3,'b':2})
 assert p['video_stretch']==1
 assert p['timings'][0]['speed']==1.05
 assert p['timings'][1]['start']==5

def test_overflow_continues_without_cutting_words_or_slowing_picture():
 p=plan(6,[seg('a',0,3),seg('b',3,6)],{'a':8,'b':4})
 assert p['video_stretch']==1 and p['duration']==6
 for t in p['timings']:
  assert t['speed']>=1.05
  assert {'a':8,'b':4}[t['segment_id']]/t['speed']<=t['slot']
 assert p['timings'][1]['start']==pytest.approx(3*p['video_stretch'])

def test_overlap_does_not_borrow_later_gap():
 p=plan(10,[seg('a',0,4),seg('b',2,5)],{'a':3,'b':2})
 assert p['timings'][0]['slot']==4

def test_long_original_audio_slowdown_is_valid_filter_chain():
 assert tempo_filter(.2)=='atempo=0.5,atempo=0.5,atempo=0.8'

def test_repetitions_are_not_collapsed():
 from ember_video.dubbing_coverage import repetition_parts
 assert repetition_parts('Shoes, shoes, shoes!')==[('Shoes',3),('!',1)]
 assert repetition_parts('asking asking asking')==[('asking',3)]

def test_untranscribed_speech_gets_recovery_window():
 from ember_video.dubbing_coverage import uncovered
 gaps=uncovered([dict(start=0,end=10)],[dict(start=0,end=3),dict(start=6,end=10)])
 assert gaps==[(3.2,5.8)]


def test_custom_minimum_and_faster_required_timing():
 p=plan(8,[seg('a',0,4),seg('b',4,8)],{'a':1,'b':8},120)
 assert p['timings'][0]['speed']==1.2
 assert p['timings'][1]['speed']>2
 assert p['timings'][1]['start']==4

def test_sentence_boundaries_anchor_each_phrase():
 from ember_video.dubbing_worker import assign_words
 words=[dict(start=0,end=.4,text='Hello.'),dict(start=.4,end=.8,text='Next'),dict(start=.8,end=1.2,text='sentence!'),dict(start=2,end=2.5,text='Later')]
 rows=assign_words(words,[dict(start=0,end=3,speaker='speaker_0')])
 assert [r['start'] for r in rows]==[0,.4,2]
 assert [r['text'] for r in rows]==['Hello.','Next sentence!','Later']

def test_long_unpunctuated_speech_has_short_independent_anchors():
 from ember_video.dubbing_worker import assign_words
 words=[dict(start=i*.5,end=(i+1)*.5,text='word') for i in range(30)]
 rows=assign_words(words,[dict(start=0,end=15,speaker='speaker_0')])
 assert len(rows)==3 and all(s['end']-s['start']<=5 for s in rows)
 fitted=plan(15,rows,{s['id']:1 for s in rows})
 assert [s['start'] for s in fitted['timings']]==[0,5,10]
