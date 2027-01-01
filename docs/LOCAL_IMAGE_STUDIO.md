# Ember local visual studio

The existing audio workbench on port 8890 serves `/text-image` and `/image-video`. Both use stable media asset IDs and existing project attachments; no parallel project store is created. The supervisor on 8892 controls the text-image process and animation admission independently. Animation loads its GPU worker only for a job; disabling admission refuses new jobs and refuses to interrupt active work.

Since the version after 0.3.440-rc48 the model, the graphics card and other engines are chosen on `/visual-engines`; see [VISUAL_ENGINES.md](VISUAL_ENGINES.md). This document describes the original Z-Image Q5 engine.

## Installed runtime, 2026-10-29

- RTX 3050 8 GB, Windows. `E:/EmberVideo/t2i`, derived from the physical voice-runtime parent.
- Z-Image Turbo Q5_0 GGUF, Qwen3-4B-Instruct-2507 Q4_K_M, Comfy-Org Z-Image AE.
- stable-diffusion.cpp CUDA 12 release `master-1025-8ee08e3`.
- Eight sampling steps, CFG 1, CPU weight offload and text encoding, tiled VAE. Independent CLI process releases GPU memory after completion.
- Local `installed.json` and `install-manifest.json` retain pinned upstream revisions, download URLs, byte sizes and verified SHA-256 hashes. Original runtime ZIPs and model cards are retained. The local installer is `.tools/install_text_image.py`.
- Primary references: https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/z_image.md, https://huggingface.co/leejet/Z-Image-Turbo-GGUF, https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF and https://huggingface.co/Comfy-Org/z_image_turbo.

## Persistence and recovery

Jobs are in the existing media store under `text-image/<id>`. `spec.json` records prompt, size, seed and optional project ID; `status.json` records progress and output image ID. `worker.log` retains diagnostics. Repeating a request ID with identical inputs reuses the job; different inputs conflict. Maximum pending queue: three. Shared GPU lock serializes against the existing voice/animation workers. Startup marks interrupted jobs failed, terminating only a child whose PID, creation time and command match the persisted receipt. Jobs are not silently retried.

The GPT tools are `create_text_image`, `get_text_image_job`, `cancel_text_image_job`; capabilities and bilingual guidance describe usage. Monitor links and signed PNG delivery use the existing monitor authorization. The resulting image ID works in existing image-to-video and scene workflows. Service start/stop stays local.

## Acceptance evidence

- Local portrait 576×1024: 22.7 seconds, job `0b151cf574d8500aaf87531f456c4c38`.
- UI-submitted square 1024×1024: 36.5 seconds, job `43e53764a7fe55afabb71e51374ad283`.
- Both results visually reviewed. These are sample timings, not guaranteed throughput or comparisons against every model.
- Internal-browser mobile width 390px: no horizontal document overflow in either studio; image transfer selected the same asset and portrait format. Service stop/start verified through the UI.
- Synthetic tests cover idempotency, queue bounds, cancellation, interrupted recovery, paths, parameter validation, project tracking, signed delivery and bilingual labels. An existing TestClient monitor test hangs in this environment; direct signed-delivery checks cover the new PNG path.

## Music expansion

Library contains 340 active tracks (about 863 minutes) after expansion. Additional batch retained 161 tracks after excluding 19 short/vocal/ambient candidates. Source HTML, CC0 license evidence and receipts remain in `E:/EmberVideo/music-sources/hundreds-20261029`; previous batches retain their own source folders. Selection used source descriptions and technical checks, not a claim of listening to every full track. Archived exclusions retain their original media and evidence.

## Limits

Model/runtime installation is machine-local and not bundled in Git. A new machine needs the same verified runtime files; the UI reports a missing installation and downloads a model only when the person starts it on the engines page. English descriptions are recommended; exact lettering and Hebrew text should be composed in the editor. Image-to-video retains the existing small LTX resolution and short segments, with possible motion/detail drift. This release does not claim seamless infinite animation or cloud generation.
