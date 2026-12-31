# Current architecture — standalone Ember Video

This page describes current ownership. Historical release notes and `docs/archive/` are provenance, not operating instructions. When investigating a discrepancy, inspect current source/configuration and the running capability catalog before acting.

## Repository boundary

- Repository: https://github.com/MellowYAK/EmberVideo .
- Maintained Windows checkout: `E:/EmberVideo/app`. Other installations can use another directory.
- `ember_video/`: media application, inference adapters, UI, API/MCP and supervisor.
- `scripts/`: standalone service launcher, platform helpers, installer bootstrap and compatibility imports.
- `app/locales/`: translation catalogs; this directory does not contain the game application.
- `tests/`: isolated media tests. No game source import is required.
- Ember Table is another project. Its optional audio consumer uses HTTP. Never switch to the game directory to install, edit, start or deploy Ember Video.

## Runtime boundary

| Purpose | Fresh installation | Maintained Windows installation |
| --- | --- | --- |
| Core Python | `.venv` | `E:/EmberVideo/app/.venv` |
| Voice engines/data | `.tools/voice` | Junction to `E:/EmberVideo/voice` |
| Media/projects/accounts | `%LOCALAPPDATA%/EmberVideo/data`, linked from `.tools/ember-video` | The same |
| Service state/private configuration | `.tools/services` | Same, beneath standalone checkout |

Do not remove a junction's target during cleanup. Environments, model weights, personal media and credentials stay out of Git. Existing runtime settings/junctions are preserved by the installer.

## Lifecycle and API

Use root `install.ps1` / `install.sh`, then `start.ps1` / `start.sh`; see [README](../README.md) for commands and limitations. The core installer does not install inference models. Windows core installation is verified; Linux full runtime/GPU operation remains unverified.

The studio binds to 127.0.0.1:8890, manager to 8892 and gateway to 8893. Default startup includes the studio, manager and gateway; the SSH relay starts only when configured. Images and animation are opt-in. No game or 3D process is started.

A fresh install uses a local gateway URL. Remote ChatGPT needs a separately configured authenticated HTTPS endpoint. Existing deployment-specific relay code/credentials are not a portable public deployment recipe.

## Documentation precedence

1. Current source/configuration and observed live capability/status results establish actual behavior.
2. Root README supplies supported install/start instructions; this page supplies ownership/path mapping.
3. Engine guides describe engine-specific setup and explicitly dated validation.
4. `docs/SEPARATION.md` records a particular migration, including old paths for rollback.
5. `docs/RELEASE_HISTORY.md` and `docs/archive/` are historical evidence. They may contain obsolete paths and missing legacy links. Never treat them as current instructions.

Check `AGENTS.md` before editing and preserve user data and unrelated changes. Do not claim an agent uses these documents merely because they exist; a separate live agent run is needed to verify that behavior.

## Windows component integrity

The release payload owns only the sound paths in the shipped sound manifest. Extractor and provisioning verify their raw SHA-256. Generated Enhance YAML is derived from its separately verified pinned upstream configuration. Runtime overlays are dependencies of a voice engine. Each environment is inventoried by its owner and package metadata is read within that environment. Per-attempt hash reuse uses file identity, while receipts establish expected content and component recipe compatibility. Provisioning reports installation integrity and tracks runtime verification separately.
