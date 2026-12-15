# Local voice training

Release 0.3.370, 2026-10-27. Experimental, local-only adapter training for the existing 8GB NVIDIA workstation. This is actual gradient-based LoRA training, not speaker-reference concatenation. It does not promise ElevenLabs-level likeness or exact accents.

## User workflow

Open Ember Video → Tools → personal voice training (also available in Voice Library). The Hebrew/Russian wizard supplies instructions for each step:

1. Create a named session for Hebrew or Russian. Select an existing custom voice's **original recordings**, or upload recordings. Aliases follow their source; trained voices reuse their training originals. Missing originals require a new upload rather than falling back to the short reference.
2. Prepare locally. Whisper small/int8 transcribes on CPU; audio is segmented into bounded clips. Listen and correct exact transcripts, exclude music, multiple speakers and mistakes. Automatic screening covers RMS/clipping only, not speaker identity, accent or music removal.
3. Save review and start training. Default 500 microsteps, maximum 5000; four microsteps per optimizer update, batch one, rank-eight query/value adapters, FP16 autocast. A four-step standalone experiment checks execution, not quality. Completed sessions are immutable: create a new session for a longer experiment. Timeout/retry starts over, not checkpoint resume.
4. Register a separate voice; originals stay unchanged. Audition unseen text, with the correct engine/language, and compare against the original. Uploaded-only sessions have no baseline library voice, so listen to the source clips too. Listen for accent, naturalness, identity, omissions and repetition before using the result in production.

Clean, varied, single-speaker recordings are more useful than long noisy recordings. Suggested starting material is 20–60 minutes; this is guidance, not a validated quality threshold. Supported bounds: 20 files, 256MiB each, one hour per file, two hours total. Minimum test data is five clips / 20 seconds with one reference clip at least three seconds. The accent field is descriptive metadata; it does not synthesize a requested accent from text.

## GPT integration

Tools: `create_voice_training`, `get_voice_training`, `review_voice_training`, `control_voice_training`. Existing chat-file/YouTube voice imports supply source voices. A session's clip list is paginated with `offset`, `limit` and `clip_count`; clips have expiring signed playback URLs. Partial page review increments a revision and training remains blocked until every clip is reviewed. Do not approve unheard/unverified transcripts: direct the user to the review UI if the client cannot audition them. After `register`, normal `create_audio` uses `trained_voice_id` and the appropriate engine. Connector tool discovery may require refresh/new chat.

## Internals and storage

- Data remains under `.tools/voice/training` (this workstation's junction points to drive E). Each session keeps immutable source copies, clips, transcripts, split, reference, progress, log, adapter and receipt.
- Hebrew: existing Chatterbox V3, next-speech-token teacher forcing, frozen acoustic tokenizer and frozen base model. Russian: existing ESpeech/F5 flow-matching loss and local stress frontend. No paid providers or new cloud GPU.
- A separate reference and validation subset are excluded from gradient training. Validation loss is diagnostic, **not** a likeness/accent score. No automatic quality approval.
- Frozen base files remain unchanged. Inference reloads a fresh base when switching adapters and merges saved LoRA deltas. Chatterbox acceleration paths that restore pristine weights are bypassed for trained voices. Wrong model/language is rejected.
- One training/preparation task at a time; GPU training shares the existing GPU lease. Service-stop guards protect active sessions. Cancellation/timeout terminates the owned worker and releases only its lease after exit. Restart recovery identifies its worker by PID plus exact session/module command before stopping it; user recordings remain available for retry.

## Validation and limitations

Synthetic CUDA acceptance on RTX 3050 8GB: four microsteps for each engine, frozen-base adapter update, saved adapter loaded into a fresh real model, finite forward loss. Peak allocated CUDA memory: Hebrew 2154MiB; Russian 1374MiB for these short fixtures. These figures are not total VRAM reservations or promises for all workloads. No hour-long real speaker training, accent fidelity or perceptual likeness claim.

`tests/voice_training_gpu_smoke.py he|ru` is explicit opt-in GPU acceptance using disposable sine-wave fixtures and installed local runtimes. Unit tests cover original recording preservation, segmentation beyond ten seconds, review/revision gates, paginated review, registration, adapter routing, tool discovery and signed clip access. A standalone PyTorch equivalence test verifies frozen base gradients and merged outputs. Internal browser acceptance covers Hebrew wizard creation, review and training-button gating. Useful screenshots/tests are retained; synthetic session files are removed after validation.

Limits: no diarization, source separation, automatic accent scoring, optimizer-state resume, mid-run best-checkpoint selection, guaranteed real-time generation or automatic cross-engine conversion. Reusing a trained voice for another training session uses its original recordings, not its adapter as the starting model. Training cost and inference speed are different concerns.
