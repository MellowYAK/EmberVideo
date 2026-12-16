# Development progress
Updated 2026-12-16. Source implementation and delivery are distinct from owner runtime acceptance.

| Milestone | Actual source changes | Commit |
|---|---|---|
| RC14 | Classic installer restored with Copper artwork | b343206 |
| RC15 | Modular tools/models/media, hardware compatibility, item counts | e9f76dc |
| RC16 | Detailed progress and explicit VM GPU package test option | 149d5ad |
| RC17 | Nested model installer VM package/progress support | f4e12a9 |
| RC18 | PowerShell Tools collision fix, MCP tunnel selection | 595e7b6 |
| RC19 | Python runtime provisioning recovery, diagnostics | 7ef179e |
| RC20 | Incremental repair, optional omissions | c89d517 |
| RC21 | Resumable downloads and targeted reference repair | c56b710 |
| RC22 | Connection diagnostics, in-place update, tray, authenticated GitHub updater and MCP negotiation | 887a3e0, 96460a2, 1f90866 |
| RC23 | Explicit SoundFile 0.13.1 provisioning and FLEURS normalization in application interpreter | 3fbd884 |

Earlier milestones: README, docs/RELEASE_HISTORY.md and RC12–RC15 handoffs retain original evidence. Do not infer runtime acceptance from commits.

## Latest confirmed checkpoint
RC23 source pushed to rc12-copper; Windows installer compiled (66,131,456 bytes), source ZIP, tray, launcher, checksums and manifest delivered under D:/SHARE/EmberVideo-RC23-FINAL. GitHub prerelease v0.3.440-rc23 published with installer/source/tray/checksums/manifest. Source commit 3fbd884db44fcf01554dca402d839388cc125a2d. Changed scripts/setup_media_packs.py, VERSION, ember_video/connection_diagnostics.py, README.md, VALIDATION.md. No tests, dry run or application launch. Compiler warning CS0414 unused Setup.full is nonfatal. Actual installed version unknown; owner acceptance pending.

## Open work
- RC22 owner log: 21/28 components and 10/14 voices completed, four FLEURS voices failed on missing soundfile. RC23 addresses this in source; actual hash reconstruction not verified. Remaining optional failures require exact log evidence, not guesses.
- Next: inspect remaining latest-attempt failures, implement targeted provisioning fixes and release next RC. Do not repeat RC23 work.
- Windows physical GPU, full Linux runtime/GPU, authenticated live MCP and update acceptance remain unconfirmed where not independently evidenced.
- No current confirmed Git/build blocker; prior missing Git author identity resolved locally. No automatic tests or startup authorized.


## RC24 development checkpoint — 2026-12-16
RC24 source checkpoint: be53bb5d9da58575a707b0430c7e5142f321ccc6. Public reference repair now stages and hash-verifies replacement before atomically replacing the existing file, preserving a full-hash backup. Independently verified by source inspection, not attributed to RC22 failures. RC22 log search timed out; older RC19 logs are not equivalent. No runtime tests or launch. Next: recover exact RC22 log, inspect remaining failures, finalize RC24 version/build/delivery; RC23 remains published version.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.


## RC24 published delivery — 2026-12-16
Version 0.3.440-rc24 was built successfully from commit `8b2d6bdf9ff2a8b0cad4f09e3bb7ea5623db8230` with `-SkipSyntaxValidation` (no optional tests). Windows installer, source ZIP, tray executable, launcher and SHA256SUMS published as GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc24 . The same deliverables were copied to `D:/SHARE/EmberVideo-RC24-FINAL/` along with `release-manifest.json`, and `D:/SHARE/EMBER-VIDEO-RC24-LATEST-LOCATION.txt` points to the EXE. Installer SHA256: `cd2053afca7e588e6a33656d4bcbdb32a7192bed00189774f74b4037bd1283ac`. Actual installation into maintained runtime `E:/EmberVideo/app` has **not** been run because the standing constraint forbids launching the application after deployment and actual owner runtime acceptance is separate. RC22 other optional failures remain unresolved, tracked independently; exact log was not recovered. Next: owner installation and runtime acceptance when authorized, or independent approved roadmap tasks. Never claim installation acceptance based on file delivery.
