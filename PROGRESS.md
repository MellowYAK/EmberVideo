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


## RC25 approved priority — incremental GitHub updates (2026-12-16)
Owner VM screenshot confirms installed 0.3.440-rc22 and local-only update UI reporting no configured source. RC24 is published, not confirmed installed. Existing release_updates.py on active branch already supports GitHub Releases with optional external authentication and SHA256 verification; online_setup.py already has inventory, receipts, missing pins and reuse logic. RC24 published asset list did not include release-manifest.json, although it was created locally; updater requires this asset. Do not assume RC22 can bootstrap itself from GitHub: inspect its tagged updater and UI. No clean reinstall or deletion of existing VM data is requested.
Exact next task: implement RC25 end-to-end incremental updater, first inspect RC22/RC24 installer and update flow, then fix release build/publication to always include manifest, correct GitHub default and localized UI, provide one-time in-place bootstrap for RC22 if necessary, automatic periodic version checks (owner confirms installation), secure private-repo access without embedded secrets, preserve prior selections and reconcile all existing components including Python, browsers, animation, graphics, audio, music, effects, English/Russian/Hebrew voices and model caches. Retry missing/failed items only; update incompatible or changed items only; inventory screen with installed/missing/update/failed status. Preserve user projects, settings, data, junctions and rollback. Compare release inventories without reinstalling VM. Publish RC25 with installer, manifest and checksums, no optional tests/dry runs/Actions/application launch. Cloud-first GitHub workflow; no routine direct deployment to owner PC. Owner updates from UI. Acceptance pending until owner verifies actual update. Model weights are downloaded, not bundled; preserve existing bundled voice/media assets and download manifests. No automatic installation without owner confirmation. Continue repository memory protocol V2: verify branch/version/commit and release separately, maintain handoff/progress/roadmap/changelog/AGENTS throughout, commit actual implementation and checkpoints, preserve approved requirements, no secrets, no unauthorized branch changes.


## RC25 source checkpoint — 2026-12-16
- Active development branch: `rc12-copper`; VERSION `0.3.440-rc25`. Source implementation committed to GitHub. Source code and an owner-accepted Windows release remain different states.
- Fixed build pipeline to produce `release-manifest.json` with version, installer filename, SHA-256, source commit. Publisher must attach manifest and checksums to release. RC24 omitted its manifest asset and is not discoverable by the RC22 GitHub updater.
- Implemented six-hour dashboard-driven asynchronous GitHub version discovery; downloads and installer execution remain owner-confirmed. GitHub private access uses external environment/gh credential, never bundled secrets.
- Windows installer now skips byte-identical files, protects junction ancestors during extraction, retains source rollback and existing options/selection receipts. Python optional provisioning writes read-only candidate component inventory (installed/missing/update/failed), preserves previous downloads and model caches. The UI renders the inventory with localized Hebrew/Russian text.
- Exact next unfinished task: build the RC25 Windows installer from clean maintained release checkout, publish installer/source/tray/launcher/SHA256SUMS.txt/release-manifest.json to GitHub prerelease, verify publication read-back and document commit/artifact evidence. Runtime install and acceptance on owner's VM remain pending. Do not run optional tests, dry runs, Actions or application after build.
- Known limitation: inventory statuses are based on files and receipts, not verified dependency-runtime compatibility; component reconciliation still invokes existing optional installers for compatibility. RC22 unidentified optional failures remain separately unresolved, not attributed to RC25.


## RC25 released — 2026-12-16
- Active branch `rc12-copper`; build source commit `a45f3f5e3effd099e22e6dd20f88c6feef771c66`, VERSION `0.3.440-rc25`.
- Windows C# installer compiled successfully with `-SkipSyntaxValidation` and no optional tests; nonfatal compiler warning CS0414 on unused `Setup.full`. Output installer size: 66,153,984 bytes.
- Published GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc25 . Verified release assets: `EmberVideo-Setup-0.3.440-rc25.exe`, `EmberVideo-0.3.440-rc25-source.zip`, `EmberTray.exe`, `Launch-EmberVideo-Setup-0.3.440-rc25.cmd`, `SHA256SUMS.txt`, `release-manifest.json`. All six have uploaded status; GitHub release targets the build commit.
- Verified installer SHA-256: `c62b0b7b4f92da957cb5e8b4dcefcf723a5b28b9d751239cdb46c703bdf0f1a3` matched local manifest and GitHub asset digest. Versioned local release copy: `D:/SHARE/EmberVideo-RC25-FINAL/`.
- RC25 is a published source/binary delivery, **not** an accepted installation. No VM installation, no automatic software startup, no GitHub Actions, tests or dry runs. RC22 remains the last owner-confirmed VM version.
- First remaining acceptance action: owner authenticates GitHub access for private repository under their Windows user if needed, opens existing RC22 updater and requests update check. Owner confirms stage/install; if old updater fails, use RC25 EXE for one-time in-place upgrade pointed at current installation (never fresh reinstall), and preserve user data. Observe component inventory and actual receipts. Fix only evidenced failures.
- Future enhancement remains: strong compatible dependency inventory/version verification and targeted retries for all engines; current optional model routines still reconcile rather than skipping based solely on markers. Exact unresolved RC22 optional failure logs remain unavailable.
