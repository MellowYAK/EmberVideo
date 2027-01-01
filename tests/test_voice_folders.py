"""Folders keep variations of one voice together without touching voice files."""
import json
import pytest
from ember_video import voice_groups as g

A,B,C='voice_'+'a'*24,'voice_'+'b'*24,'voice_'+'c'*24
def rows(*ids,**source):return [dict(id=i,name=i[-1],**({'source_voice_id':source[i[-1]]} if i[-1] in source else {})) for i in ids]
def places(home,*ids,**source):return {v['id'][-1]:(v.get('group'),v.get('variation')) for v in g.merge(home,rows(*ids,**source))}

def test_voices_join_an_existing_folder(tmp_path):
    g.save(tmp_path,'Mike',[dict(id=A,variation='angry')]);assert g.save(tmp_path,' mike ',[dict(id=B)])=='Mike'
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

def tree(home):return sorted((v.get('group') or '',k[-1]) for k,v in g.load(home).items())
def family(home):
    g.save(home,'Mike',[dict(id=A)]);g.save(home,'mike/Calm',[dict(id=B)]);g.save(home,'Old',[dict(id=C)])

def test_folder_moves_with_its_subfolders_and_back(tmp_path):
    family(tmp_path);name,mark=g.move(tmp_path,'Mike','Old')
    assert name=='Old/Mike' and tree(tmp_path)==[('Old','c'),('Old/Mike','a'),('Old/Mike/Calm','b')]
    g.undo(tmp_path,mark);assert tree(tmp_path)==[('Mike','a'),('Mike/Calm','b'),('Old','c')]
    with pytest.raises(ValueError):g.undo(tmp_path,mark)
    g.move(tmp_path,'Mike','Old');assert g.move(tmp_path,'old/mike/calm')[0]=='Calm'
    assert tree(tmp_path)==[('Calm','b'),('Old','c'),('Old/Mike','a')]

def test_only_the_contents_move(tmp_path):
    family(tmp_path);assert g.move(tmp_path,'Mike','Old/From Mike',True)[0]=='Old/From Mike'
    assert tree(tmp_path)==[('Old','c'),('Old/From Mike','a'),('Old/From Mike/Calm','b')]
    g.move(tmp_path,'Old','',True);assert tree(tmp_path)==[('','c'),('From Mike','a'),('From Mike/Calm','b')]

def test_contents_can_go_down_into_a_subfolder(tmp_path):
    family(tmp_path);g.move(tmp_path,'Mike','Mike/Calm',True);assert tree(tmp_path)==[('Mike/Calm','a'),('Mike/Calm','b'),('Old','c')]

def test_impossible_moves_change_nothing(tmp_path):
    family(tmp_path);state=tree(tmp_path)
    for source,target,error in (('Mike','Mike/Calm',ValueError),('Nobody','Old',KeyError),('Mike','a/b/c/d',ValueError)):
        with pytest.raises(error):g.move(tmp_path,source,target)
    assert tree(tmp_path)==state

def test_rename_and_removal_keep_subfolders(tmp_path):
    family(tmp_path);g.save(tmp_path,'MIKE',[dict(id=A)],'Mike');assert tree(tmp_path)[:2]==[('MIKE','a'),('MIKE/Calm','b')]
    g.save(tmp_path,'Old/Mike',[dict(id=A)],'MIKE');g.remove(tmp_path,'Old/Mike')
    assert tree(tmp_path)==[('Old','a'),('Old','c'),('Old/Calm','b')]
    g.remove(tmp_path,'Old');assert tree(tmp_path)==[('','a'),('','c'),('Calm','b')]
