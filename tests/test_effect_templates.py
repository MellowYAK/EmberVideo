import pytest
from fastapi import HTTPException
from ember_video import projects,scene_builder,media
from ember_video.effect_templates import expand,TemplateRequest,IDS


def test_templates_are_editable_valid_layers():
    for ident in IDS:
        layers=expand(TemplateRequest(template_id=ident,text='fixture',image_id='a'*32,start=1,duration=8),5)
        assert all(x['start']==1 and x['end']==5 for x in layers)
        if layers[0]['kind']=='text':assert layers[0]['text']=='fixture'
    with pytest.raises(HTTPException):expand(TemplateRequest(template_id='subject_reveal'),5)
    with pytest.raises(HTTPException):expand(TemplateRequest(template_id='impact_title',start=5),5)


def test_partial_edit_preserves_every_other_scene_and_revision_guard(tmp_path,monkeypatch):
    monkeypatch.setattr(projects,'STORE',tmp_path/'projects')
    p=projects.create(projects.Project(title='fixture',scenes=[projects.Scene(id=c*32,title=c) for c in 'ab']))
    result=scene_builder.apply_template(p['id'],scene_builder.ApplyTemplate(revision=1,scene_id='a'*32,template_id='impact_title',text='old'))
    assert result['layer_indices']==[0]
    after=projects.read(p['id'])
    assert after['scenes'][1]==p['scenes'][1]
    scene_builder.edit_scene(p['id'],scene_builder.ScenePatch(revision=2,scene_id='a'*32,layer_index=0,changes={'text':'new'}))
    final=projects.read(p['id'])
    expected=after['scenes'][0];expected['layers'][0]['text']='new'
    assert final['scenes'][0]==expected and final['scenes'][1]==p['scenes'][1]
    with pytest.raises(HTTPException) as error:
        scene_builder.edit_scene(p['id'],scene_builder.ScenePatch(revision=2,scene_id='a'*32,changes={'title':'stale'}))
    assert error.value.status_code==409
    with pytest.raises(HTTPException):
        scene_builder.edit_scene(p['id'],scene_builder.ScenePatch(revision=3,scene_id='a'*32,changes={'id':'c'*32}))
    assert projects.read(p['id'])==final
