# Historical archive — not current operating instructions

Retained as provenance from before product separation. Paths, commands, service ownership and capabilities below may be obsolete. For current setup use [the root README](../../README.md) and [architecture](../ARCHITECTURE.md). Do not run game deployment or service commands from this archive for Ember Video. Original relative links below are preserved as historical text and may no longer resolve.

---

# Local image-to-3D experiment

## Default chat route (0.3.188)

Hunyuan MV Turbo + native Paint + automatic source-face detail is now the default. The GPU computer needs the installed `.tools/hunyuan3d` models and the existing `.tools/triposr/venv` runtime. `scripts/start_reconstruction.ps1` serves the existing outbound queue. Submit one object as `layout=front_back` (front left, back right), or `layout=single` with two imported IDs `asset_id` and `back_asset_id`. Both images are campaign-scoped and hash-pinned. GPT receives the localized image-generation instructions on first campaign discovery and via the creation contract. It must inspect actual output; face detection can fail and preserve the original texture. Generated back references remain inferred.

The approved automatic preset uses five Turbo shape steps, 380 extraction resolution, six 512px Paint views, a 2048 atlas, and source-eye alignment without changing source expression or mesh geometry. No character-specific calibration. The most recent measured complete local run was 175.7 seconds; this is not a latency guarantee. Rig preparation is a separate queued step.

Tripo is retained, disabled by default. To restore it deliberately, set server `EMBER_RECONSTRUCTION_BACKEND=tripo` and `EMBER_LEGACY_TRIPO_ENABLED=1`, and local worker config `legacy_tripo_enabled=true`, then restart both. There is no hidden fallback. The legacy workflow below documents the retained implementation, not the active default.

The reconstruction engine and outbound worker bridge share the local TripoSR runtime. It requires the separately installed TripoSR runtime in `.tools/triposr`, including its Python environment, official source, weights, and license notices. Set `EMBER_TRIPOSR_HOME` to use another runtime folder. The standalone command makes no campaign changes; the bridge writes scoped draft assets and only explicit game actions apply approved results.

Run with `.tools/triposr/venv/Scripts/python.exe scripts/image_to_3d.py INPUT_IMAGE OUTPUT_DIRECTORY`.

The shared `continuous-source-projection-v5` pipeline uses 256-resolution bounded mesh extraction, a 2048 texture atlas and visibility/normal-aware source texture blending, with texture gutter padding and source smooth normals across UV seams. It preserves the original body triangles and neck continuity instead of cutting off a head region and overlaying a separately reconstructed head. The same parameters apply to all inputs. No character name, image hash, hand-authored crop, staff coordinates, or manual tail repair chooses behavior. The earlier private tiefling scripts contain character-specific experiments and are **not** part of this shared pipeline. Restart an existing worker to load this change; old generated assets are not overwritten, and queue keys include the pipeline version. A cached generated mesh is reused only when its cropped input SHA-256, pipeline version and output SHA-256 match its report.

Background preparation preserves supplied alpha. For a near-white uniform border it removes border-connected near-white/neutral shadow regions instead of letting semantic background removal erase colored appendages. Other backgrounds use the installed local background remover. This heuristic can still misinterpret pale neutral objects or complex backgrounds.

## Cloud bridge

The cloud keeps a durable leased queue; the local worker only makes authenticated outbound HTTPS requests. No home port forwarding, public listener or home IP registration is needed. GPU inference runs in the already installed, isolated `.tools/triposr` runtime. Primitive construction remains separate.

After deploying the server code, run `.venv/Scripts/python.exe deploy/connect_reconstruction.py` to provision the shared worker key over the existing verified SSH connection. Its local copy is Windows DPAPI encrypted in ignored `.tools/deploy/reconstruction-worker.json`; the server copy is in its private environment. Never copy credentials into prompts, URLs or Git. The script preserves environment ownership, backs up the previous environment and configures the bounded worker upload route.

Start on demand with `scripts/start_reconstruction.ps1` (or `.tools/triposr/venv/Scripts/python.exe scripts/reconstruction_bridge.py --config .tools/deploy/reconstruction-worker.json`). Closing the process makes it offline; queued requests remain. A crashed lease expires and retries, with a three-attempt bound. A failed job can be explicitly retried. Artifact hashes and campaign scope are checked before publication.

