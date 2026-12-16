# Windows 0.3.440-rc14 — classic installer with Copper artwork
The four-step RC11 wizard and dependency-selection/execution backend are restored. Copper visual resources, new bilingual explanations, component artwork previews, rotating installation slideshow and RC13 startup diagnostics are retained. No additional component installers, per-engine flags, Copper media generation or online source clone are required. Existing compatible dependencies and user data are preserved as in RC11. Windows runtime acceptance remains pending.

## Build
Use scripts/build_windows_release.ps1 on Windows from committed source on rc12-copper. Artwork is build-time embedded; the installer uses the original RC11 dependency selection and Setup.ps1/online_setup.py. RC13 startup log remains under %LOCALAPPDATA%\EmberVideo\Logs. This change is presentation-only relative to the RC11 installation engine; it does not reintroduce private bridge credentials or voice recordings.
