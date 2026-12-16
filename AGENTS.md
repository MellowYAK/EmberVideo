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
