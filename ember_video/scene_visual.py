"""One scene can contain many source shots while its overlays share one clock."""
from .media import item


class SceneVisual:
    def __init__(self,scene,size):
        self.scene=scene;self.size=size;self.loaded=None;self.reader=None;self.image=None

    def close(self):
        if self.reader:self.reader.close();self.reader=None

    def frame(self,seconds):
        from PIL import Image
        from .media_worker import picture
        scene=self.scene
        seconds+=scene.get('region_offset',0)
        shot=next((s for s in scene.get('shots',[]) if s['start']<=seconds<s['end']),None)
        source=shot or scene
        key=(source.get('id'),source.get('clip_id'),source.get('image_id'))
        if key!=self.loaded:
            self.close()
            if source.get('clip_id'):
                from .clip_reader import ClipReader
                self.reader=ClipReader(item('clips',source['clip_id'])/'video.mp4',source.get('clip_start',0),source.get('clip_loop',False),source.get('clip_end'),source.get('clip_speed',1))
            elif source.get('image_id'):
                with Image.open(item('assets',source['image_id'])/'image.png') as image:self.image=image.convert('RGB')
            else:self.image=Image.new('RGB',self.size,(35,40,55))
            self.loaded=key
        elapsed=seconds-(shot['start'] if shot else 0)
        image=self.reader.image(elapsed) if self.reader else self.image
        duration=shot['end']-shot['start'] if shot else (scene.get('region_duration') or scene['duration'])
        result=picture(image,self.size,source.get('effect','none'),min(1,elapsed/duration),source)
        manual_zoom=source.get('frame_zoom',1)!=1 or source.get('frame_zoom_end') is not None
        if shot and not manual_zoom and source.get('frame_fit')!='contain' and scene.get('effect','none')!='none':result=picture(result,self.size,scene['effect'],min(1,seconds/(scene.get('region_duration') or scene['duration'])))
        return result


def source_audio_scenes(scenes):
    for scene in scenes:
        offset=scene.get('region_offset',0)
        if not scene.get('shots'):
            yield dict(scene,playback_offset=offset);continue
        # Each selected shot owns its source audio; background audio is muted in gaps.
        for shot in scene['shots']:
            begin=max(shot['start'],offset);end=min(shot['end'],offset+scene['duration'])
            if end<=begin:continue
            yield dict(shot,start=scene['start']+begin-offset,duration=end-begin,playback_offset=begin-shot['start'])
