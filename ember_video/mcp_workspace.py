"""Compact discovery data; full project content remains available by ID."""

def summary(row):
    keys = ('id', 'name', 'title', 'revision', 'status', 'kind', 'project_id',
            'video_job_id', 'created_at', 'language', 'voice', 'voice_id')
    result = {k: row[k] for k in keys if k in row}
    if 'scenes' in row:
        result['scene_count'] = len(row['scenes'])
    return result


def page(rows, offset, limit):
    return dict(total=len(rows), next_offset=offset+limit if offset+limit<len(rows) else None)


def compact_workspace(result, offset, limit, query):
    result = dict(result)
    pagination = {}
    for kind in ('projects', 'images', 'audio', 'videos'):
        rows = result.get(kind, [])
        if query:
            rows = [r for r in rows if query.casefold() in ' '.join(str(r.get(k,'')) for k in ('id','name','title','project_id','video_job_id')).casefold()]
        pagination[kind] = page(rows, offset, limit)
        result[kind] = [summary(r) for r in rows[offset:offset+limit]]
    result['pagination'] = pagination
    return result


def compact_project(result, history_offset, history_limit, version_revision):
    result = dict(result)
    versions = result.get('versions', [])
    selected = next((v for v in versions if v.get('revision') == version_revision), None) if version_revision is not None else None
    if version_revision is not None and selected is None:
        from .config import t
        raise ValueError(t('missing'))
    result['versions_pagination'] = page(versions, history_offset, history_limit)
    result['versions'] = [summary(v) for v in versions[history_offset:history_offset+history_limit]]
    if selected is not None:
        result['selected_version'] = selected
    return result