MCP route: `get_image_creation_contract` → import body and sheet → `create_image_models` → status/actual PNG preview → `assemble_image_models` → actual assembly preview → explicit user review → existing template instantiation/equipment tools. The old portrait route is not the default for new generation. Every generated asset remains separate, named and tagged; sheet cells are row-major. Body and gear are normalized Y-up/+Z-forward. Assembly transforms are authored body-height fractions, not inferred from filenames. Fitted gear preserves its body-relative coordinates in the renderer and uses ordinary equipment slots. The combined preview asset cannot be inserted as a game character; the original body and independent fitted items are used instead.

This is a static fit workflow. It does not produce a skeleton, automatically detect anatomy, open sleeves, remove body intersections or guarantee fitting on another body. New anatomy requires new measured/authored fitting and visual review. A successful job does not assert visual approval.

## Bounded registered preparation

`get_image_creation_contract.registered_preparation` publishes `prepare_reconstructed_parts`, its schema and hash-pinned clean CC0 rig references from the regular asset catalog. This is an additional preparation job in the existing queue, with no database migration or GPU inference. The worker initializes the image model only when it receives an image-generation job.

Supply an existing normalized raw body asset and explicit `body_origin=normalized_reconstruction`, `anatomy=humanoid`, `pose=neutral_a`, `foot_type=plantigrade`, `front_axis=+Z`, and the selected `rig_reference_id`. Optional `limbs` accept only gloves and boots: one explicitly declared separated pair, or two single assets with distinct left/right declarations. Both sides of each requested slot are required. A pair is split from actual welded-position connectivity while preserving original UV/material faces. Ambiguous or touching pairs are rejected. Tiny islands are removed only within the explicitly supplied `max_speck_fraction` (default zero).

The worker measures the actual normalized body, fits the selected limb parts to measured sections, and transfers skin weights to the canonical rig. Upper-body registration still uses reference priors. It does not invent verified anatomy, create a missing foot, identify arbitrary appendages, or repair the original face/hair/tail. Anatomy, separation, fitting and registration failures retain the original assets and return bounded failure-stage codes. Unsupported capes, shirts and armor do not silently enter this path.

Preparation returns NEW body and limb GLBs with preserved skins, materials and source recipes. The server checks same-campaign inputs, job-scoped source hashes, catalog reference hashes, actual bone rest/ancestry, inverse binds and skin weights before committing the batch. Limb `fit_profile` refers to the exact registered body ID/hash; generated body-region partitions are explicitly unverified, and no automatic clothing occlusion mask is approved. Registered models are rejected by the old static assembly exporter so their skeleton cannot be flattened accidentally.

The body output PNG includes the registered body with all prepared limb parts, labeled `bind_pose`, not an animation test. `interactive_preview_url` opens the authenticated game-renderer review without changing gameplay. All outputs remain `awaiting_review`, with `automatic_quality_approved=false` and `animation_quality_approved=false`. Review exact model hashes, inspect front/side/back and motion, then use existing binding/inventory commands only after explicit approval. Source entity identities and gameplay state are not changed by preparation. Local numerical tests and a valid skeleton do not establish finished character quality or fresh-chat acceptance.

Server regressions: `.venv/Scripts/python.exe -m pytest tests/test_reconstruction_preparation.py tests/test_reconstruction.py tests/test_equipment_fit_profile.py -q`. Local CPU worker integration: `.tools/triposr/venv/Scripts/python.exe -m unittest tests.test_reconstruction_preparation_worker tests.test_reconstruction_worker -v`. These use isolated synthetic/retained licensed assets and do not call an image provider or modify a live campaign.

## Exact-body equipment variants

`prepare_equipment_fit` accepts either `item_id` + `target_character_id`, or a draft `item_asset_id` + exactly one `target_body_asset_id`/`target_body_library_id`. The draft form prepares creation assets before instantiating gameplay entities. It freezes the existing gear/source-body/target-body geometry and metadata hashes without equipping or moving anything, and enqueues `equipment_fit` on the same leased worker queue. This is bounded to explicitly declared gloves/boots with the existing source-body fit profile. Unsupported geometry is rejected; there is no silent rigid or scale-only fallback.

