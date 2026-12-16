# Ember Video — permanent project handoff
Checkpoint: 2026-12-16. Start here in every new conversation.

## Project and actual state
Standalone local audio/video production studio with browser UI, HTTP API and authenticated MCP gateway. Narration, voice profiles/training, dubbing/transcription, scenes/captions, media rendering, image/video engines and publishing integrations. Ember Table is separate; optional integration is HTTP only.
- Repository: https://github.com/MellowYAK/EmberVideo ; active development branch: rc12-copper (not default main).
- Release checkout: D:/EmberVideo-Release-0.3.440-rc18/FILES/release-git. Maintained runtime checkout per architecture: E:/EmberVideo/app; voice/data junction targets E:/EmberVideo/voice and E:/EmberVideo/data. Fresh installations use .venv and .tools. Latest owner installation log used E:/en/EmberVideo-0.3.440-rc19; do not assume that folder name equals installed version.
- Development VERSION and published release: 0.3.440-rc24, source commit 3fbd884db44fcf01554dca402d839388cc125a2d. Release: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc23 .
- Installer delivered to D:/SHARE/EmberVideo-RC23-FINAL/EmberVideo-Setup-0.3.440-rc23.exe. Build output D:/EmberVideo-Release-0.3.440-rc23/FILES. RC23 not executed; actual installed version remains unconfirmed. Last observed installation attempt RC22 reported exit 0 with optional failures.
- Installer SHA256: 5a9113c87511f966f37aab5bb626786672e6d6ed5b7f6ca231935a0831e49b0b.

## Architecture and interfaces
Python 3.12+, local web services, HTML/CSS/JS, FFmpeg, optional inference environments, Windows native C# Copper installer/tray and PowerShell provisioning; Linux core shell installer. See [architecture](docs/ARCHITECTURE.md).
- ember_video/: gateway.py, panel.py, manage.py, voice_server.py, relay.py; voice_* adapters, dubbing*, scene*, media*, transcription.py, image_video*, text_image*, social.py, youtube.py, tiktok.py, buffer_social.py. connection_diagnostics.py and release_updates.py implement RC22 diagnostics and updater.
- scripts/: WindowsSetup.cs, EmberTray.cs, build_windows_release.ps1, setup_media_packs.py, bootstrap.py; root Setup.ps1, install.ps1/install.sh, start.ps1/start.sh.
- app/locales/{ru,he}.json: matching translation keys; no hardcoded UI strings.
- assets/local_voices/: manifest and source/license evidence; tests/ isolated tests (not authorized to run in current workflow).
- Studio 127.0.0.1:8890; manager 8892; gateway health 8893/health. MCP via authenticated gateway/optional HTTPS relay; discover current tool schemas from authorized connector or gateway source, never invent names. Default services voice_service, video_gateway, video_panel, configured video_relay; image/animation opt-in.
- Development tools: GitHub connector for repository reads/writes, MellowCodex authorized Windows command/file tools, Ember Video MCP for production operations. Rediscover current tools each session; do not assume prior connection failures persist. CLI: git, gh, PowerShell, Python; lifecycle commands documented in README (owner execution only unless explicitly authorized).

## Build and delivery
Commit source on active branch, bump VERSION for new binary releases, update README/VALIDATION and memory files, push. From release checkout use scripts/build_windows_release.ps1 -OutputDirectory <versioned output> -SkipSyntaxValidation. Copy installer, source ZIP, launcher, tray and SHA256SUMS to versioned D:/SHARE folder; generate release-manifest.json with version/channel/filename/sha256/git_commit; publish prerelease via gh release create targeting exact source commit. Do not overwrite locked installers; use versioned folder and pointer. RC22 updater supports trusted local manifest or authenticated GitHub Releases, verifies hash, preserves data and managed-source rollback. Credentials remain external. No automatic GPU drivers or CUDA toolkit; respect hardware profile and CPU fallback.

