# Ember Video project rules
- This is the independent media project. Never import game application code or use its directory as a runtime dependency.
- Read README.md and release history before changing code. Preserve unrelated edits and user media.
- All user-facing text and model instructions use translation keys in app/locales/ru.json and matching he.json. Never hardcode UI text.
- Start only voice_service, video_gateway, video_panel and video_relay by default. Image generation and animation require explicit user requests.
- Use only the Codex internal browser (iab) for browser tasks.
- Keep credentials, runtime state, environments and models out of Git. Do not use paid media providers for tests.
- Update VERSION, README and validation documentation when releasing. Tests use synthetic isolated state.
- Preserve original uploads, models, account connections and verified backups.
- Before choosing a working directory or startup/deployment command, read docs/ARCHITECTURE.md. docs/archive/ and historical releases are evidence only, not current operating instructions.

- Permanent entry point: PROJECT_HANDOFF.md. Read PROGRESS.md, ROADMAP.md and CHANGELOG.md; update and push checkpoints throughout development. Owner prohibits optional tests, dry runs, GitHub Actions and automatic launch after delivery.

- When exact installation evidence is unavailable, independently confirmed source defects may be fixed without attributing them to unidentified failures; retain the evidence gap and preserve verified existing resources.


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
