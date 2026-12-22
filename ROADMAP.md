## 0.3.440-rc35 — Windows installer recovery and MCP voice catalog

- Owner incident: RC34 fresh install to `C:\Program Files\Ember video` failed at core pip provisioning with `No such file or directory: C:\Program`. The compute constraint is now passed as a percent-encoded file URI rather than a whitespace-split pip environment value.
- Pin Chatterbox and faster-whisper-small to explicit upstream revisions. The release manifest contains the actual SHA-256 values of 12 Chatterbox weight files and Whisper model.bin; Xet storage IDs are not content checksums. Other files are checked against revision-specific Git/LFS metadata and sizes. Correct existing downloads are retained; missing/damaged files alone are fetched and verified before a receipt is issued. Metadata failure never marks an unverified file healthy.
- Use the pinned local Chatterbox weights for Hebrew TTS and the pinned Whisper directory for the voice engine's transcription. Chatterbox availability no longer defaults to true for missing weights.
- MCP `list_voices` exposes voice IDs, language/gender, compatible and available model IDs, saved quality settings, reference status and fine-tuning/adapter status. Optional model filtering. Actual voice quality is not scored without listening/measurement. Use the explicit `voice_id` and `model` with `create_audio`.
- Existing RC33/34 same-directory update and repair reconciliation remains in place; prior selections and compatible resources are retained, failed selected models are retried. No driver replacement. The in-app updater requires a published RC35 installer and release manifest, not only a source commit.

Active branch: `rc12-copper`. Base: `cc9b32eda3a0fd20a841af6ca215f09f0fe3f2f3`. Source-only delivery. Owner builds with YakCompiler, then publishes the signed/verified installer and manifest via the existing release procedure. No tests, syntax checks, compilation, Actions or Windows acceptance run here. Next physical acceptance: upgrade the friend's RC34 installation in place, check Chatterbox and Whisper receipts, produce Hebrew audio and transcribe a sample; verify MCP voice selection and truthful availability. Also confirm a fresh install in a path with spaces. Keep RC34 OAuth and all unrelated components.

## 0.3.440-rc34 — MCP OAuth first-contact discovery

- Distinguish an unauthenticated MCP discovery request from a rejected credential. Return 401 with a Bearer challenge including the exact RFC 9728 metadata URL and `audio` scope, without `invalid_token` for a missing credential. Actual invalid credentials remain rejected; the existing SDK enforces bearer authorization, resource binding and scope.
- Serve both path-aware and root protected-resource metadata explicitly, using the configured canonical origin, with OAuth discovery, dynamic registration, PKCE, browser pairing and explicit local approval preserved.
- Record bounded connection stages in `.tools/ember-video/diagnostics/mcp-connections.jsonl` (or the configured data directory). Only route, method, status and credential presence are logged; no token, code, query or client data.

Source implementation only; live OAuth and Windows acceptance remain pending. See PROJECT_HANDOFF.md and VALIDATION.md.

## 0.3.440-rc33 — standard OAuth and target-version reconciliation

- HTTP MCP/OAuth is the primary connection: browser pairing code, Windows tray notification, matching client/callback preview, explicit allow/deny, PKCE and automatic callback. Opening Ember starts the installed voice, MCP and management services. Image/animation generators remain opt-in.
- CPU, AMD, Intel and generic profiles share the CPU audio dependency recipe. Target package versions and file integrity can establish compatibility across recipe revisions; valid legacy core/audio/model components can be adopted with package/upstream evidence. Unknown content is reconciled, never trusted by version or directory presence alone.
- Setup records installed-release.json and per-attempt update-plan.json with previous/target versions and outcomes. It compares the current target directly, so skipped releases need no repeated installers. Existing selected/new/missing components are reconciled individually. The UI shows reused, updated, repaired or newly installed.

Source delivery only; Windows build, installation and live OAuth/client acceptance remain pending.

## 0.3.440-rc32 — updates and standard MCP

