"""Non-destructive cutouts and visual scene review."""
import io,os,subprocess,tempfile
from pathlib import Path
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field,ConfigDict,model_validator
from .config import ROOT,t
from . import media,projects
router=APIRouter(prefix='/animation')

class Cutout(BaseModel):
    model_config=ConfigDict(extra='forbid')
    image_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    name:str=Field(min_length=1,max_length=200)
    project_id:str=''
    remove_background:bool=True
    left:float=Field(default=0,ge=0,lt=1,allow_inf_nan=False)
    top:float=Field(default=0,ge=0,lt=1,allow_inf_nan=False)
    right:float=Field(default=1,gt=0,le=1,allow_inf_nan=False)
    bottom:float=Field(default=1,gt=0,le=1,allow_inf_nan=False)
    @model_validator(mode='after')
    def valid(self):
        if self.left>=self.right or self.top>=self.bottom:raise ValueError('crop_invalid')
        return self

@router.post('/cutout')
def cutout(body:Cutout):
    from PIL import Image
    source=media.item('assets',body.image_id)/'image.png'
    if not source.is_file():raise HTTPException(404,t('missing'))
    if body.project_id:projects.read(body.project_id)
    with Image.open(source) as image:
        w,h=image.size;box=(int(w*body.left),int(h*body.top),int(w*body.right),int(h*body.bottom))
        if box[0]>=box[2] or box[1]>=box[3]:raise HTTPException(400,t('invalid'))
        image=image.crop(box).convert('RGBA')
    scratch=ROOT/'.tools/voice/tmp';scratch.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cutout-',dir=scratch) as temp:
        inp=Path(temp)/'input.png';out=Path(temp)/'output.png';image.save(inp)
        if body.remove_background:
            model=ROOT/'.tools/cutout/models/rembg/u2net.onnx';python=ROOT/'.tools/cutout/venv/Scripts/python.exe'
            if not model.is_file() or not python.is_file():raise HTTPException(503,t('animation_model_missing'))
            env=os.environ.copy();env['U2NET_HOME']=str(model.parent);env['OMP_NUM_THREADS']='2'
            command=[str(python),str(ROOT/'ember_video/cutout_worker.py'),str(inp),str(out)]
            try:subprocess.run(command,env=env,timeout=180,check=True,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except (subprocess.SubprocessError,OSError):raise HTTPException(400,t('animation_cutout_failed'))
        else:out=inp
        result=media.asset(out.read_bytes(),body.name)
    media.write(media.item('assets',result['id'])/'provenance.json',dict(source_image_id=body.image_id,crop=body.model_dump(),method='u2net' if body.remove_background else 'crop'))
    if body.project_id:projects.attach_asset(body.project_id,projects.AssetReference(kind='image',asset_id=result['id']))
    return result

@router.get('/{pid}/{sid}/review')
def review(pid:str,sid:str,alignment_id:str=''):
    from PIL import Image,ImageDraw
    from .media_worker import picture,timeline
    from .animation import draw_layers
    project=projects.read(pid);scenes,_=timeline(project)
    scene=next((s for s in scenes if s['id']==sid),None)
    if not scene:raise HTTPException(404,t('missing'))
    words=[]
    if alignment_id:
        import json
        folder=media.item('jobs',alignment_id)
        spec=json.loads((folder/'spec.json').read_text(encoding='utf-8'))
        timing=lambda p:(p.get('audio_job_id'),[(s['id'],s.get('audio_job_id'),s.get('duration'),s.get('duration_mode'),s.get('audio_start',0),s.get('audio_end')) for s in p.get('scenes',[])])
        if spec.get('kind')!='align' or spec.get('project',{}).get('id')!=pid or timing(spec['project'])!=timing(project):raise HTTPException(409,t('media_realign'))
        words=[dict(word,start=word['start']-scene['start'],end=word['end']-scene['start']) for word in media.words(alignment_id)['words'] if scene['start']<=word['start']<scene['start']+scene['duration']]
    size=(240,426) if project.get('output',{}).get('orientation','portrait')=='portrait' else (426,240)
    sheet=Image.new('RGB',(size[0]*3,size[1]*2+48),(28,28,32));cache={}
    from .scene_visual import SceneVisual
    visual=SceneVisual(scene,size)
    try:
        for i in range(6):
            sec=scene['duration']*i/6
            offset=scene.get('region_offset',0)
            frame=draw_layers(visual.frame(sec),scene.get('layers',[]),sec+offset,cache,[dict(w,start=w['start']+offset,end=w['end']+offset) for w in words])
            x=(i%3)*size[0];y=(i//3)*(size[1]+24);sheet.paste(frame,(x,y))
            ImageDraw.Draw(sheet).text((x+6,y+size[1]+4),f'{sec:.2f}',fill='white')
    finally:visual.close()
    buffer=io.BytesIO();sheet.save(buffer,format='JPEG',quality=90)
    return Response(buffer.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'no-store'})
