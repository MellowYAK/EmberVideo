# Changelog
Actual source changes only. Release delivery and runtime acceptance are separate; older details retained in README and docs/RELEASE_HISTORY.md.

## 0.3.440-rc23 — 2026-12-16
- Fixed missing SoundFile dependency in FLEURS reference provisioning; pinned soundfile==0.13.1 alongside pyarrow.
- Moved normalization to the provisioned application interpreter; retained exact row identity and final hash requirements.
- Updated VERSION and diagnostics version reference, README and VALIDATION.
- Built Windows installer and published prerelease v0.3.440-rc23; owner runtime acceptance pending. Source 3fbd884.

## 0.3.440-rc22
- On-demand connection diagnostics, local/public instance comparison, DNS/TCP/TLS/OAuth/relay status and optional authenticated MCP initialize/tools/list.
- Trusted local or authenticated GitHub release discovery, SHA256 staging, tray update controls and Windows breakaway installer handoff.
- In-place updates preserve data/settings with managed-source backup/rollback; Hebrew/Russian UI.
- Source 887a3e0, 96460a2, 1f90866; final prerelease published.

## RC21
- Resumable downloads and targeted reference repair (c56b710).
## RC20
- Incremental repair and completion with optional omissions (c89d517).
## RC19
- Python runtime provisioning recovery and retained diagnostics (7ef179e).
## RC18
- PowerShell Tools validation collision fix and MCP tunnel selection (595e7b6).
## RC17
- VM package option and progress propagated to nested model installers (f4e12a9).
## RC16
- Detailed category/download/install counts and explicit VM GPU package option (149d5ad).
## RC15
- Hardware-safe modular installer, optional licensed reference voices and original starter music, item counts instead of ETA (e9f76dc).
## RC14
- Restored classic RC11 installation flow with Copper artwork and bilingual explanations (b343206).
## Earlier history
See [README](README.md), [release history](docs/RELEASE_HISTORY.md), [RC12](RC12-HANDOFF.md), [RC13](RC13-HANDOFF.md), [RC14](RC14-HANDOFF.md), [RC15](RC15-HANDOFF.md). Historical runtime claims retain their original scope.


## RC24 development checkpoint — 2026-12-16
RC24 source checkpoint: be53bb5d9da58575a707b0430c7e5142f321ccc6. Public reference repair now stages and hash-verifies replacement before atomically replacing the existing file, preserving a full-hash backup. Independently verified by source inspection, not attributed to RC22 failures. RC22 log search timed out; older RC19 logs are not equivalent. No runtime tests or launch. Next: recover exact RC22 log, inspect remaining failures, finalize RC24 version/build/delivery; RC23 remains published version.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.


## RC24 published delivery — 2026-12-16
Version 0.3.440-rc24 was built successfully from commit `8b2d6bdf9ff2a8b0cad4f09e3bb7ea5623db8230` with `-SkipSyntaxValidation` (no optional tests). Windows installer, source ZIP, tray executable, launcher and SHA256SUMS published as GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc24 . The same deliverables were copied to `D:/SHARE/EmberVideo-RC24-FINAL/` along with `release-manifest.json`, and `D:/SHARE/EMBER-VIDEO-RC24-LATEST-LOCATION.txt` points to the EXE. Installer SHA256: `cd2053afca7e588e6a33656d4bcbdb32a7192bed00189774f74b4037bd1283ac`. Actual installation into maintained runtime `E:/EmberVideo/app` has **not** been run because the standing constraint forbids launching the application after deployment and actual owner runtime acceptance is separate. RC22 other optional failures remain unresolved, tracked independently; exact log was not recovered. Next: owner installation and runtime acceptance when authorized, or independent approved roadmap tasks. Never claim installation acceptance based on file delivery.
