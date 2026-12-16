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
