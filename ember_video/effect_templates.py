"""Named data templates shared by the visual editor and chat tools."""
from pydantic import BaseModel, Field, ConfigDict
from fastapi import HTTPException
from .config import t
from .animation import Layer

IDS = ('impact_title', 'word_stack', 'subject_reveal', 'smoke_reveal', 'sparks_hit', 'lower_third', 'hook_zoom', 'bounce_caption', 'spin_caption', 'blur_caption', 'neon_pulse', 'comic_shake', 'flash_cut', 'wipe_left', 'wipe_up', 'confetti_burst', 'sticker_money', 'sticker_arrow', 'sticker_heart', 'sticker_like', 'sticker_star', 'sticker_cat')


class TemplateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    template_id: str
    text: str = Field(default='', max_length=300)
    image_id: str = Field(default='', pattern=r'^(|[a-f0-9]{32})$')
    start: float = Field(default=0, ge=0, le=600, allow_inf_nan=False)
    duration: float = Field(default=3, ge=.1, le=600, allow_inf_nan=False)


def category(ident):
    if ident.startswith('sticker_'):return 'stickers'
    if ident in ('flash_cut','wipe_left','wipe_up'):return 'transitions'
    if ident in ('smoke_reveal','sparks_hit','confetti_burst'):return 'celebration'
    if ident=='subject_reveal':return 'cutouts'
    return 'titles'


def catalog():
    from .i18n import CATALOGS
    return [dict(id=i, name=t('template_'+i), description=t('template_'+i+'_help'),
                 category=category(i), category_name=t('template_category_'+category(i)),
                 search_terms=[CATALOGS[lang]['server.video.template_'+i] for lang in ('en','he','ru')],
                 requires_image=i in ('subject_reveal', 'smoke_reveal'),
                 requires_text=not i.startswith('sticker_') and category(i)!='transitions',
                 default_duration=.5 if category(i)=='transitions' else 3,
                 preview_url='/scene-builder/templates/'+i+'/demo') for i in IDS]


def expand(body, scene_duration):
    if body.template_id not in IDS:
        raise HTTPException(400, t('invalid'))
    end = min(scene_duration, body.start + body.duration)
    if end <= body.start:
        raise HTTPException(400, t('invalid'))
    common = dict(start=body.start, end=end, sound_mode='auto')
    text = dict(common, kind='text', text=body.text or t('caption_example'),
                motion='pop', x=.5, y=.3, width=.85, font_size=95, color='#FFD565')
    ident = body.template_id
    if ident == 'word_stack':
        text.update(motion='word_stack', y=.5)
    if ident == 'lower_third':
        text.update(motion='slide_left', y=.8, font_size=48, color='#FFFFFF')
    if ident.startswith('sticker_'):
        sticker=ident.removeprefix('sticker_')
        colors={'money':'#58D99B','arrow':'#FFCF45','heart':'#FF638F','like':'#FFD58C','star':'#FFDC52','cat':'#F6AD53'}
        return [Layer(**dict(common,kind='sticker',sticker=sticker,
                            motion='jump' if sticker=='cat' else 'pulse' if sticker=='heart' else 'bounce',
                            x=.5,y=.55,width=.35,color=colors[sticker],sound_mode='none')).model_dump()]
    styles={
        'hook_zoom':dict(motion='zoom_out',font_size=120,y=.4,color='#FFFFFF'),
        'bounce_caption':dict(motion='bounce',font_size=100,y=.55),
        'spin_caption':dict(motion='spin',font_size=100,y=.45),
        'blur_caption':dict(motion='blur_in',color='#FFFFFF',y=.45),
        'neon_pulse':dict(motion='pulse',color='#53FFE2',stroke_color='#542B9C',stroke_width=8,y=.45),
        'comic_shake':dict(motion='shake',color='#FFE14F',font_size=115,intensity=1.5,y=.45),
    }
    text.update(styles.get(ident,{}))
    if ident in ('flash_cut','wipe_left','wipe_up'):
        return [Layer(**dict(common,kind='flash' if ident=='flash_cut' else 'wipe',
                            motion='slide_up' if ident=='wipe_up' else 'none',
                            color='#FFFFFF' if ident=='flash_cut' else '#6952D8',sound_mode='none')).model_dump()]
    layers = [text]
    if ident=='confetti_burst':
        text.update(motion='bounce',y=.4)
        layers.append(dict(common,kind='confetti',motion='none',y=.8,color='#6CEAD1',sound_mode='none'))
    if ident in ('subject_reveal', 'smoke_reveal'):
        if not body.image_id:
            raise HTTPException(400, t('media_image_required'))
        layers.append(dict(common, kind='image', image_id=body.image_id,
                           y=.6, width=.9, motion='slide_up', end_scale=1.08, sound_mode='none'))
    if ident in ('smoke_reveal', 'sparks_hit'):
        layers.append(dict(common, kind='smoke' if ident=='smoke_reveal' else 'sparks',
                           y=.7, width=1, motion='none', opacity=.55, sound_mode='none'))
    return [Layer(**row).model_dump() for row in layers]
