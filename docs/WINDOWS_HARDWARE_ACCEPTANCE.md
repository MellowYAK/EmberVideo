# Windows hardware profiles and acceptance

One installer selects a hardware-specific dependency route. These are implementation targets, not certified compatibility results.

| Profile | Voice / speech | Image | Video / training |
|---|---|---|---|
| CPU | PyTorch CPU wheels | External provider | Not offered in this release |
| NVIDIA compatible CUDA | PyTorch CUDA 12.4 wheels, compatible driver required | CUDA runtime | Selected CUDA components; verify actual availability |
| AMD with Vulkan | CPU voice and speech wheels | Vulkan image runtime | Not offered in this release |
| Intel / generic with Vulkan | CPU voice and speech wheels | Vulkan image runtime | Not offered in this release |

Do not force CUDA wheels on AMD or CPU. AMD Vulkan is not ROCm acceleration for voice.
For each profile use a clean Windows environment, record GPU/driver and actual selected profile, install selected supported components, check per-component receipts and logs, launch dashboard, generate a short voice sample, test speech recognition, and test image/video only where supported. Verify repair reuses existing dependencies and that temporary setup files disappear. Record each result separately. No hardware profile is certified merely by compilation.

## Relay
Local MCP is the default. Remote access is optional; use an independently configured HTTPS endpoint and authorized tunnel identity. The example sidecar contains placeholders only. No personal endpoint or credentials are distributed. Windows OpenSSH Client is required for the current SSH bridge; the installer reports its absence. YakRelay integration is a future separate acceptance item.
