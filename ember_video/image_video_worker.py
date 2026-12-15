"""Disposable local LTX 2B process: CPU text encoding, then bounded GPU video."""
import sys, json, time, gc
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from ember_video.voice_job_io import read_json,write_json

def last_frame(source,target,check=lambda:None):
    """Decode only the tail, retaining one frame; no reverse/all-frame buffer."""
    import imageio_ffmpeg
    from PIL import Image
    for params in (['-sseof','-2'],[]):
        reader=imageio_ffmpeg.read_frames(str(source),pix_fmt='rgb24',input_params=params)
        last=None
        try:
            meta=next(reader)
            for frame in reader:check();last=frame
            if last is not None:
                Image.frombytes('RGB',tuple(meta['size']),last).save(target)
                return
        finally:reader.close()
    raise ValueError('empty_video')

def main(p):
    import torch, numpy as np, imageio, uuid
    from transformers import T5EncoderModel,T5Tokenizer
    from ltx_video.models.autoencoders.causal_video_autoencoder import CausalVideoAutoencoder
    from ltx_video.models.transformers.symmetric_patchifier import SymmetricPatchifier
    from ltx_video.models.transformers.transformer3d import Transformer3DModel
    from ltx_video.schedulers.rf import RectifiedFlowScheduler
    from ltx_video.pipelines.pipeline_ltx_video import LTXVideoPipeline,ConditioningItem
    from ltx_video.inference import load_image_to_tensor_with_resize_and_crop
    from local_gpu_slot import acquire,release
    from ember_video.image_video import RUNTIME, OUTPUT_SIZES, generation_size
    from ember_video import media
    from PIL import Image
    spec=read_json(p/'spec.json');started=time.monotonic()
    def progress(stage,done=0):
        if (p/'cancel.request').exists():raise InterruptedError('cancelled')
        row=read_json(p/'status.json');row.update(stage=stage,completed=done,total=8,updated_at=time.time());write_json(p/'status.json',row)
    progress('i2v_waiting')
    lease=acquire(timeout=900,check=lambda:progress('i2v_waiting'))
    acquired=time.monotonic()
    try:
        if spec.get('source_kind','image')!='image':
            from ember_video.image_video import source_video
            progress('i2v_extracting')
            last_frame(source_video(spec['source_kind'],spec['source_id']),p/'input.png',lambda:progress('i2v_extracting'))
        torch.set_num_threads(8)
        ckpt=RUNTIME/'models/ltx/ltxv-2b-0.9.6-distilled-04-25.safetensors'
        text=RUNTIME/'models/text'
        progress('i2v_encoding')
        tokenizer=T5Tokenizer.from_pretrained(text,subfolder='tokenizer',local_files_only=True)
        encoder=T5EncoderModel.from_pretrained(text,subfolder='text_encoder',torch_dtype=torch.bfloat16,low_cpu_mem_usage=True,local_files_only=True).eval()
        tokens=tokenizer(spec['prompt'],padding='max_length',max_length=128,truncation=True,return_tensors='pt')
        with torch.inference_mode():embeds=encoder(input_ids=tokens.input_ids,attention_mask=tokens.attention_mask)[0]
        del encoder;gc.collect()
        progress('i2v_loading')
        vae=CausalVideoAutoencoder.from_pretrained(ckpt).to(dtype=torch.bfloat16,device='cuda')
        # LTX causal encoder lacks the legacy temporal-tiling attributes.
        # Up to 97 frames uses 13 latents; size 16 avoids that unsupported branch.
        vae.enable_z_tiling(z_sample_size=16)
        transformer=Transformer3DModel.from_pretrained(ckpt).to(dtype=torch.bfloat16,device='cuda')
        pipe=LTXVideoPipeline(transformer=transformer,patchifier=SymmetricPatchifier(patch_size=1),text_encoder=None,tokenizer=tokenizer,scheduler=RectifiedFlowScheduler.from_pretrained(ckpt),vae=vae,prompt_enhancer_image_caption_model=None,prompt_enhancer_image_caption_processor=None,prompt_enhancer_llm_model=None,prompt_enhancer_llm_tokenizer=None)
        quality = spec.get('quality', 'standard')
        width, height = generation_size(quality, spec['orientation'])
        output_width, output_height = OUTPUT_SIZES[quality][spec['orientation']]
        image=load_image_to_tensor_with_resize_and_crop(str(p/'input.png'),height,width).to('cuda',dtype=torch.bfloat16)
        progress('i2v_generating')
        torch.cuda.reset_peak_memory_stats()
        with torch.inference_mode():
            result=pipe(height=height,width=width,num_frames=spec['frames'],frame_rate=24,negative_prompt=None,prompt_embeds=embeds.to('cuda'),prompt_attention_mask=tokens.attention_mask.to('cuda'),negative_prompt_embeds=torch.zeros_like(embeds).to('cuda'),negative_prompt_attention_mask=torch.zeros_like(tokens.attention_mask).to('cuda'),num_inference_steps=8,guidance_scale=1,stg_scale=0,rescaling_scale=1,decode_timestep=.05,decode_noise_scale=.025,conditioning_items=[ConditioningItem(image,0,1.0)],generator=torch.Generator(device='cuda').manual_seed(spec['seed']),output_type='pt',offload_to_cpu=True,stochastic_sampling=True,is_video=True,vae_per_channel_normalize=True,device='cuda',callback_on_step_end=lambda pipe,i,ts,args:progress('i2v_saving' if i==7 else 'i2v_generating',i+1)).images
        progress('i2v_saving',8)
        frames=(result[0].permute(1,2,3,0).cpu().float().numpy()*255).clip(0,255).astype(np.uint8)
        if quality != 'hd_fast':
            top, left = (height - output_height) // 2, (width - output_width) // 2
            frames = frames[:, top:top + output_height, left:left + output_width]
        if spec.get('source_kind','image')!='image':frames=frames[1:]
        ident=uuid.uuid4().hex;out=media.item('clips',ident);out.mkdir(parents=True)
        from PIL import ImageOps, ImageFilter
        def output_frame(frame):
            image = Image.fromarray(frame)
            return ImageOps.fit(image, (output_width, output_height), method=Image.Resampling.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.0,percent=60,threshold=3)) if quality == 'hd_fast' else image
        with imageio.get_writer(out/'video.mp4',fps=24,codec='libx264',quality=8,macro_block_size=1) as writer:
            for frame in frames:
                progress('i2v_saving',8)
                writer.append_data(np.asarray(output_frame(frame)))
        output_frame(frames[0]).save(out/'poster.jpg')
        info=dict(id=ident,name=spec['name'],provider='local_ltx',source_image_id=spec['image_id'],generation_job_id=p.name,prompt=spec['prompt'],seed=spec['seed'],duration=len(frames)/24,width=output_width,height=output_height,quality=quality,upscale_method='lanczos_unsharp' if quality == 'hd_fast' else 'none',generation_width=width,generation_height=height,orientation=spec['orientation'],model='ltxv-2b-0.9.6-distilled',model_revisions=read_json(RUNTIME/'model-revisions.json'))
        info.update(source_kind=spec.get('source_kind','image'),source_id=spec.get('source_id',''),continuation=spec.get('source_kind','image')!='image')
        write_json(out/'meta.json',info)
        write_json(p/'result.json',dict(clip_id=ident,quality=quality,width=output_width,height=output_height,duration=info['duration'],elapsed_seconds=round(time.monotonic()-started,2),generation_seconds=round(time.monotonic()-acquired,2),queue_seconds=round(acquired-started,2),peak_vram_mb=round(torch.cuda.max_memory_allocated()/2**20),video_url='/stock/clips/'+ident+'/video'))
    finally:release(lease)

if __name__=='__main__':main(Path(sys.argv[1]))