## Permanent protocol
1. Read this file, PROGRESS, ROADMAP, CHANGELOG, AGENTS, architecture and relevant source before changes. Check actual branch, HEAD, VERSION, working tree and release/installation evidence; distinguish source, build, publication and installed acceptance.
2. Select first unfinished approved requirement. Preserve completed work, unrelated changes, user media, junctions, settings and accounts. Rediscover authorized tools; use alternative authorized routes when needed. Continue implementation, not status-only replies, until completion or genuine blocker.
3. Commit actual source and update documentation at each feature, milestone, version, requirement, research finding, architecture decision, significant issue, build/deployment or changed next task. Push checkpoints to Git. Record exact next task, source paths, commit references, blockers and acceptance status. Documentation supports implementation, never substitutes for it.
4. Owner constraints: no optional tests, dry runs, GitHub Actions or automatic software/installer launch after delivery; no test-driven detours. Owner performs runtime acceptance. Do not silently change these constraints. Never store passwords, tokens, private keys, personal recordings, model weights or runtime state in Git.
5. New ideas enter ROADMAP as approved or proposed, with dependencies and completion criteria. Never mark planned or unverified behavior as completed. Historical docs are provenance, not current instructions.

## Exact next unfinished task
Recover the latest RC22 installation failure evidence (owner log; not committed), identify the remaining optional component failures beyond the four FLEURS voice failures, map each to provisioning code, implement confirmed fixes in the next RC, commit/push/build/deliver without launching. RC23 FLEURS fix already exists; do not repeat it. If log is unavailable, record that evidence gap and request only the missing log; do not invent failures. Owner acceptance of RC23 remains pending, including exact FLEURS hash reconstruction and physical GPU/Windows behavior.

## Documentation
[Progress](PROGRESS.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Rules](AGENTS.md) · [README](README.md) · [Validation](VALIDATION.md) · [Architecture](docs/ARCHITECTURE.md) · [Historical releases](docs/RELEASE_HISTORY.md) · [Separation](docs/SEPARATION.md) · [Voice](docs/LOCAL_VOICE.md) · [Training](docs/VOICE_TRAINING.md) · [Image](docs/LOCAL_IMAGE_STUDIO.md) · [Video](docs/IMAGE_VIDEO.md) · [Hardware acceptance](docs/WINDOWS_HARDWARE_ACCEPTANCE.md).


## RC24 development checkpoint — 2026-12-16
RC24 source checkpoint: be53bb5d9da58575a707b0430c7e5142f321ccc6. Public reference repair now stages and hash-verifies replacement before atomically replacing the existing file, preserving a full-hash backup. Independently verified by source inspection, not attributed to RC22 failures. RC22 log search timed out; older RC19 logs are not equivalent. No runtime tests or launch. Next: owner installation/acceptance of RC24 on maintained runtime when authorized; RC22 evidence recovery is tracked separately.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.


## RC24 published delivery — 2026-12-16
Version 0.3.440-rc24 was built successfully from commit `8b2d6bdf9ff2a8b0cad4f09e3bb7ea5623db8230` with `-SkipSyntaxValidation` (no optional tests). Windows installer, source ZIP, tray executable, launcher and SHA256SUMS published as GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc24 . The same deliverables were copied to `D:/SHARE/EmberVideo-RC24-FINAL/` along with `release-manifest.json`, and `D:/SHARE/EMBER-VIDEO-RC24-LATEST-LOCATION.txt` points to the EXE. Installer SHA256: `cd2053afca7e588e6a33656d4bcbdb32a7192bed00189774f74b4037bd1283ac`. Actual installation into maintained runtime `E:/EmberVideo/app` has **not** been run because the standing constraint forbids launching the application after deployment and actual owner runtime acceptance is separate. RC22 other optional failures remain unresolved, tracked independently; exact log was not recovered. Next: owner installation and runtime acceptance when authorized, or independent approved roadmap tasks. Never claim installation acceptance based on file delivery.
