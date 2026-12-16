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
