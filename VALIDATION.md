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

## Ember Video 0.3.440-rc26 | Stage 2 source | 2026-12-16

- Import local images, audio and video by picker or drop. Identify legacy duplicates, attach media to projects, and use library tracks and clips for transcription, scenes and dubbing.
- Reconcile components using receipts and content hashes. Preserve existing choices, isolate reference reconstruction, and record managed rollback and installation outcomes.
- Check for releases when the manager starts and every six hours while active. Verify staged installers before user-confirmed execution.

Current delivery is source in MellowYAK/EmberVideo on `rc12-copper`. RC25 remains the last reported release, RC22 the last reported VM installation. No RC26 EXE or release has been produced. The next task is the owner's Windows build. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) is the entry point. Older delivery instructions below are historical.

Python bytecode and JavaScript compilation are source checks only. No runtime, Windows, optional or dry-run validation. Verify real installs, private release discovery, voice hashes, import workflows and recovery during owner acceptance.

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

## RC25 source implementation checkpoint — 2026-12-16
- Windows build script now writes a required release-manifest.json, includes tray in checksum inventory and requires release upload of manifest + SHA256SUMS. GitHub private repository access remains user-managed, with no embedded secret.
- Dashboard uses periodic cached status checking; no background stage/install. Read-only component inventory and Hebrew/Russian translations added.
- Windows installer skips identical extracted files with SHA-256 comparison; managed-source rollback and saved attempts retained, and pre-existing junction ancestors are guarded.
- Provisioning writes component-inventory.json with installed/missing/update/failed candidate states. Resource presence is advisory, not runtime verification; unchanged optional models are not blindly skipped based on existence alone.
- RC22 VM owner observation: installed; RC24 manifest missing from published release. RC25 publication and actual upgrade acceptance remain separate until confirmed.
- Optional tests, dry runs, GitHub Actions and automatic application startup are prohibited and were not run in this source update.

## 0.3.440-rc18 — setup and MCP tunnel
Keep the Tools selection separate from the .tools directory in Windows PowerShell. Always include the MCP tunnel. Use a private configuration beside the installer or in the target directory, otherwise retain existing settings. No private keys are bundled. Remote connectivity requires a configured relay. VM verification pending.

## 0.3.440-rc17 — complete nested provisioning progress
RC16 follow-up before delivery: nested model provisioning invokes the same pip progress adapter; VM package-only CUDA provisioning includes the LTX package path but never claims real GPU compatibility. Dubbing files have a fixed seven-file readiness count. The owner will perform actual Windows and physical GPU acceptance.

## 0.3.440-rc16 — detailed progress and VM package testing
Separate category and work-item counts, known transfer counts/bytes, and per-pip-batch package installation completion. Resolver download counts are explicitly marked discovered until the plan closes; subprocesses without a known file total retain stage counts. The optional VM-only package test permits NVIDIA CUDA, AMD/Intel Vulkan/CPU or generic package provisioning without claiming physical GPU acceleration. Normal setup still auto-selects detected compatible hardware. No display driver or CUDA Toolkit installation. Reduced synchronous diagnostic write amplification. RC14 crash dump contains a WHEA device-driver error record naming STORPORT/stornvme and VMware Virtual NVMe Disk; storage stack is implicated, specific root cause unconfirmed. Windows and physical GPU acceptance remain pending.

## 0.3.440-rc15 — 2026-12-16

RC14 VM log showed a selected CUDA profile but only VMware SVGA 3D; the reboot occurred during PyTorch CUDA installation. This does not establish the Windows root cause. RC15 enforces detected compute capability in both layers and changes installation planning. Build checks only; owner VM and GPU installation acceptance pending.

## 0.3.440-rc14 - 2026-12-16

RC11 setup stages, hardware selection, optional component choices, dependency reuse and repair restored. Visual presentation and bilingual descriptions updated using Copper assets; RC13 startup diagnostics retained. No full Windows installation or GPU tests performed; owner acceptance pending.

## 0.3.440-rc13 - 2026-12-16

Startup repair: capture startup and fatal exceptions before installation begins; recover from missing/corrupt artwork; build on Windows via the existing Windows release workflow. No Windows runtime installation or GPU acceptance is claimed. The owner will verify installation on a fresh Windows system.

## 0.3.439 - 2026-11-10

Three resolver tests passed. Synthetic Windows DPAPI roundtrip passed using builtin PowerShell. Real credential values were not printed. Server restart and OAuth renewal acceptance: PENDING.


## 0.3.440-rc22 delivery
Owner requested no tests, no dry run, no GitHub Actions, and no application startup. Windows packaging compilation is permitted. Runtime functionality and GPU/VM interaction are unverified until owner acceptance.

RC23: SoundFile provisioning and interpreter isolation corrected; runtime tests not executed per owner instruction.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.
