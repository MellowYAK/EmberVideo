"""Read-only editorial inventory derived from persisted project and asset receipts."""
import json
from fastapi import HTTPException
from .config import t


def build(project):
    from . import media
    assets = {}

    def asset(kind, ident):
        if not ident or (kind, ident) in assets:
            return
        bucket = {'image': 'assets', 'clip': 'clips'}.get(kind)
        if not bucket:
            return
        directory = media.item(bucket, ident)
        filename = 'image.png' if kind == 'image' else 'video.mp4'
        record = dict(kind=kind, asset_id=ident,
                      storage_path=f'media/{bucket}/{ident}/{filename}',
                      available=(directory / filename).is_file())
        assets[kind, ident] = record
        for name in ('meta', 'provenance'):
            path = directory / (name + '.json')
            if path.exists():
                data = json.loads(path.read_text(encoding='utf-8'))
                if name == 'meta':
                    data = {k: v for k, v in data.items() if k in (
                        'name', 'provider', 'provider_id', 'source_url', 'author',
                        'duration', 'width', 'height', 'license', 'license_url')}
                record[name] = data
                if name == 'provenance':
                    asset('image', data.get('source_image_id'))
                    asset('clip', data.get('source_clip_id'))

    scenes = []
    offset = 0.0
    for scene in project.get('scenes', []):
        duration = scene.get('duration', 5)
        if scene.get('duration_mode') == 'audio':
            try:
                import soundfile
                source_duration = soundfile.info(str(media.audio_path(scene.get('audio_job_id', '')))).duration
                duration = (scene.get('audio_end') or source_duration)-scene.get('audio_start',0)
            except (OSError, RuntimeError, ValueError, HTTPException):
                # Missing media is reported, never replaced by guessed timing.
                duration = None
        for kind, key in (('image', 'image_id'), ('clip', 'clip_id')):
            asset(kind, scene.get(key))
        for shot in scene.get('shots', []):
            asset('image',shot.get('image_id'));asset('clip',shot.get('clip_id'))
        for layer in scene.get('layers', []):
            asset('image', layer.get('image_id'))
        end = offset + duration if offset is not None and duration is not None else None
        row = dict(region_offset=scene.get('region_offset',0),region_duration=scene.get('region_duration'),shots=scene.get('shots',[]),audio_start=scene.get('audio_start',0),audio_end=scene.get('audio_end'),music_id=scene.get('music_id',''),scene_id=scene['id'], title=scene.get('title'),
                   timeline_start=offset, timeline_end=end,
                   editorial_notes=scene.get('editorial_notes', ''),
                   script=scene.get('script', ''), layers=scene.get('layers', []),
                   audio_job_id=scene.get('audio_job_id', ''),
                   image_id=scene.get('image_id', ''), effect=scene.get('effect'))
        if scene.get('clip_id'):
            ident = scene['clip_id']
            source_duration = assets['clip', ident].get('meta', {}).get('duration')
            limit = scene.get('clip_end') or source_duration
            start = scene.get('clip_start', 0)
            speed = scene.get('clip_speed', 1)
            advance=scene.get('region_offset',0)*speed
            if scene.get('clip_loop') and limit is not None and limit>start:start+=advance%(limit-start)
            else:start=min(limit,start+advance) if limit is not None else start+advance
            used_end = min(limit, start + duration * speed) if limit is not None and duration is not None and not scene.get('clip_loop') else None
            row['clip'] = dict(asset_id=ident, source_start=start,
                               selected_source_end=limit, used_source_end=used_end,
                               loop=scene.get('clip_loop', False), speed=speed,
                               volume=scene.get('clip_volume', 0),
                               review=scene.get('clip_review', {}))
        scenes.append(row)
        offset = end
    return dict(schema_version=1, project_id=project['id'], revision=project['revision'],
                guide=t('project_handoff_guide'), editorial_notes=project.get('editorial_notes', ''),
                scenes=scenes, assets=list(assets.values()), output=project.get('output', {}))
