import numpy as np
from types import SimpleNamespace as NS
from ember_video.dubbing_languages import windows,choose_language,transcribe_windows

def test_hints_are_advisory_and_uncertainty_is_preserved():
 assert choose_language('en',.9,[('en',.9),('he',.06)],['he','ar'])==('en',.9,False)
 assert choose_language('en',.4,[('en',.4),('ar',.35)],['he','ar'])==('ar',.35,True)

def test_windows_cover_overlapping_turns_once():
 rows=windows([dict(start=0,end=5),dict(start=3,end=9)],10)
 assert rows[0][0]==0 and rows[-1][1]==9
 assert all(b-a<=4 for a,b in rows)
 assert all(rows[i][1]==rows[i+1][0] for i in range(len(rows)-1))

def test_mixed_language_is_detected_per_window_not_first_language():
 class Model:
  i=0
  def detect_language(self,**kw):
   code=['he','ar'][self.i];self.i+=1;return code,.9,[(code,.9)]
  def transcribe(self,audio,language,**kw):
   word=NS(start=.5,end=1,text=language,word=language,probability=.9)
   return [NS(no_speech_prob=0,words=[word])],None
 words,detections=transcribe_windows(Model(),np.zeros(8*16000),[dict(start=0,end=8)],['he','ar'],lambda:None,lambda x:None)
 assert [w['language'] for w in words]==['he','ar']
 assert words[1]['start']>4
 assert [d['language'] for d in detections]==['he','ar']

def test_language_switch_splits_same_speaker():
 from ember_video.dubbing_worker import assign_words
 rows=assign_words([dict(start=0,end=1,text='a',language='he'),dict(start=1,end=2,text='b',language='ar')],[dict(start=0,end=2,speaker='speaker_0')])
 assert len(rows)==2 and rows[0]['speaker']==rows[1]['speaker']

def test_translation_uses_each_segment_language(monkeypatch,tmp_path):
 from ember_video import dubbing_worker as w
 calls=[]
 monkeypatch.setattr(w,'progress',lambda *a,**k:None)
 monkeypatch.setattr(w.d,'save',lambda r:None)
 def translation(texts,src,dst):calls.append((src,dst));return [src for t in texts]
 monkeypatch.setattr(w,'translate_texts',translation)
 row=dict(id='a'*32,source_language='auto',detected_language='mixed',target_language='ru',revision=1,segments=[dict(id='1',language='he',text='x'),dict(id='2',language='ar',text='y')])
 w.translate(row,tmp_path,[])
 assert calls==[('he','ru'),('ar','ru')]
 assert [s['translation'] for s in row['segments']]==['he','ar']
