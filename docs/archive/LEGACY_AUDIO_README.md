# Historical archive — not current operating instructions

Retained as provenance from before product separation. Paths, commands, service ownership and capabilities below may be obsolete. For current setup use [the root README](../../README.md) and [architecture](../ARCHITECTURE.md). Do not run game deployment or service commands from this archive for Ember Video. Original relative links below are preserved as historical text and may no longer resolve.

---

# MANDATORY: TRANSLATION KEYS ONLY — NO HARDCODED UI TEXT

**Every user-facing label, message, error, tooltip, accessibility label, system prompt and generated UI text MUST use a translation key. NEVER embed Hebrew, Russian, English or any other language as interface text in Python, JavaScript, HTML or CSS. Store translations in separate files: `app/locales/he.json` (Hebrew, RTL) and `app/locales/ru.json` (Russian, LTR). Add every new Ember Video key to BOTH files with matching placeholders. This applies to every screen and every changed line of UI code, including the supervisor.** User-authored names/scripts, protocol IDs, code identifiers and linguistic parsing rules are data. Never translate user content when switching interface language. UI language is independent of speech language.

# Ember Video — audio phase

Independent local media product in this monorepo. Start `../ember-video.bat` (or `start.bat`) to start the studio, connector and its separate outbound tunnel and open the supervisor. Start `../ember-table.bat` for the game and its HTTP audio adapter. 3D workers remain optional manual controls in the game supervisor; the studio never starts them.

| Service | Address | Responsibility |
|---|---|---|
| Studio | http://127.0.0.1:8890 | Voices, multi-file enrollment, generation, processing, local API |
| Media supervisor | http://127.0.0.1:8892 | Start/stop audio, MCP, media relay; approve ChatGPT access |
| MCP gateway | https://video.178-128-45-70.sslip.io/mcp | Authenticated ChatGPT audio tools |
| Game supervisor | http://127.0.0.1:8891 | Game, 3D workers, game relay and HTTP audio adapter |

## Ownership and compatibility

Canonical voice engine, server and UI now live in this folder. Thin Python compatibility imports remain under `scripts/` for existing integrations/tests. Shared localization uses `app/locales/ru.json` and `app/locales/he.json`; speech directions and GPU scheduling are shared libraries, not game-server dependencies. Voice data/models/source recordings remain in `.tools/voice` to preserve the existing installation; `EMBER_VOICE_HOME` can select another data root. They are not uploaded to the relay. MCP authorization records and media receipts live separately in `.tools/ember-video` (`EMBER_VIDEO_HOME` override).

The game-owned `scripts/game_audio_bridge.py` polls the game's authenticated speech queue and submits jobs via the audio HTTP API. It does not import the audio inference engine or open its files. Saved profiles and explicit game voice overrides remain effective. Configure its loopback API address in the game supervisor (`audio_url`); stop game services before changing settings. Other applications can use the studio's documented local API. Remote arbitrary API clients are not enabled by this loopback API.

## ChatGPT connection

Custom connector: **Ember Video**, OAuth, endpoint above. The authorization page displays a short request fingerprint. Match it in the local media supervisor and approve. OAuth uses SDK PKCE/client validation, a separate `audio` scope and expiring access/refresh credentials. Generated-audio download links expire after one hour. Raw references, arbitrary filesystem paths, game tools and service-control endpoints are not exposed by MCP. This is a single-owner local studio, not a multi-tenant hosted service.

Tools: `get_media_capabilities`, `list_voices`, `create_audio`, `get_audio_job`, `get_voice_settings`, `save_voice_settings`. Use a stable `request_id` when retrying a submission. `queued`/`running` are not completion. Only `ready` returns a download URL. Select existing voice IDs from the dynamic library; plain-language requests are interpreted by ChatGPT using the advertised supported directions.

## Deployment and recovery

`deploy/publish.py` configures a small nginx proxy, HTTPS certificate and a second SSH loopback port (18893 → local 8893). It does not install inference or store generated media on the cloud server. Verified copies of replaced server configuration are retained only in `.tools/deploy/video-relay-backup`. The game uses its original separate tunnel and domain. Both need the local computer awake.

This folder is the product source within the current repository, not a standalone redistributable installer: a second computer still needs Python environments, shared catalog/assets, licensed model files and its own relay credentials. Never distribute `.env`, OAuth databases or SSH private keys. The launchers can be moved with the repository; virtual environments must be rebuilt on another computer.

## Current boundaries

Audio generation, voice library, enrollment and processing are implemented. Image/video creation, automated multivoice assembly, YouTube uploads/comments and ChatGPT file-based cloning are not implemented. The UI explicitly marks video/images as the next phase. Existing audio capabilities remain available locally; the initial remote connector covers text-to-speech and voice profiles. Pronunciation and emotional expression remain approximate and require listening review.

## Interface languages — 0.3.309 (2026-10-21)

Studio (8890) and supervisor (8892) offer Hebrew/Russian selectors and remember the preference in a same-site localhost cookie. Switching preserves drafts and scene edits; speech language stays separate. Hebrew mirrors layout while code/URLs remain LTR. Request-local translation context isolates concurrent languages. Validate catalog parity/placeholders/template coverage with `tests/test_media_i18n.py`. Native browser controls follow browser locale; MCP default tool descriptions remain Russian.

## Audio recovery and pronunciation — 0.3.311

The result card retains errors and provides ready-recording history. Markup is validated before synthesis: unknown tags are rejected with localized instructions; failed jobs remain inspectable. A status connection failure can be retried without duplicate creation. The pronunciation panel documents manual niqqud priority, partial marking, frontend choice, literal name aliases and bounded delivery/pause tags. These controls do not guarantee exact acoustic pronunciation or acting. Preserve original scripts when repairing unsupported directives.

## Qwen — 0.3.318

Use the studio manual model selector or save `model` in a voice profile. MCP `create_audio(model="qwen3_1_7b")` overrides the model for one request; omission inherits it. `chatterbox` preserves the existing engine. Qwen supports Russian/English here, not Hebrew. Install with `.venv/Scripts/python.exe ember_video/install_qwen.py`; the isolated environment reuses the installed audio runtime libraries but overrides Transformers locally. Cached Whisper small is required for reference transcription. Weights and tokenizer are stored in `.tools/voice/models/Qwen3-TTS-12Hz-1.7B-Base`. No paid services are called.
