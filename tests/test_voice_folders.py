"""Folders keep variations of one voice together without touching voice files."""
import json
import pytest
from ember_video import voice_groups as g

A,B,C='voice_'+'a'*24,'voice_'+'b'*24,'voice_'+'c'*24
def rows(*ids,**source):return [dict(id=i,name=i[-1],**({'source_voice_id':source[i[-1]]} if i[-1] in source else {})) for i in ids]
def places(home,*ids,**source):return {v['id'][-1]:(v.get('group'),v.get('variation')) for v in g.merge(home,rows(*ids,**source))}

def test_voices_join_an_existing_folder(tmp_path):
    g.save(tmp_path,'Mike',[dict(id=A,variation='angry')]);assert g.save(tmp_path,' mike ',[dict(id=B)])=='mike'
    assert places(tmp_path,A,B,C)=={'a':('Mike','angry'),'b':('Mike',None),'c':(None,None)}

def test_rename_and_take_out(tmp_path):
    g.save(tmp_path,'Mike',[dict(id=A,variation='angry'),dict(id=B)])
    g.save(tmp_path,'MIKE',[dict(id=A)],previous='Mike')
    assert places(tmp_path,A,B)=={'a':('MIKE','angry'),'b':(None,None)}
    g.remove(tmp_path,'MIKE');assert places(tmp_path,A)=={'a':(None,'angry')}

def test_a_copy_starts_in_the_folder_of_its_source(tmp_path):
    g.save(tmp_path,'Mike',[dict(id=A)]);assert places(tmp_path,B,b=A)=={'b':('Mike',None)}
    g.assign(tmp_path,B,group='');assert places(tmp_path,B,b=A)=={'b':(None,None)}

def test_long_names_are_refused(tmp_path):
    with pytest.raises(ValueError):g.assign(tmp_path,A,group='x'*61)
    assert not g.path(tmp_path).exists()
