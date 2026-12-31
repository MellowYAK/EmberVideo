# Local voice studio — current standalone layout

Use the [root installation/startup instructions](../README.md) and [architecture](ARCHITECTURE.md). Run all commands from the EmberVideo repository root (`E:/EmberVideo/app` on the maintained Windows installation), never from the game folder.

The core installer provisions the studio/API/control dependencies. Synthesis engines, model weights and reference recordings need separate setup. A successful server installation does not mean a GPU model is installed. See [CosyVoice](COSYVOICE_LOCAL.md) and [voice training](VOICE_TRAINING.md) for engine-specific requirements; Linux GPU worker compatibility remains unverified.

## Current paths

- Source: `ember_video/`; compatibility imports: `scripts/`.
- Main environment: `.venv` (Windows `Scripts/python.exe`; Linux `bin/python`).
- Voice runtime and data: `.tools/voice`, or `EMBER_VOICE_HOME` where supported. The maintained Windows junction points to `E:/EmberVideo/voice`.
- Media/project/account data: `%LOCALAPPDATA%/EmberVideo/data`, linked from `.tools/ember-video`, or `EMBER_VIDEO_HOME`. A source checkout without setup keeps it in `.tools/ember-video`.
- Engine environments, weights and installed-package receipts are inside the voice runtime. Preserve them during core upgrades.
- Personal references and generated audio are private. `assets/local_voices/manifest.json` includes reference metadata; the repository does not bundle all corresponding recordings.

## Operation and integration

Open http://127.0.0.1:8890/ . The studio and its service manager do not control game or 3D services. The game has its own HTTP audio consumer; no game code is required to create or download audio here.

Inspect the live voice/model catalog before selecting an engine or voice. Reference conditioning and fine-tuning are different operations. Engine language support and expressive controls vary. Compare generated speech against source recordings; automated checks do not establish voice likeness or accent quality.

## Backup

Back up this repository's source independently from private media/runtime storage. Preserve original recordings, project/account databases, model provenance and credentials securely. Game-only backup scripts do not back up this product. Migration backup locations and restore precautions are documented in [SEPARATION.md](SEPARATION.md).

## Historical implementation evidence

Older benchmark results, model versions, category behavior and former game-coupled topology are retained in [LEGACY_LOCAL_VOICE.md](archive/LEGACY_LOCAL_VOICE.md). These are dated observations, not current startup or deployment instructions.