- Public RC discovery and manifest/installer downloads use GitHub release URLs independently of anonymous REST quotas; authenticated API fallback remains. Real rate limits carry a retry time. Release changes are displayed in Russian/Hebrew when the release supplies them.
- Standard MCP is installed with core. Connect YakRelay using command and args from .tools/services/mcp-client.json or the manager's MCP section. stdio needs no external IP, SSH sidecar or OAuth; the client starts the local audio backend and signed media gateway. HTTP retains OAuth.
- Repair includes Standard MCP with core and prerequisites. File-presence reminders distinguish missing files from content verified after confirmation. Optional private SSH bridge is labelled separately. Models, media, private relay settings and unrelated selections are preserved.

Source implementation delivered; Windows build, update/Repair acceptance and YakRelay client connection remain owner-operated and unverified. No new tests or builds were run.

## 0.3.440-rc31 — selective Repair

Run Windows acceptance for fresh installation, upgrade, interrupted resume, selective and full Repair. Verify long paths, journal recovery and short CosyVoice inference. Compare identical 28-item runs on the same VM, including a cold receipt migration and a warm second pass. Preserve owner-operated builds and Defender validation.

## 0.3.440-rc29 — installer integrity and recovery

Branch `rc12-copper`. RC29 is a source checkpoint. Build and Windows acceptance are owner-operated through YakCompiler.

- Owner evidence for RC28: 32m 25s, 26/28 selected components completed, 14 reused, 11 reported updated, one repaired, two failed. Voice Enhance and Sound Pack failed. ESpeech completed, CosyVoice repaired, all 14 reference voices reused. Exit 0, `installed_with_warnings` / `installed_with_omissions`, without application launch or installer crash. The upgraded destination retains its historical `E:\en\EmberVideo-0.3.440-rc19` name. Verification totals were cumulative (173,178 checks and 47,665,109,108 bytes).
- Enhance previously wrote a portable YAML over the pinned source YAML that Hugging Face metadata verified. RC29 verifies the preserved upstream YAML and all three required stage files against the pinned revision, derives the runtime YAML separately, and replaces invalid model files only after staged SHA-256 verification. A model failure occurs before the engine environment transaction. Existing matching weights are reused.
- The committed Digital Audio license is LF and its bytes match both checked-in indexes. The sound and delivery indexes agree on all 462 entries. The old installer did not expose the bytes of the mismatched installed license, so the specific RC28 transformation remains unconfirmed. RC29 pins checkout bytes with Git attributes; native extraction validates the managed sound payload before replacement, and provisioning lists all remaining SHA-256 mismatches. License files remain managed.
- Enhance and CosyVoice previously listed the ESpeech environment as their own. ESpeech now owns its venv checks. Runtime overlays still provide shared dependencies through explicit paths. Pip targets the engine interpreter and ignores inherited Python and pip destination overrides. OmegaConf pins remain engine-specific.
- Inventory caches hashes within an attempt and invalidates them when file identity changes. Compatibility uses component inputs and recognizes RC27/RC28 recipes when their files pass integrity verification. Per-component metrics and mismatch events go into the attempt summary. Read `provisioning.json` and the wizard `manifest.json` for the machine-readable result. Exit 0 still allows explicitly reported optional omissions.

Owner acceptance: build this commit with YakCompiler, select the same 28 components and upgrade the existing RC28 destination. Inspect the unified attempt log and both JSON results. Verify Enhance and Sound Pack, check ESpeech/CosyVoice and all 14 voices, then perform a second run to check reuse and run the engines to validate runtime behavior. Windows installation, VM performance and runtime acceptance are pending. RC28's HTTP 403 source and the original installed license digest require Windows evidence.

## RC27 — active Git development checkpoint

Active branch: `rc12-copper`. VERSION: `0.3.440-rc27`.
This checkpoint contains the RC26 installation fixes described below, plus the
installer target version shown on the first screen and every subsequent wizard
screen. The value comes from the embedded VERSION resource, never a hardcoded RC.

Delivery is Git only. Do not create ZIPs, upload chat artifacts, compile, install,
launch or publish a binary release. The owner builds with the existing YakCompiler
using https://github.com/MellowYAK/EmberVideo/tree/rc12-copper . Maintain this branch
and the repository handoff; do not create a replacement development branch.
The earlier uncommitted patch/file-delivery instructions below are superseded:
these changes belong to the RC27 Git source checkpoint. RC26 remains the latest
published binary. RC27 Windows build and acceptance remain pending. Source
validation: Python syntax, JSON/translation structure and diff checks only.