The CPU worker performs deterministic surface correspondence, preserving source UVs, materials, images and topology while producing the exact target bind pose. A numerical failure returns a bounded rejection with no output. The server independently checks immutable inputs, structural evidence, skin compatibility and preserved attributes. Passing those tests is not visual approval. A combined target-body + fitted-item PNG and the authenticated game-renderer viewer are returned for explicit review of the exact output hash.

The accepted artifact is a derived presentation variant, marked `preview_only`, not a new inventory item. It cannot be instantiated or bound directly to bypass the target-body contract. The original item ID, ownership, quantity, effects and rules remain authoritative. The current conservative gate resolves only a reviewed immutable variant for the exact source/body hashes; missing, stale or numerically rejected preparation blocks before the inventory transaction commits. Reuse is cached by source recipe rather than individual character ID. This per-target review requirement is temporary protection while fitting is unproven, not the intended Inventory experience: the requested completed flow must automatically prepare/cache compatible humanoid equipment during creation and ordinary swaps without additional fitting dialogue. No arbitrary clothing, collision-free animation, or visual quality guarantee is inferred from a successful job.

Focused regressions: `tests/test_equipment_fit_queue.py`, `tests/test_equipment_fits.py`, `tests/test_reconstruction_viewer.py`, and local CPU `tests.test_equipment_fit_worker`. The reusable `tests/preparation_preview.py --proof PRIVATE_PROOF_FOLDER --port 8886` replays a retained preparation envelope through the real queue and serves the production read-only viewer on loopback with an isolated fixture session; it never opens the real database or performs inference.

## Validation on 2026-10-13

Two different full-body references were processed with identical settings through the local HTTP service, with no per-image recipe fields: tiefling and generated lizardman. Warm worker processing took approximately 82.74 and 55.51 seconds respectively, excluding image generation and queue time. Results were inspected in the internal browser from front and three-quarter views. The lizard's erased tail and white ground-shadow geometry motivated general preprocessing fixes. Three synthetic regression tests cover colored appendage retention, neutral shadow removal, alpha preservation and head-vs-staff selection.

Run tests using `.tools/triposr/venv/Scripts/python.exe -m unittest discover -s tests -p test_image_to_3d_preprocess.py -v`. They need the isolated runtime dependencies but do not run GPU inference or touch a campaign.

## Known limits

The standalone engine uses a Z-up research convention; the bridge converts drafts to Y-up/+Z-forward and authored height. Raw inference outputs remain static and unrigged; only the separate bounded preparation above adds a skin. Preserving source topology prevents the former additional neck cut but does not heal holes already inferred by the model. Source projection improves visible detail but cannot recover unseen detail. Fingers, shoulders, joints, thin ornaments and tails can still be malformed. The automatic tiefling does not include the separately hand-tuned staff/shaft repairs from the earlier experiment. Two examples do not establish reliability for every species, pose or image. `automatic_quality_approved` remains false. Fresh-chat gameplay acceptance must be recorded separately; local inference and unit tests do not establish it.

The generated lizard reference used the built-in image generation tool with a full-body green-scaled reptilian adventurer, brown leather clothing, visible hands/feet/tail, no weapon, white background and even lighting. Private reference images, output models, screenshots and keys stay under ignored local folders. Preserve the upstream TripoSR and dependency license notices with the runtime.

## Versioned visual correction loop — 0.3.156

Inspect every output part with `get_image_model_preview`, then submit `submit_image_model_feedback` with ordered model/preview hashes and current revision. On needs_revision call `correct_image_models` with feedback_revision, stable request_id, action (assembly, preparation, replace_source) and the corresponding validated recipe from discovery. Server corrections retain existing sources; replacement requires different imported image content. Resume the exact request after interruption. Poll the child and inspect its new preview before readiness. Four corrections maximum per chain; stop earlier without improvement. Gameplay approval stays separate.

The tool queues supported processing, not arbitrary code or guaranteed anatomical repair. Image generation happens in ChatGPT when available and authorized; existing creation authorization can cover corrective generation. Existing direct tools remain compatible; use the correction tool for linked, bounded review attempts.
