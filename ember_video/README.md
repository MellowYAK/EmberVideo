# MANDATORY: TRANSLATION KEYS ONLY — NO HARDCODED UI TEXT

**Every user-facing label, message, error, tooltip, accessibility label, system prompt and generated UI text MUST use a translation key. NEVER embed Hebrew, Russian, English or any other language as interface text in Python, JavaScript, HTML or CSS. Store translations in separate files: `app/locales/he.json` (Hebrew, RTL) and `app/locales/ru.json` (Russian, LTR). Add every new Ember Video key to BOTH files with matching placeholders. This applies to every screen and every changed line of UI code, including the supervisor.** User-authored names/scripts, protocol IDs, code identifiers and linguistic parsing rules are data. Never translate user content when switching interface language. UI language is independent of speech language.

# Ember Video — application package

This directory is the Python/UI package of the **standalone EmberVideo repository**, not a monorepo shared with Ember Table. The repository root is one directory above this file. On the maintained Windows installation it is `E:/EmberVideo/app`.

## Install and start

Run commands from the repository root. Follow the [root README](../README.md) for the Windows/Linux installers and known platform limitations.

- Windows: `powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1`, then `.\start.ps1`.
- Linux core: `bash install.sh`, then `bash start.sh`.
- Studio: http://127.0.0.1:8890/ ; manager: http://127.0.0.1:8892/ ; local MCP gateway: http://127.0.0.1:8893/mcp.
- Default services: voice_service, video_gateway, video_panel, plus video_relay when configured. Image and animation services require explicit activation.

No game services, 3D workers or game deployment scripts belong to this product. The optional game consumer runs in the game project and communicates over HTTP only.

## Source, data and configuration

See [architecture](../docs/ARCHITECTURE.md) for canonical ownership. Source lives here; thin compatibility imports live in `scripts/`. RU/HE catalogs are under `app/locales/`. Runtime data is private and excluded from Git. Models and reference recordings are not installed by the core installer.

## Remote ChatGPT access

A fresh installation is loopback-only. To use remote ChatGPT, configure your own authenticated HTTPS gateway and relay; do not reuse the old installation's public hostname or credentials. The local manager exposes approval controls. The running MCP capability/tool catalog is authoritative; tools and installed engines are not inferred from historical release notes.

`deploy/video_relay.py` is a deployment-specific relay configuration utility, not a universal installer. There is no game `deploy/publish.py` in this repository. Consult its configuration requirements before using it; ordinary installation/startup uses the root scripts.

## Historical notes

Previous monorepo instructions are retained in [the archive](../docs/archive/LEGACY_AUDIO_README.md). They are not instructions for this installation.
