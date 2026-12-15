# Independent product extraction — 2026-11-07

## Ownership
- Source and independent Git repository: `E:/EmberVideo/app`.
- Main Python: `E:/EmberVideo/app/.venv/Scripts/python.exe`.
- Existing synthesis environments/models: `E:/EmberVideo/voice`; additional model roots remain unchanged.
- Existing media, account credentials, projects and databases: `E:/EmberVideo/data`.
- Private host identity and service receipts: `.tools/services` inside this product, excluded from Git.
- Cutout runtime/model copied into `.tools/cutout`; no game Python dependency.
- Table source stays at `C:/xampp/htdocs/dnd`. Its only integration is its own HTTP client and speech queue consumer.

## Lifecycle
Run `.venv/Scripts/python.exe ember_video/manage.py start` or the updated Ember Video shortcut.
Default start/restart starts voice_service, video_gateway, video_panel and video_relay only.
Image generation and animation remain disabled unless explicitly requested.
Studio: http://127.0.0.1:8890/ ; manager: http://127.0.0.1:8892/ ; API gateway: http://127.0.0.1:8893/.
No game service is started by these commands. The game's audio bridge starts with the game, retries while the audio API is offline, and reconnects when it becomes available.
The optional explicit studio-to-campaign import uses the existing authenticated HTTP API, with a private configuration copy; no game module is imported.

## Reproduction
`requirements.txt` pins the web/control environment. Synthesis packages and models are separately recorded in `E:/EmberVideo/voice/installed-requirements.txt` and the engine documents. Heavy runtime files, personal recordings and secrets are intentionally outside Git. This extraction reuses the verified installed engines; it does not retrain or download models.

## Validation
- Live independent services: all four core services running; studio, manager and API responding.
- Game HTTP adapter retrieved all 83 existing voices after removal of the old source and data junctions.
- Internal browser: full Hebrew studio interface and existing voice choices loaded.
- Game integration/parser/service tests passed; offline-to-online adapter recovery covered.
- Focused standalone lifecycle/UI/catalog tests: 20 passed.
- Broad standalone suite initially: 516 passed, 11 failed, 1 skipped. Lifecycle test was updated to assert the requested four-service default and both explicit optional services. Remaining ten failures were reproduced against the pre-migration source: sound mixing, activity fixture ordering, comment response fixtures, storyboard timing and voice-speed profile fixture. They are existing issues, not a claim of a green full suite.
- No paid calls, production render, voice retraining, publishing or deletion of real media during validation.

## Backup and rollback
`E:/EmberVideoArchive/separation-20261107` contains SHA-256 source manifest (788 copied files), original source, retired exclusive files, pre-edit shared game files, original shortcuts, private service files, runtime configuration copies and SQLite online backups verified with integrity_check.
To roll back: stop the independent services using their manager (respect active-job guards); restore retired source and backed-up shared game files, restore the two old data junctions and old shortcuts, then start the old services. Never delete data/model target directories when removing a junction. Never restore an old media database over newer real work without a separate current backup.
Private backup/configuration files must not be committed or uploaded. The new repository is local; no new public remote was created.

## Final acceptance and source control
- Game Python checks: 25 passed. Browser-audio unit checks: 10 passed.
- Cold restart after removal of old source/junctions: all four core services responding; all 83 voices available.
- Game local health check returned HTTP 200 with the extracted code absent. Game and its bridge were then stopped, restoring the original stopped state.
- Separate local Git repository created. Game extraction commit `ef605ae6` was pushed to its existing origin by the required publisher.
- Publisher public-game health check failed because the game relay was stopped; direct local game health passed. No claim that the public game endpoint was validated. The media relay is a separate service.

- External media gateway verified HTTP 200 (`product=ember_video`) after restoring restrictive ACLs on the copied SSH identity. This preserves the existing ChatGPT connector URL and permissions; no new credential or access grant was created.
