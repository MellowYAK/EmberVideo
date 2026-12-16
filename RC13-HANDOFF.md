# Ember Video 0.3.440-rc13 — startup repair
Copper startup repair: Windows-native build, full embedded source, optional artwork fallback, early startup diagnostics and visible fatal-error dialog. The previous Mono-built online EXE is superseded. Start the new installer from an extracted local Windows folder. Startup log: `%LOCALAPPDATA%\EmberVideo\Logs\setup-startup.log` (fallback `%TEMP%\EmberVideo\Logs\setup-startup.log`). No automatic GPU drivers. Windows installation and runtime acceptance remain pending.


## Build and distribution
Build from committed rc12-copper source using scripts/build_windows_release.ps1 on Windows. The EXE embeds the full source, tray, and Copper artwork; no repository clone at install time. Use the EXE directly or the accompanying optional diagnostic CMD. The RC12 online package is not a supported release. The installer remains unsigned; Windows installation is for owner acceptance.

## Previous RC12 scope (unchanged)
# Ember Video 0.3.440-rc12 • Copper
Base MellowYAK/EmberVideo rc11-distribution at c556d1568ee8db4da0ba7e95663af49ecbfff7bb. This commit continues RC11 on rc11-distribution. Run scripts/build_windows_release.ps1 -OutputDirectory C:\EmberBuild on Windows with Python and Git. Build from a clean checkout. The Windows release includes application source from Git HEAD and needs internet for dependencies. The earlier online preview used a separate overlay and required private repository access.

## Artwork
Replace individual PNG entries in assets/installer/copper/ under screens or slides. Preserve forward slash paths and the 2:3 ratio. Adjust scripts/Copper.cs for new filenames. Replace assets/installer/ember.ico to change the executable icon. Rebuild. EN and RU strings live in scripts/setup-strings.tsv. The six storytelling illustrations have English lettering. The artwork illustrates production workflows and does not connect accounts or publish anything.

## Scope
Eleven steps, five profiles (CPU, NVIDIA CUDA, AMD, Intel, generic Vulkan), mismatch warning, actual free space, rough planning estimates in GiB. CPU excludes local images and video. CUDA is required for local animation. Core, shared voice, Chatterbox model, eSpeech, Qwen, CosyVoice, Enhance, Hebrew pronunciation, Whisper and dubbing options. Dubbing includes ASR. Shared dependencies remain shared. Music and captions add two locally synthesized WAV loops and two starter SRT files in Copper Media for manual import. No independent translator, downloadable speaker catalog or separate model-by-model video picker. Training has no independent installer. No new production or publishing engine was added.

## Repair and checks
Choose the same target again to reload copper-plan.txt. Repair reapplies application files and reruns selected stages with existing caches. It does not resume every download by byte. ETA uses prior duration for a matching profile and plan plus download estimates where available. Export ZIP after completion or failure. Review diagnostics before sharing as local paths or sensitive data may remain. No logs are sent automatically. The installer removes alert icons from stop and destination prompts, filters bell characters and avoids editing a read-only log. Windows sounds still need verification.
Compiled for x64 using Mono. No Windows execution, hardware, GPU, authentication, setup, interruption or end-to-end testing. Verify on clean Windows before distribution. Unsigned build.
