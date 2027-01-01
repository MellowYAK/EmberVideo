# Local image-to-video — LTX 2B

Open Ember Video → Tools → Image to video (`http://127.0.0.1:8890/image-video`). Upload a PNG/JPEG/WebP or select an existing image, name the clip, describe motion in English, choose orientation and duration, then generate. The page polls persistent jobs every five seconds and keeps video players stable while polling. Ready results are normal library clips, downloadable as MP4 and available to Scene Builder. No existing scene is overwritten automatically.

Other video models can be added on `/visual-engines`; see [VISUAL_ENGINES.md](VISUAL_ENGINES.md). Their sizes, frame counts and fps differ. This document describes LTX 2B.

## Chat workflow

`get_media_capabilities` advertises `image_to_video.installed` and localized instructions. Use an existing `image_id` or existing image-upload tools. `create_image_video` accepts a stable `request_id`, name, English motion prompt, orientation, frames, seed, and optional project ID. ChatGPT can interpret Hebrew/Russian requests and compose the English prompt. This is not an additional paid prompt-translation service.

Poll `get_image_video_job` until ready; use its `clip_id` with the existing clip review/editor workflow. It returns a signed video link and live activity link. Cancellation uses `cancel_image_video_job`. Reuse the original project and preserve unrelated scenes, images, narration and music. A queued job is not a finished video. Existing ChatGPT sessions may need connector tool refresh/new chat.

## Runtime and boundaries

- Official Lightricks LTX-Video 2B 0.9.6 distilled, eight inference steps, 24 fps; 25/49/73/97 frames (~1–4 seconds).
- Landscape 512×320, portrait 320×512, square 384×384. These are low-resolution working clips, **not** native 1080p or exact 16:9/9:16. Input is center-cropped to fit. Silent output; existing narration/music can be layered in the editor.
- CPU BF16 T5 encoding avoids placing the large text encoder in 8GB VRAM. The encoder is released before CUDA transformer/VAE loading. A disposable subprocess releases model memory after each job. Official CPU offload releases transformer memory before decoding. Temporal VAE tiling is configured but may not activate for these short latent sequences.
- Tested workstation: RTX 3050 8GB, 31.8GiB host RAM. Shared GPU lease serializes generation with cooperating voice/3D jobs. Maximum three active/queued image-animation requests; one worker; one-hour process timeout and 15-minute GPU wait. Cancellation is cooperative at stage/step boundaries, not instantaneous during model loading/decoding.
- Interrupted jobs are marked failed at service startup. Source image snapshots, prompt, seed, model revisions, worker log and clip provenance remain on disk. No optimizer/training or paid provider is involved.
- No cloud weights or runtime installation: the existing public gateway relays to the local computer, which must remain on. No arbitrary paths or executable prompts are exposed through GPT tools.
- Model quality is limited; faces, text and objects can distort. A successful synthetic test does not establish photorealistic or identity-preserving quality. Speed depends on cold loading, CPU encoding, GPU contention, duration and content.

## Installation/reproducibility

`python -m ember_video.install_image_video` installs under the physical voice store's sibling `i2v` directory (this workstation: `E:\EmberVideo\i2v`). It uses an isolated overlay environment and shares the already-installed PyTorch 2.6 CUDA 12.4 files read-only. It does not update the voice environment. Requires that existing Windows voice runtime and adequate E-drive space. Source commit and model revisions are pinned in the installer and `ember_video/image_video_models.json`; license evidence is retained beside the models. Installation alone is not output validation (`installed.json.validated` is an acceptance receipt).

Sources: [official LTX code and model comparison](https://github.com/Lightricks/LTX-Video), [eight-step distilled configuration](https://github.com/Lightricks/LTX-Video/blob/main/configs/ltxv-2b-0.9.6-distilled.yaml), [distilled model license](https://huggingface.co/Lightricks/LTX-Video-2B-0.9.6-Distilled-04-25). FramePack fits 6GB but its official speed guidance is much slower; LTX Desktop's current large models require at least 16GB VRAM. The older distilled 2B model was selected for this workstation's speed/memory constraints, not as the universal best-quality model.

## Acceptance

Synthetic one-second landscape generation completed in 39.73s, peak PyTorch allocated VRAM 6302MiB. Four-second portrait completed in 170.41s including waiting behind a real voice job, peak 6306MiB. These allocated-memory readings do not include every driver/desktop allocation. Contact sheet: `docs/screenshots/i2v-0379-contact.png`; standalone receipts and fixtures under `E:\EmberVideo\i2v\acceptance*`. Browser submission/playback succeeded for a 49-frame (2.04s) clip in 97.73s with 6302MiB allocated; job `11985b1782d24ae387f1b416831c28f3`, clip `9d326eb8a05e40e8ac158db9ef1f279c`. This is a separate synthetic clip, without editing any production project. Tests cover bounded inputs, immutable source snapshots, queue limits, cancellation, restart recovery, install gating, clip reuse, activity results and Hebrew/Russian labels.

## Continuation and editable duration — 0.3.380

Use the source selector to choose an existing clip or ready video job, or Continue on a result card. Each request extracts the final decoded frame and generates a new silent 1–4-second clip. The conditioning frame is omitted from its output. Source bytes are not rewritten. Repeated continuation is supported; it does not preserve velocity, identity or quality perfectly across arbitrary numbers of segments.

Add to editor with a selected project appends only the new clip, protected by current revision. The new-project option reconstructs the entire saved continuation ancestry. Rendered sources retain their export-snapshot scenes, not later unsaved edits. Imported MP4 sources retain the full original video as an editable clip; layers baked into that MP4 cannot be separated. The existing editor handles changes, alignment, cache reuse and full export. The result card downloads just the new segment.

GPT: continue_image_video(request_id, source_kind=clip|video, source_id, name, prompt, orientation, frames, seed), then get_image_video_job until ready. append_video_clip(request_id, clip_id, project_id, revision) appends; omit project_id for a new source-plus-continuation project. Read the project and use normal alignment/export. Idempotent request IDs prevent GPT retries from duplicating additions. Existing connector sessions require Refresh tools.

Project scene count and 30-minute export ceiling removed. Per-scene fields remain bounded; split long clips into regions. Resource consumption, RAM audio mixes, disk and platform-specific publishing limits still apply; no claim of physically unlimited rendering. Synthetic acceptance: project 68827f9eee9949d4a7310f6ac387e68d, continuation d02ada2b300b47248d208cda33b15754, export 6e3ea6716e6d404c906fac05aeb0a92f. Boundary contact sheet: docs/screenshots/i2v-continuation-0380.png.