Next: owner builds this RC27 source, then supplies actual Windows acceptance logs.
Do not repeat source work or claim the RC27 installer has already been built.

### Prior implementation detail and evidence

## 0.3.440-rc27 — source patch, 2026-12-16

- Show actual integrity scan progress before provisioning; clear prerequisite counters.
- Try public GitHub access before optional credentials; distinguish rate limit and access failure.
- Consolidate installation diagnostics and retain native prerequisite logs in the main log.
- Use short isolated pip build paths for the evidenced WinError 206; exclude desktop.ini from audio hashes.

Base RC26: aba095846dafe13d40df463a42826aea62352f8a. Source patch only; not pushed,
built, released or installed. RC26 publication verified, installation ended 24/28
with four failures. All four FLEURS hashes passed. Read PROJECT_HANDOFF.md for
precise evidence, scope and next owner action. Older RC25/no-RC26-release statements
below are obsolete. Windows acceptance remains pending. Current owner instructions
require cloud source delivery without agent build, local access or GitHub push.

### Previous records

## YakCompiler | Owner-operated Windows builds

Build entry point is D:\YAKCOMPILER\Start.cmd on the owner's Windows PC. Paste the repository, branch or full commit URL. The bare repository URL selects rc12-copper. The operator builds locally and may publish the verified files to a GitHub prerelease with a separate confirmation. No agent launch, Actions or automatic publication. A ready source is not a tested Windows release. RC25 is still the last reported release.

## Ember Video 0.3.440-rc26 | Stage 2 source | 2026-12-16

- Import local images, audio and video by picker or drop. Identify legacy duplicates, attach media to projects, and use library tracks and clips for transcription, scenes and dubbing.
- Reconcile components using receipts and content hashes. Preserve existing choices, isolate reference reconstruction, and record managed rollback and installation outcomes.
- Check for releases when the manager starts and every six hours while active. Verify staged installers before user-confirmed execution.

Current delivery is source in MellowYAK/EmberVideo on `rc12-copper`. RC25 remains the last reported release, RC22 the last reported VM installation. No RC26 EXE or release has been produced. The next task is the owner's Windows build. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) is the entry point. Older delivery instructions below are historical.

Stage 3 is the Windows build, artifact verification and owner acceptance. Publication requires explicit authorization. Binary delta distribution remains a possible future feature.

### Historical notes

## RC26 stage 1 | 2026-12-16 | Source checkpoint

Ember Video 0.3.440-rc26, branch rc12-copper, base a89a414bf4f71b2cfd5cc4b3ed9d16af75ba7e1d. This cloud delivery supersedes the earlier build-first instruction. RC25 remains the last reported release. No push, Actions, Windows build, launch, installation or acceptance in this stage.

- Added content receipts for environments, model files, graphics, video and media, checks of wheel and Hugging Face metadata where available, an inventory of 464 bundled sound files, isolated FLEURS reconstruction, signed prerequisite reuse, rollback backups and structured outcomes.
- The management service schedules release discovery on startup and every six hours. Verified downloads can be recovered after restart. The owner confirms execution. Credentials remain external.
- Next task is stage 2. Start with legacy asset duplicate detection and studio integration, review Hebrew and Russian labels and outstanding RC26 requirements, then prepare the source commit. Windows build and release belong to stage 3. GitHub Actions remains prohibited until explicitly authorized.

See PROJECT_HANDOFF.md for scope, residual risks and operating details.

### Earlier checkpoint (historical)

## 0.3.440-rc26 | Cloud source checkpoint | 2026-12-16

- Added local file import into Images, Music and Clips, SHA-256 duplicate detection, file counts and per-file errors in the Hebrew and Russian UI.
- Enabled first dashboard check immediately, periodic discovery, release notes, byte progress and audit records. Manual installation still requires confirmation and a second digest check.
- Extended dependency logging, wizard selections, environment preservation, Hebrew ASR file reconciliation, FLEURS reconstruction and source/tray rollback.

See PROJECT_HANDOFF.md for the current build procedure, pending verification and limitations. Next step is Windows cloud compilation. RC25 remains published. Earlier entries below are historical.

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
