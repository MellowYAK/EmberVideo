import asyncio
import copy
import json
import pytest
from ember_video.mcp_workspace import compact_workspace, compact_project
from ember_video import mcp_diagnostics


def test_discovery_pages_do_not_repeat_full_scripts_or_lose_ids():
    rows = [dict(id=str(i), title=f'Project {i}', script='private' * 100000,
                 scenes=[{'text': 'large'}]) for i in range(53)]
    source = dict(projects=rows, images=[], audio=[], videos=[])
    result = compact_workspace(source, 0, 20, '')
    assert len(json.dumps(result)) < 5000
    assert result['pagination']['projects'] == dict(total=53, next_offset=20)
    assert result['projects'][0]['scene_count'] == 1
    ids = []
    for offset in (0,20,40):
        ids += [r['id'] for r in compact_workspace(source,offset,20,'')['projects']]
    assert ids == [str(i) for i in range(53)]
    assert source['projects'][0]['script'] == 'private'*100000
    assert compact_workspace(source,0,20,'Project 52')['projects'][0]['id'] == '52'


def test_current_project_is_complete_and_old_revision_is_explicit():
    versions = [dict(id='p',revision=i,scenes=[{'text':str(i)}]) for i in range(50,0,-1)]
    source = dict(project=versions[0],versions=versions,assets=[{'asset_id':'a'}])
    original = copy.deepcopy(source)
    result = compact_project(source,20,20,3)
    assert result['project'] == original['project']
    assert result['selected_version']['scenes'] == [{'text':'3'}]
    assert result['versions_pagination'] == dict(total=50,next_offset=40)
    assert 'scenes' not in result['versions'][0]
    assert source == original
    with pytest.raises(ValueError):compact_project(source,0,20,99)


def test_diagnostics_observe_real_mcp_calls_without_content(monkeypatch):
    events=[]
    monkeypatch.setattr(mcp_diagnostics,'record',lambda e:events.append(dict(e)))
    server=mcp_diagnostics.ObservedFastMCP('test')
    @server.tool()
    def echo(value:str)->dict:return {'value':value}
    @server.tool()
    def failure()->dict:raise ValueError('secret-error')
    result=asyncio.run(server.call_tool('echo',{'value':'secret-user-text'}))
    assert result
    assert [x['phase'] for x in events] == ['start','complete']
    assert events[1]['result_bytes']>0
    assert events[0]['call_id'] == events[1]['call_id']
    with pytest.raises(Exception):asyncio.run(server.call_tool('failure',{}))
    assert events[-1]['phase']=='error'
    assert 'secret' not in json.dumps(events)
    monkeypatch.setattr(mcp_diagnostics,'record',lambda e: (_ for _ in ()).throw(OSError()))
    assert asyncio.run(server.call_tool('echo',{'value':'ok'}))
