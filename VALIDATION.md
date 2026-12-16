## 0.3.440-rc15 — 2026-12-16

RC14 VM log showed a selected CUDA profile but only VMware SVGA 3D; the reboot occurred during PyTorch CUDA installation. This does not establish the Windows root cause. RC15 enforces detected compute capability in both layers and changes installation planning. Build checks only; owner VM and GPU installation acceptance pending.

## 0.3.440-rc14 - 2026-12-16

RC11 setup stages, hardware selection, optional component choices, dependency reuse and repair restored. Visual presentation and bilingual descriptions updated using Copper assets; RC13 startup diagnostics retained. No full Windows installation or GPU tests performed; owner acceptance pending.

## 0.3.440-rc13 - 2026-12-16

Startup repair: capture startup and fatal exceptions before installation begins; recover from missing/corrupt artwork; build on Windows via the existing Windows release workflow. No Windows runtime installation or GPU acceptance is claimed. The owner will verify installation on a fresh Windows system.

## 0.3.439 - 2026-11-10

Three resolver tests passed. Synthetic Windows DPAPI roundtrip passed using builtin PowerShell. Real credential values were not printed. Server restart and OAuth renewal acceptance: PENDING.

