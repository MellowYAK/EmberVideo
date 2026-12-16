# Evolving roadmap
Updated 2026-12-16. Approved requirements and proposed ideas are separate.

## Approved / active
| Stage | Requirements | Dependencies | Completion criteria |
|---|---|---|---|
| RC23 delivered | FLEURS dependency and interpreter isolation | RC22 failure log | Source committed, installer built and published (done); owner acceptance pending |
| Next RC (number provisional) | Diagnose remaining optional installation failures; repair only evidenced causes, preserve resumability, existing resources, CPU/GPU selection and accurate completion reporting | Latest owner installation log and current provisioning source | Each confirmed failure mapped to source fix, commit/push, versioned installer and manifest delivered; owner runtime acceptance separate |
| Installer acceptance | Correct component/voice accounting, exact licensed reference hashes, safe repair and no destructive changes | Owner runs installer on intended machine | Owner confirms results; unresolved failures remain open |
| Connection/update acceptance | Authenticated MCP negotiation, relay diagnostics, trusted release manifest, preserved in-place updates and rollback | Owner-configured endpoints and credentials | Owner confirms actual workflow; never expose credentials |
| Ongoing continuity | Maintain handoff/progress/roadmap/changelog throughout work | Every change | Accurate checkpoint committed and pushed; next task explicit |

Existing requirements: standalone media studio, bilingual UI, modular optional engines, hardware-safe provisioning, no automatic driver installs, preserve private media and account state. See README, AGENTS and architecture. Owner constraints: no optional tests, dry runs, GitHub Actions or automatic launch.

## Research / unresolved evidence
Obtain exact remaining RC22 failure messages and dependency context; investigate FLEURS hash mismatch only if owner reports it after RC23. Hardware/VM storage issue root cause unconfirmed (RC14 evidence); do not assume GPU fault. Full Linux optional engine portability remains unverified.

## Proposed future ideas (not approved implementation)
Improve portable optional-engine packaging, richer offline repair diagnostics and reproducible component manifests; evaluate only after current installation failures and owner acceptance. Add new user ideas here with approval status, dependencies and acceptance criteria rather than losing them between chats.


## RC24 development checkpoint — 2026-12-16
RC24 source checkpoint: be53bb5d9da58575a707b0430c7e5142f321ccc6. Public reference repair now stages and hash-verifies replacement before atomically replacing the existing file, preserving a full-hash backup. Independently verified by source inspection, not attributed to RC22 failures. RC22 log search timed out; older RC19 logs are not equivalent. No runtime tests or launch. Next: recover exact RC22 log, inspect remaining failures, finalize RC24 version/build/delivery; RC23 remains published version.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.


## RC24 published delivery — 2026-12-16
Version 0.3.440-rc24 was built successfully from commit `8b2d6bdf9ff2a8b0cad4f09e3bb7ea5623db8230` with `-SkipSyntaxValidation` (no optional tests). Windows installer, source ZIP, tray executable, launcher and SHA256SUMS published as GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc24 . The same deliverables were copied to `D:/SHARE/EmberVideo-RC24-FINAL/` along with `release-manifest.json`, and `D:/SHARE/EMBER-VIDEO-RC24-LATEST-LOCATION.txt` points to the EXE. Installer SHA256: `cd2053afca7e588e6a33656d4bcbdb32a7192bed00189774f74b4037bd1283ac`. Actual installation into maintained runtime `E:/EmberVideo/app` has **not** been run because the standing constraint forbids launching the application after deployment and actual owner runtime acceptance is separate. RC22 other optional failures remain unresolved, tracked independently; exact log was not recovered. Next: owner installation and runtime acceptance when authorized, or independent approved roadmap tasks. Never claim installation acceptance based on file delivery.
