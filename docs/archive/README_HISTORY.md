## 0.3.440-rc45 — for every AI assistant, and button fixes

- The interface no longer reads as if Ember works only with ChatGPT. The MCP server is general, and all pages in English, Russian and Hebrew now speak about any AI assistant that supports MCP. ChatGPT is named only as an example.
- "Process an existing recording" and "Return to this version" are switched off when there is no recording or saved version. Before, a press did nothing.
- Searching YouTube with an empty box points at the box instead of showing a technical error.
- The language buttons in the menu fit when the menu scrolls.

## 0.3.440-rc44 — English interface and a second design round

- The interface is now in English, Russian and Hebrew. English is the first language when none was chosen; a saved choice is kept.
- "Continue in a new chat" was an unstyled page without the menu. It is now a normal page with two steps, and it is in the menu.
- Adding a sound effect to a project was refused, without a message, when its length was not a round tenth of a second. Any length is accepted now.
- The window for managing and deleting projects opened with empty buttons, and the window for editing an effect had no design. All windows share one style.
- On a phone, every tab is visible as a small button, scene cards slide sideways, and fields that cut their values take a full row.
- Scene subtitles, layer settings, publishing settings, voice filters and conversation tags are arranged in clear groups. Clip settings appear only when a clip is chosen, and a service shows only the action that applies.
- Clearer texts: no progress bar when progress is unknown, the ChatGPT page says at the top that an HTTPS address is needed, release notes are normal text, and a missing file no longer shows an internal ID.

Checked on a test copy by opening every page, tab and fold-out from the menu in the three languages at 390 and 1366 pixels, every window at 390, 820 and 1366, and by using the changed forms. Not checked: a real phone, and real speech, dubbing, image and video generation and publishing.

## 0.3.440-rc43 — projects live in AppData

- Projects, their media and connected accounts are now kept in `%LOCALAPPDATA%/EmberVideo/data`, outside the program folder. Updating, moving, reinstalling or deleting the program folder no longer takes them along, and a new installation in another folder shows the same projects.
- Setup copies existing data there, compares every copied file and keeps the original in `.tools/ember-video-before-appdata`. Files already in AppData are never replaced. If a file is open, space is short or the link cannot be made, nothing changes.
- The uninstaller shows the AppData location and deletes projects or settings there only when that choice is made. A link to any other folder is still left alone.

Checked with new tests for the copy and with the uninstaller code on throwaway installations for every choice.

## 0.3.440-rc42 — one language on every page

- Speech enhancement, avoided words and chat recovery opened in Hebrew whatever language was chosen. Every page now follows the saved language, with a test for each server-rendered page.
- Tasks and dubbing use the same fallback language as the rest when none was chosen.
- The first screen says when the MCP server is local only and that ChatGPT needs a public address.
- The fold-outs and links of the audio form start at one edge; on a phone the draft button no longer floats over the fields and the chosen file name is not clipped.

Checked by choosing the language once and clicking every menu link, in both languages, at desktop and phone width, in a separate copy.

## 0.3.440-rc41 — phone layout

- Every page fits a phone (390 and 360 px) without sideways scrolling, in Hebrew and Russian. The menu button sits in a solid top bar and no longer covers the page.
- The editor on a phone wraps its tool rows, keeps the preview small enough to reach the timeline and opens at the top of the page.
- The power card, headings, video steps, caption styles, format cards, job rows and shortcuts were rearranged for narrow screens; fold-out rows are tall enough for a finger.
- Fixed on every screen size: a slow answer could leave menu, tab and file-button labels in the other language, and a failed one showed raw text keys. The newest answer wins and a failed request is retried.

Checked in a separate copy with browser width emulation, not on a physical phone.

## 0.3.440-rc40 — interface redesign

- One side menu in every page, in Hebrew (right to left) and Russian. The control center opens on a short first screen: turn the system on, MCP server state, what is running and quick links; details are in separate tabs.
- The video editor fits one screen: media, preview, properties and timeline. "Show all / fill frame" decides whether a clip is cropped, and a new picture of another shape is shown whole.
- Scenes, format, timing, captions and production are steps. The caption preview uses the project's shape and the exported text proportions.
- Jobs are a paged table (10 per page) with state filters, name search and a details window. Filtering and counting happen on the server.
- Dubbing, image, video-from-image, music, media, sound effects, downloads, publishing, comments, help and about use the same layout, with less common options folded.

Checked in a separate copy: pages opened in Hebrew and Russian at 1366 px, a selection at 1920, 1024 and 390 px, and scene, format, caption, dubbing-source, publishing and job-table actions were clicked. The test suite has the same failures as RC39 and no new ones (`test_video_relay.py` cannot be collected in either). Not run: real synthesis, dubbing, image or video generation, publishing, and an installed build. The start buttons and the MCP connection were not operated against real services before publication. RC39 voice details, profiles, folder search and uninstall code is unchanged.

## 0.3.440-rc39 — voice repository, voice profiles, uninstall choices and faster setup

### Voices

- The voice library and `list_voices` show for each voice whether it is fine-tuned, made from a sample or built into the engine, the engine it belongs to, its language and gender. A voice with no engine chosen is marked, because it is then heard through the default engine.
- Voices can be downloaded from the repository on GitHub: `assets/voice-catalog.json` lists them and the packs are release files with size and SHA-256. The library has a download card, and MCP has `find_downloadable_voices` (free text) and `download_voice`. The catalog is empty until its first voice is added. `docs/VOICE_REPOSITORY.md` describes adding one.
- "Prepare for sharing" and `prepare_voice_for_sharing` create the ZIP and catalog row on the computer after the person confirms permission. Nothing is uploaded.
- Voice profiles (`voice_settings_profiles.py`, `manage_voice_profiles`) keep every setting that shapes a voice, including values inherited from the general settings, and fingerprints of the voice files. Applying one saves the previous settings as a profile. Profiles are private unless marked to travel with the voice.
- "Save voice to a file" writes the voice, training, settings and all profiles to one ZIP for another computer. If the voice exists there, only missing profiles are added.
- `seed` ("Fixed take number"): 0 keeps a new take every time; another number repeats the random choices for the same text.
- Personal voice settings can be selected in the control center like voices and engines. Settings already made in the installation are never replaced by automatic search; a deliberate selection backs up what it replaces.

### Setup and uninstall

- Uninstalling asks what to remove: only the program (default), everything, or a choice of voices, trainings, projects, settings and models with sizes. One confirmation defaults to No.
- RC38 wrote a truncated `UninstallString`, so uninstalling from Windows Settings could not start. Installing RC39 rewrites it.
- An installation without questions closed its window at the end, so a finished installation looked like a crash. The result now stays on screen; `--close` restores the old behaviour.
- Setup copies exact pinned packages from other Python 3.12 environments on the computer (`scripts/package_reuse.py`). Name and version must match and every file is checked against the wheel RECORD while it is copied; pip installs the rest. Other environments are only read. When setup runs as administrator, only Ember's own environments are used. RECORD shows that a package is intact, not where it came from.
- Verification hashes several files at once and reads package metadata once. pip's cache is the user's own, so it survives reinstallation. Core, shared audio, Russian stress, ESpeech, Qwen and enhancement setup took 475 s instead of 1074 s on one computer, on different drives and with warm file caches.

RC38 was installed on Windows 11 with CUDA: 22 minutes, exit code 0, programs only for voice. With folders selected elsewhere, six recordings (Hebrew, Russian and English; Chatterbox, CosyVoice 3, ESpeech and Qwen; five fine-tuned voices) completed and speech recognition returned every word. For RC39 the voice library, profiles and settings were operated in a browser against a separate copy. A fixed take number returned byte-identical recordings in Chatterbox, ESpeech and CosyVoice 3, and 0 returned a different one. The faster setup was run from the command line for those six stages; CosyVoice, dubbing, image, video and media-pack setup, focused repair and updates were not run with it. Not run: voice conversion, new training, dubbing, a real download from the repository, a real uninstall and AMD/Intel/CPU setup.

## 0.3.440-rc38 — own folders, smaller Chatterbox download and offline voice conversion

- `requirements-windows/snapshot-models.json` listed every weight in the Chatterbox repository, so setup downloaded and required about 9.6 GB of v2, English-only and alternative-decoder files that Ember never loads. The manifest now names only the files in use: the v3 multilingual checkpoint, voice encoder, both decoder formats, tokenizer, default conditionals and Cangjie table, plus the upstream README. Revision and SHA-256 pins are unchanged.
- `s3gen.safetensors` is now a required file because voice conversion reads it; speech reads `s3gen.pt`. An installation without it is reported as incomplete.
- Voice conversion loads that pinned folder directly. It previously called `from_pretrained`, which needs a `main` cache reference that the installer does not create, and so failed in the offline voice service.
- Extra files from earlier versions are left in place. Setup neither checks nor deletes them.

### Existing folders for voices, trainings and engines

- The control panel has a new card for the voices folder, the trainings folder, one folder with all engines, and a separate folder for any single engine. Selecting any folder, or searching the whole computer, finds voices, trainings and engines at any depth and starts using them; the person does not need to know the layout. The largest collection wins, and a second folder adds engines without replacing a fuller one. Each row shows the expected layout, generated from the same file lists that are checked, the folder in use and the files that are missing. The setting is `.tools/voice/library-paths.json`.
- `ember_video/library_paths.py` resolves every voice, training and engine path: the engine's own folder, then the common engines folder, then the installation. Selecting a folder only reads it. New voices and trainings are saved in the selected folders. Editing or hiding a voice in Ember updates its JSON there.
- The installer has "I already have the model files: install the engine programs only" on the voice models page (`-ModelFiles own`, `--model-files own`). It installs engine environments and source without voice, speech recognition or dubbing model files. Image and video models follow their own selection. The choice is kept for updates; repair always downloads.
- Setup now installs RUAccent's Russian stress data and program files at a pinned revision. The package fetched them on first use, which the offline voice service cannot do, so Russian speech could not start on a new installation. With programs-only setup the data comes from the selected engines folder.
- A trained voice without saved settings now uses the engine it was trained for. It previously defaulted to Chatterbox and was rejected.

### Uninstalling

- Ember is listed in Windows Settings > Installed apps, and the tray menu has "Uninstall Ember Video…". Both run `EmberTray.exe --uninstall`, which works from a temporary copy.
- It removes the program files setup recorded in `.tools/setup/installed-files.txt`, the Python environments, caches, shortcuts and the Windows entry. Voices, trainings, projects, connection settings and downloaded models stay unless ticked. Links are removed without entering them, and folders selected elsewhere are not touched.
- The installer accepts `--install-dir <folder> [--models <list|none>] [--own-files]` for an installation without questions.

Checked read-only against an existing library: 71 voices, 20 trainings and 10 of 11 engines were found, every voice reference resolved, and incomplete or unrelated folders were refused. The panel card was opened in a browser with saved selections. The native folder dialog, setup in either mode, and synthesis from selected folders were not run. Next: install RC38 with programs only, select the folders, then check one Hebrew voice and one trained Russian voice.

Source checkpoint on `rc12-copper`, base `d2f76b0cd9d99f76089a61edb7c54fbb0034c994`. File use was checked against the chatterbox-tts 0.1.7 source. Python syntax, JSON and delivery-index hashes were checked. No tests, synthesis, voice conversion or Windows installation were run for this source. Next: install RC38, confirm Chatterbox is reused or downloaded without the removed files, then check a Hebrew job and one voice conversion.

## 0.3.440-rc37 — Hebrew speech on Windows and CPU installs

Source evidence: owner-supplied report of 2026-12-23 from an AMD/CPU installation (RC35 in a folder named RC34), where Hebrew Chatterbox jobs failed and a local patch restored them. Each defect was confirmed in the RC36 source and in the published chatterbox-tts 0.1.7 and dicta-onnx 1.0.9 packages before the change.

- Install Dicta's tokenizer (`dicta-il/dictabert-large-char-menaked`, CC-BY-4.0, pinned revision and SHA-256) with the Hebrew pronunciation component and load it from disk. The offline voice service previously requested it from the Hub on first use. The component receipt now covers it, so an update adds the missing file. Hebrew jobs with missing vowelizer files are rejected before queueing.
- `ember_video/voice_chatterbox.py` loads the v3 checkpoint with chatterbox-tts 0.1.7, which has no `t3_model` option. It applies the behavior of upstream commit 3f35dfc: no alignment analyzer and repetition penalty 1.2. Speech, voice design and voice training all use this loader. A future package with native v3 support is used directly. The upstream trim of about 40 ms after the last speech token is not ported.
- Use CUDA graphs and half precision only on CUDA. CPU, AMD and Intel installs run full precision without graphs.
- Skip the Chinese segmenter, which downloaded its own model during loading despite offline mode. Only Hebrew, Russian and English are offered.
- Reference voices are copied into place so they inherit the folder's access rules; the previous move kept a private temporary-folder ACL. For reused reference voices, setup resets access on that file only. Folder permissions are unchanged.
- An unchanged music pack is not reinstalled because of the shared script edit.

Source checkpoint on `rc12-copper`, base `cd0a5b3d920c0eaf4324fa996982c0f85d5d0f4b`. Python syntax, JSON and delivery-index hashes were checked. No tests, synthesis, compilation, Windows acceptance or Actions were run. The reported successful synthesis used the local patch on that machine, not this source. Next: the owner builds RC37 with YakCompiler and publishes it, then updates the existing installation in place with Hebrew pronunciation and the Hebrew voices selected. Check a Hebrew job with the base voice and with a FLEURS voice, in `quality` and `fast` modes, as the normal Windows user. CUDA, Russian/English Chatterbox and voice training also need checking.

## 0.3.440-rc35 — Windows installer recovery and MCP voice catalog

- Owner incident: RC34 fresh install to `C:\Program Files\Ember video` failed at core pip provisioning with `No such file or directory: C:\Program`. The compute constraint is now passed as a percent-encoded file URI rather than a whitespace-split pip environment value.
- Pin Chatterbox and faster-whisper-small to explicit upstream revisions. The release manifest contains the actual SHA-256 values of 12 Chatterbox weight files and Whisper model.bin; Xet storage IDs are not content checksums. Other files are checked against revision-specific Git/LFS metadata and sizes. Correct existing downloads are retained; missing/damaged files alone are fetched and verified before a receipt is issued. Metadata failure never marks an unverified file healthy.
- Use the pinned local Chatterbox weights for Hebrew TTS and the pinned Whisper directory for the voice engine's transcription. Chatterbox availability no longer defaults to true for missing weights.
- MCP `list_voices` exposes voice IDs, language/gender, compatible and available model IDs, saved quality settings, reference status and fine-tuning/adapter status. Optional model filtering. Actual voice quality is not scored without listening/measurement. Use the explicit `voice_id` and `model` with `create_audio`.
- Existing RC33/34 same-directory update and repair reconciliation remains in place; prior selections and compatible resources are retained, failed selected models are retried. No driver replacement. The in-app updater requires a published RC35 installer and release manifest, not only a source commit.

Active branch: `rc12-copper`. Base: `cc9b32eda3a0fd20a841af6ca215f09f0fe3f2f3`. Source-only delivery. Owner builds with YakCompiler, then publishes the signed/verified installer and manifest via the existing release procedure. No tests, syntax checks, compilation, Actions or Windows acceptance run here. Next physical acceptance: upgrade the friend's RC34 installation in place, check Chatterbox and Whisper receipts, produce Hebrew audio and transcribe a sample; verify MCP voice selection and truthful availability. Also confirm a fresh install in a path with spaces. Keep RC34 OAuth and all unrelated components.

## 0.3.440-rc34 — MCP OAuth first-contact discovery

- Distinguish an unauthenticated MCP discovery request from a rejected credential. Return 401 with a Bearer challenge including the exact RFC 9728 metadata URL and `audio` scope, without `invalid_token` for a missing credential. Actual invalid credentials remain rejected; the existing SDK enforces bearer authorization, resource binding and scope.
- Serve both path-aware and root protected-resource metadata explicitly, using the configured canonical origin, with OAuth discovery, dynamic registration, PKCE, browser pairing and explicit local approval preserved.
- Record bounded connection stages in `.tools/ember-video/diagnostics/mcp-connections.jsonl` (or the configured data directory). Only route, method, status and credential presence are logged; no token, code, query or client data.

Active branch: `rc12-copper`; base RC33 `6c9cbaaafdd61c9bda2ef577cf30889ea7908735`. Owner supplied the analogous MellowCodex fix (missing bearer was reported as invalid_token); source inspection confirmed MCP Python SDK 1.30.0's RequireAuthMiddleware emits invalid_token for any unauthenticated user and does not advertise scope. YakIndex publishes both metadata locations and distinguishes missing from invalid credentials. YakRelay's native OAuth discovery requires an exact match of the selected resource URL, same-origin metadata, and S256 registration support. No live Ember failure trace was supplied, so this fixes the confirmed source behavior rather than proving the sole cause of the observed symptom.

Local use: start Ember MCP and use `http://127.0.0.1:8893/mcp` in YakRelay, leave the token/key field empty, and press Connect. The browser should display a pairing code; approve in Ember tray or manager, then the client exchanges the code automatically. If another public origin was previously configured, use its exact advertised URL or stop MCP and clear the public origin in the existing management UI before restarting for local use. Do not mix a public resource identity with a loopback URL. Public access still requires a reachable HTTPS endpoint; no tunnel or public exposure is created by this fix.

Windows and live client acceptance remain pending.

## 0.3.440-rc33 — standard OAuth and target-version reconciliation

- HTTP MCP/OAuth is the primary connection: browser pairing code, Windows tray notification, matching client/callback preview, explicit allow/deny, PKCE and automatic callback. Opening Ember starts the installed voice, MCP and management services. Image/animation generators remain opt-in.
- CPU, AMD, Intel and generic profiles share the CPU audio dependency recipe. Target package versions and file integrity can establish compatibility across recipe revisions; valid legacy core/audio/model components can be adopted with package/upstream evidence. Unknown content is reconciled, never trusted by version or directory presence alone.
- Setup records installed-release.json and per-attempt update-plan.json with previous/target versions and outcomes. It compares the current target directly, so skipped releases need no repeated installers. Existing selected/new/missing components are reconciled individually. The UI shows reused, updated, repaired or newly installed.

Source delivery only; Windows build, installation and live OAuth/client acceptance remain pending.

## 0.3.440-rc32 — updates and standard MCP

- Public RC discovery and manifest/installer downloads use GitHub release URLs independently of anonymous REST quotas; authenticated API fallback remains. Real rate limits carry a retry time. Release changes are displayed in Russian/Hebrew when the release supplies them.
- Standard MCP is installed with core. Connect YakRelay using command and args from .tools/services/mcp-client.json or the manager's MCP section. stdio needs no external IP, SSH sidecar or OAuth; the client starts the local audio backend and signed media gateway. HTTP retains OAuth.
- Repair includes Standard MCP with core and prerequisites. File-presence reminders distinguish missing files from content verified after confirmation. Optional private SSH bridge is labelled separately. Models, media, private relay settings and unrelated selections are preserved.

## 0.3.440-rc29 — installer integrity and recovery

Branch `rc12-copper`. RC29 is a source checkpoint. Build and Windows acceptance are owner-operated through YakCompiler.

- Owner evidence for RC28: 32m 25s, 26/28 selected components completed, 14 reused, 11 reported updated, one repaired, two failed. Voice Enhance and Sound Pack failed. ESpeech completed, CosyVoice repaired, all 14 reference voices reused. Exit 0, `installed_with_warnings` / `installed_with_omissions`, without application launch or installer crash. The upgraded destination retains its historical `E:\en\EmberVideo-0.3.440-rc19` name. Verification totals were cumulative (173,178 checks and 47,665,109,108 bytes).
- Enhance previously wrote a portable YAML over the pinned source YAML that Hugging Face metadata verified. RC29 verifies the preserved upstream YAML and all three required stage files against the pinned revision, derives the runtime YAML separately, and replaces invalid model files only after staged SHA-256 verification. A model failure occurs before the engine environment transaction. Existing matching weights are reused.
- The committed Digital Audio license is LF and its bytes match both checked-in indexes. The sound and delivery indexes agree on all 462 entries. The old installer did not expose the bytes of the mismatched installed license, so the specific RC28 transformation remains unconfirmed. RC29 pins checkout bytes with Git attributes; native extraction validates the managed sound payload before replacement, and provisioning lists all remaining SHA-256 mismatches. License files remain managed.
- Enhance and CosyVoice previously listed the ESpeech environment as their own. ESpeech now owns its venv checks. Runtime overlays still provide shared dependencies through explicit paths. Pip targets the engine interpreter and ignores inherited Python and pip destination overrides. OmegaConf pins remain engine-specific.
- Inventory caches hashes within an attempt and invalidates them when file identity changes. Compatibility uses component inputs and recognizes RC27/RC28 recipes when their files pass integrity verification. Per-component metrics and mismatch events go into the attempt summary. Read `provisioning.json` and the wizard `manifest.json` for the machine-readable result. Exit 0 still allows explicitly reported optional omissions.

Owner acceptance: build this commit with YakCompiler, select the same 28 components and upgrade the existing RC28 destination. Inspect the unified attempt log and both JSON results. Verify Enhance and Sound Pack, check ESpeech/CosyVoice and all 14 voices, then perform a second run to check reuse and run the engines to validate runtime behavior. Windows installation, VM performance and runtime acceptance are pending. RC28's HTTP 403 source and the original installed license digest require Windows evidence.

## 0.3.440-rc28 — installer reliability, 17 December 2026

Development branch: `rc12-copper`. Last verified published binary: `v0.3.440-rc27`.
RC28 is a source checkpoint. The owner builds with YakCompiler and verifies Windows/VM installation.

- The Tools page offers **Standard** and **Low Resource / VM** installation. The latter provisions the same selection and pinned versions, uses one worker for supported model downloads and build tools, and pauses between operations when available RAM is low. VM detection recommends the option. Setup remembers the selection; command-line use is `Setup.cmd -Resume -ResourceMode low`.
- Find each attempt in `.tools/setup/runs/YYYY-MM-DD_HH-MM-SS_ID/`. Open `summary.log` from the wizard. `manifest.json` records the attempt status, `provisioning.json` records component checkpoints, and `pip-detail.log` stores pip output with a rotating previous segment. Select **Save verbose pip diagnostics** or pass `-VerbosePip` for resolver detail. Native prerequisite logs stay with their attempt. Older root-level logs are preserved and are excluded from the summary.
- Retry against the same destination after the previous process ends. Existing component receipts are revalidated with SHA-256; completed stages are kept, partial downloads are resumed where validators permit, and a damaged wheel RECORD is logged and reconciled at the component boundary. The pinned ESpeech source package uses the short-path pip adapter and explicit local build tools.
- RC27 evidence includes WHEA 0x124 after storage delays, a subsequent oversized CSV field, and an independent legacy wheel-build failure. The storage root cause and the relationship between the reboot, the large log and the RECORD failure remain unconfirmed. I/O latency telemetry is unavailable in this installer. Disk checks cover known staging sizes and minimum free-space reserves; model servers and pip do not always expose total transient sizes.

תיאור המצבים בעברית:
- **התקנה רגילה (Standard)** — התקנה במהירות רגילה, עם שימוש מבוקר במשאבים. מומלצת לרוב המחשבים.
- **התקנה מבוקרת (Low Resource / VM)** — מפחיתה עומס על המעבד, הזיכרון והדיסק. עשויה להימשך יותר זמן ומומלצת למחשבים חלשים ולמכונות וירטואליות.

Owner acceptance: build the exact Git commit, verify a Standard install and a Low Resource VM retry at the same destination, then check component reuse, ESpeech/CosyVoice, cancellation/restart, and the current attempt's logs. Publish binaries only after owner's validation.

## RC27 — active Git development checkpoint

Active branch: `rc12-copper`. VERSION: `0.3.440-rc27`.
This checkpoint contains the RC26 installation fixes described below, plus the
installer target version shown on the first screen and every subsequent wizard
screen. The value comes from the embedded VERSION resource, never a hardcoded RC.

Delivery is Git only. Do not create ZIPs, upload chat artifacts, compile, install,
launch or publish a binary release. The owner builds with the existing YakCompiler
using https://github.com/MellowYAK/EmberVideo/tree/rc12-copper . Maintain this branch
and the repository handoff; do not create a replacement development branch.
The earlier uncommitted patch/file-delivery instructions below are superseded:
these changes belong to the RC27 Git source checkpoint. RC26 remains the latest
published binary. RC27 Windows build and acceptance remain pending. Source
validation: Python syntax, JSON/translation structure and diff checks only.

Next: owner builds this RC27 source, then supplies actual Windows acceptance logs.
Do not repeat source work or claim the RC27 installer has already been built.

### Prior implementation detail and evidence

## 0.3.440-rc27 — source patch, 2026-12-16

- Show actual integrity scan progress before provisioning; clear prerequisite counters.
- Try public GitHub access before optional credentials; distinguish rate limit and access failure.
- Consolidate installation diagnostics and retain native prerequisite logs in the main log.
- Use short isolated pip build paths for the evidenced WinError 206; exclude desktop.ini from audio hashes.

Base RC26: aba095846dafe13d40df463a42826aea62352f8a. Source patch only; not pushed,
built, released or installed. RC26 publication verified, installation ended 24/28
with four failures. All four FLEURS hashes passed. Read PROJECT_HANDOFF.md for
precise evidence, scope and next owner action. Older RC25/no-RC26-release statements
below are obsolete. Windows acceptance remains pending. Current owner instructions
require cloud source delivery without agent build, local access or GitHub push.

### Previous records

## Ember Video 0.3.440-rc26 | Stage 2 source | 2026-12-16

- Import local images, audio and video by picker or drop. Identify legacy duplicates, attach media to projects, and use library tracks and clips for transcription, scenes and dubbing.
- Reconcile components using receipts and content hashes. Preserve existing choices, isolate reference reconstruction, and record managed rollback and installation outcomes.
- Check for releases when the manager starts and every six hours while active. Verify staged installers before user-confirmed execution.

Current delivery is source in MellowYAK/EmberVideo on `rc12-copper`. RC25 remains the last reported release, RC22 the last reported VM installation. No RC26 EXE or release has been produced. The next task is the owner's Windows build. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) is the entry point. Older delivery instructions below are historical.

Build from a clean rc12-copper checkout using the command in PROJECT_HANDOFF.md. The owner decides when to install or publish.

### Historical notes

## RC26 stage 1 | 2026-12-16 | Source checkpoint

Ember Video 0.3.440-rc26, branch rc12-copper, base a89a414bf4f71b2cfd5cc4b3ed9d16af75ba7e1d. This cloud delivery supersedes the earlier build-first instruction. RC25 remains the last reported release. No push, Actions, Windows build, launch, installation or acceptance in this stage.

- Added content receipts for environments, model files, graphics, video and media, checks of wheel and Hugging Face metadata where available, an inventory of 464 bundled sound files, isolated FLEURS reconstruction, signed prerequisite reuse, rollback backups and structured outcomes.
- The management service schedules release discovery on startup and every six hours. Verified downloads can be recovered after restart. The owner confirms execution. Credentials remain external.
- Next task is stage 2. Start with legacy asset duplicate detection and studio integration, review Hebrew and Russian labels and outstanding RC26 requirements, then prepare the source commit. Windows build and release belong to stage 3. GitHub Actions remains prohibited until explicitly authorized.

See PROJECT_HANDOFF.md for scope, residual risks and operating details.

### Earlier checkpoint (historical)

## 0.3.440-rc26 | Cloud source checkpoint | 2026-12-16

- Added local file import into Images, Music and Clips, SHA-256 duplicate detection, file counts and per-file errors in the Hebrew and Russian UI.
- Enabled first dashboard check immediately, periodic discovery, release notes, byte progress and audit records. Manual installation still requires confirmation and a second digest check.
- Extended dependency logging, wizard selections, environment preservation, Hebrew ASR file reconciliation, FLEURS reconstruction and source/tray rollback.

See PROJECT_HANDOFF.md for the current build procedure, pending verification and limitations. Next step is Windows cloud compilation. RC25 remains published. Earlier entries below are historical.

## 0.3.440-rc25 — incremental GitHub updates (2026-12-16)
- Automatic check-on-dashboard with a six-hour interval; update installation always requires explicit owner confirmation. Private repository access uses the current owner's GitHub CLI login or EMBER_VIDEO_UPDATE_GITHUB_TOKEN provided outside the repository. No credentials embedded.
- Build creates mandatory release-manifest.json with release version, installer filename, SHA-256 and exact source commit. Publishing must attach the manifest and SHA256SUMS together with Windows installer, tray and source archive.
- Windows in-place extraction skips byte-identical source files, retains rollback backups for changed source, rejects archive targets traversing existing junctions, and preserves .tools/.venv/data/projects/media/user settings.
- The dashboard shows read-only component-inventory.json from the provisioning receipt, with installed, missing, update/reconcile and failed states. This inventory is advisory: presence alone is not equivalent to runtime compatibility. Optional model provisioning retains existing caches and does not assume unverified resources are complete.
- The VM reported installed RC22. Existing RC22 code already supports a GitHub manifest update, so once RC25 is published and authenticated access configured the user can check/stage/install from the existing UI; a one-time offline in-place upgrade remains the fallback. RC24 lacked release-manifest.json, so RC22 cannot discover RC24 through that path.
- No optional tests, dry runs, GitHub Actions or automatic app launch. Windows build and owner acceptance must be recorded separately.

## 0.3.440-rc22 — owner-triggered diagnostics and preserved in-place updates (2026-12-16)
- Version 0.3.440-rc22; a detailed connection report is requested from the dashboard only. The tray uses a lightweight service summary; an HTTP success does not mean an authenticated MCP tools/list completed. Gateway instance IDs detect possible routing to a different gateway instance, not definitive VM identity.
- Dashboard and tray show installed version, local trusted-manifest update availability, warnings, and owner-triggered download and install. No background downloads. Configure the trusted update directory by creating .tools/setup/update-source.json with JSON: {"directory":"D:\\SHARE"}. In that directory provide release-manifest.json with release version, installer filename, SHA-256 and channel rc. A SHA-256 stored beside an installer protects against accidental corruption only when the source directory is independently trusted; it is not a digital signature.
- The installer can be opened directly over an existing RC21 directory or passed --update-dir "C:\\path\\to\\existing\\EmberVideo". Its wizard obtains explicit owner approval, stops installation-owned services and preserves projects, user media, voices, models, tokens, .venv and .tools, reusing saved component/profile selections. Managed source files are backed up beneath .tools/setup/rollback-* and restored on installer failure where possible. It never starts the application automatically after setup.
- An MCP diagnostic reports auth_required unless an authenticated bearer session is available. An owner-configured process-only EMBER_VIDEO_DIAG_MCP_TOKEN enables an actual initialize, protocol negotiation and tools/list; neither tokens nor tool metadata are returned. A hashed local OAuth grant is not a recoverable client token.
- Local source-package-only builds, no VM inference or physical GPU validation. Runtime acceptance remains the owner's responsibility. When no local update directory is configured, Check for updates uses GitHub Releases and the current user GitHub CLI login (or EMBER_VIDEO_UPDATE_GITHUB_TOKEN environment variable). Private repositories require account access. A trusted manifest and SHA-256 are mandatory; a local source overrides GitHub.
- To compile the release without optional syntax checks, run scripts/build_windows_release.ps1 -OutputDirectory <folder> -SkipSyntaxValidation. This compiles C# and packages git archive HEAD. Do not run tests for the RC22 owner delivery.
## 0.3.440-rc18 — setup and MCP tunnel
Keep the Tools selection separate from the .tools directory in Windows PowerShell. Always include the MCP tunnel. Use a private configuration beside the installer or in the target directory, otherwise retain existing settings. No private keys are bundled. Remote connectivity requires a configured relay. VM verification pending.

## 0.3.440-rc17 — complete nested provisioning progress
RC16 follow-up before delivery: nested model provisioning invokes the same pip progress adapter; VM package-only CUDA provisioning includes the LTX package path but never claims real GPU compatibility. Dubbing files have a fixed seven-file readiness count. The owner will perform actual Windows and physical GPU acceptance.

## 0.3.440-rc16 — detailed progress and VM package testing
Separate category and work-item counts, known transfer counts/bytes, and per-pip-batch package installation completion. Resolver download counts are explicitly marked discovered until the plan closes; subprocesses without a known file total retain stage counts. The optional VM-only package test permits NVIDIA CUDA, AMD/Intel Vulkan/CPU or generic package provisioning without claiming physical GPU acceleration. Normal setup still auto-selects detected compatible hardware. No display driver or CUDA Toolkit installation. Reduced synchronous diagnostic write amplification. RC14 crash dump contains a WHEA device-driver error record naming STORPORT/stornvme and VMware Virtual NVMe Disk; storage stack is implicated, specific root cause unconfirmed. Windows and physical GPU acceptance remain pending.

# Windows 0.3.440-rc15 — hardware-safe modular installer
Nine bilingual Copper screens separate prerequisite tools, capabilities, individual voice and other model weights, starter music and sound effects, and public voice-reference languages. Compatible items are selected by default; existing compatible resources are retained. Required dependencies cannot be disabled when selected capabilities need them. Windows and Python provisioning reject incompatible compute profiles; a VM without accessible NVIDIA cannot select or download CUDA PyTorch. No display-driver or CUDA Toolkit installation is performed. Planned installation items, completed/remaining/failed counts and known download bytes replace ETA. Four original CC0 music loops are optional.
Public reference downloads use exact manifest SHA-256 for 8 English, 4 Russian and 2 Hebrew samples with reconstructable sources; they are not fine-tuned adapters. Other references requiring locally retained extraction evidence and any private trained voices are not distributed. The FLEURS row reconstruction and actual Windows/GPU installation remain unverified. No data or existing personal voices are removed.

# Windows 0.3.440-rc14 — classic installer with Copper artwork
The four-step RC11 wizard and dependency-selection/execution backend are restored. Copper visual resources, new bilingual explanations, component artwork previews, rotating installation slideshow and RC13 startup diagnostics are retained. No additional component installers, per-engine flags, Copper media generation or online source clone are required. Existing compatible dependencies and user data are preserved as in RC11. Windows runtime acceptance remains pending.

# Windows 0.3.440-rc13
Copper startup repair: Windows-native build, full embedded source, optional artwork fallback, early startup diagnostics and visible fatal-error dialog. The previous Mono-built online EXE is superseded. Start the new installer from an extracted local Windows folder. Startup log: `%LOCALAPPDATA%\EmberVideo\Logs\setup-startup.log` (fallback `%TEMP%\EmberVideo\Logs\setup-startup.log`). No automatic GPU drivers. Windows installation and runtime acceptance remain pending.

# Windows 0.3.440-rc12
Copper installer. See RC12-HANDOFF.md for packaging, capabilities and validation scope.

# Windows 0.3.440-rc9
Installer filenames and default installation folder derive from VERSION. Keep the distribution workspace fixed; bump VERSION for every new installer release. Private backups are not included.

# Windows 0.3.440-rc3
Pinned Vulkan runtime URL and publisher SHA-256; no release API dependency. See docs/WINDOWS_RELEASE_0440_RC3.md.

# Windows 0.3.440-rc2
New bilingual installer, hardware profiles and notification-area lifecycle. See docs/WINDOWS_RELEASE_0440_RC2.md.

# Windows release candidate 0.3.440-rc1
Use Setup.cmd for the full online Windows installation; see docs/WINDOWS_RELEASE_0440.md. Clean-machine installation not verified.

# Ember Video

A local audio and video production studio with a browser interface and a general MCP server for any AI assistant that supports MCP, for example ChatGPT. Create narration, manage voice profiles, edit scenes and captions, render videos, and connect publishing workflows. Ember Video is a standalone product; optional game integration uses HTTP APIs only.

## Repository and installation

Source repository: [MellowYAK/EmberVideo](https://github.com/MellowYAK/EmberVideo).

This repository contains application source, tests, interface translations and documentation. It does **not** include installed Python environments, downloaded model weights, personal voice recordings, projects, account credentials or the complete local media library. Asset licenses are retained beside bundled assets; no blanket license is asserted for third-party models or media.

### Windows automatic installer

Requires Windows 10/11 and internet access. Download/clone the repository, open PowerShell in its folder, then run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
# Or install and start the server:
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Start
```

The installer uses an available Python 3.12+ or installs Python 3.12 through Windows Package Manager (`winget`). If Python is missing and `winget` is unavailable, install Python 3.12 from python.org first. The execution-policy override applies only to this process. Administrator rights may be requested by the Python installer.

It creates `.venv`, installs `requirements.txt` (including audio decoding and the packaged FFmpeg executable), prepares local storage, and checks that all three server applications import successfully. Running it again preserves existing data, models, junctions and private connection settings. A failed dependency/import check returns a nonzero exit code.

### Linux automatic installer

Target platforms: Ubuntu 24.04+ / Debian with Python 3.12+, or Fedora with Python 3.12+. From a cloned/downloaded repository:

```bash
bash install.sh
# Or install and start:
bash install.sh --start
```

On apt-based systems this installs Python/venv, FFmpeg, libsndfile and OpenSSH. On Fedora it installs Python/pip, libsndfile and OpenSSH; the Python dependencies include a packaged FFmpeg binary. System installation uses `sudo` unless already root. Run as your normal user so the project environment and data remain yours.

For another distribution, provision Python 3.12+, its venv module, libsndfile and an SSH client through your distribution's package manager, then run:

```bash
EMBER_SKIP_SYSTEM_PACKAGES=1 bash install.sh
```

**Validation status:** clean Windows dependency installation and import checks are tested. Linux shell syntax, executable selection and detached-launch behavior are tested; a full Linux server/GPU run has not yet been verified. Optional engine installers/workers still include Windows-specific paths. The Linux core installer is not a claim that every GPU feature works on Linux.

### What is installed—and what requires separate setup

The automatic installer installs the **core studio, API gateway, service manager and media dependencies**. It does not download voice/image models or train voices. Configure inference engines using the linked engine documents before generating speech or images. The local reference manifest includes entries whose recordings are not distributed in Git.

On a fresh installation, voices and recordings live in `.tools/voice`; projects, media and accounts live in `%LOCALAPPDATA%/EmberVideo/data`, linked from `.tools/ember-video`. `.tools/services/runtime.json` sets the local gateway address. An installation whose `.tools/ember-video` already links elsewhere keeps that link.

Access for assistants on the internet, social accounts and SSH relay credentials require your own configuration. An unconfigured relay is skipped instead of starting a failing tunnel. The server binds to loopback; opening it in a local browser does not make it accessible from another device.

## Start, stop and inspect the server

Windows:

```powershell
.\start.ps1
.\start.ps1 -Action status
.\start.ps1 -Action restart
.\start.ps1 -Action stop
```

If PowerShell blocks local scripts, use `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1` with the same `-Action` argument.

Linux:

```bash
bash start.sh
bash start.sh status
bash start.sh restart
bash start.sh stop
```

After starting, open **http://127.0.0.1:8890/**. The service manager is at **http://127.0.0.1:8892/**. Services run in the background; closing the terminal does not stop them. Use the stop command when production is idle; active-job guards prevent destructive interruption. Startup is manual after reboot; no OS service/autostart entry is installed.

Default startup includes `voice_service`, `video_gateway`, `video_panel` and the configured `video_relay`. Image generation and image-to-video workers require explicit activation. Game services are never started.

To recheck installation without reinstalling packages:

```powershell
.venv\Scripts\python.exe scripts/bootstrap.py --check
```

On Linux use `.venv/bin/python scripts/bootstrap.py --check`. Service logs and PID receipts are under `.tools/services/`. If a port is occupied, stop the other instance before retrying; the manager only stops processes it owns. Installer messages use the Russian/Hebrew catalogs; set `EMBER_INSTALL_LANGUAGE=he` for Hebrew.

| Interface | Local address |
| --- | --- |
| Studio | http://127.0.0.1:8890/ |
| Service manager | http://127.0.0.1:8892/ |
| MCP/API gateway health | http://127.0.0.1:8893/health |

## Documentation

- [Current architecture and project ownership](docs/ARCHITECTURE.md)

- [Separation, runtime layout, validation and rollback](docs/SEPARATION.md)
- [Local voice engines](docs/LOCAL_VOICE.md)
- [CosyVoice setup](docs/COSYVOICE_LOCAL.md)
- [Voice training](docs/VOICE_TRAINING.md)
- [Image generation](docs/LOCAL_IMAGE_STUDIO.md)
- [Image-to-video](docs/IMAGE_VIDEO.md)
- [Earlier release history](docs/RELEASE_HISTORY.md)

## Development and validation

```powershell
.venv\Scripts\python.exe -m pytest tests -q
```

Some tests require optional inference/audio dependencies beyond the web environment. Tests isolate temporary state; do not point test configuration at production data. The last extraction validation has known pre-existing suite failures documented in [SEPARATION.md](docs/SEPARATION.md); a fully green suite is not claimed.

Keep `.tools/`, `.venv/`, databases, credentials and model/recording files out of commits. UI strings use matching Russian and Hebrew translation catalogs. See [AGENTS.md](AGENTS.md) for maintenance rules.

## Release 0.3.439 — 2026-11-07

Documentation follow-up: corrected internal monorepo/startup/deployment references, established current architecture ownership, and clearly archived obsolete game/voice instructions. Active relative documentation links were checked; no runtime behavior changed.

- Added idempotent Windows and Linux core installers, server start/stop scripts, platform-specific executable selection and detached launch options.
- Fresh installs default to loopback-only gateway configuration. Existing data and relay settings are preserved; unconfigured relays are skipped.
- Added missing audio/FFmpeg/download dependencies, isolated installer verification and bilingual setup messages.
- Validation: 19 focused installer/lifecycle/relay/catalog tests passed; PowerShell parsing and Bash syntax checks passed. Dependencies installed successfully into a clean Windows virtual environment; studio and voice-list HTTP checks both returned 200 without inference packages. Full Linux runtime and optional GPU engine installation remain unverified. No models, user media or credentials were changed.

## Release 0.3.437 — 2026-11-07

Added GitHub repository documentation, startup instructions and explicit installation limitations. Documentation links and tracked files were checked before publication. No runtime behavior changed in this documentation update.

Separated source, Python runtime, service manager, tests and shortcuts from the tabletop application. Existing projects, models and account credentials remain in place. Game integration uses the HTTP audio API only. No image or animation workers start by default. Validation and rollback details: `docs/SEPARATION.md`.

## Ember Video — feature and workflow reference

Ember Video is an independent local media studio in its own repository. The browser interface and the MCP server operate on the same saved projects and media. This inventory describes implemented capabilities, not a promise that every optional model or external account is installed on another computer.

### Start here

- Launch the Ember Video shortcut or service hub at `http://127.0.0.1:8892`. Start the four core Video services or select individual ones; the hub shows dependencies, status and connection diagnostics. Game services are excluded.
- Open the studio at `http://127.0.0.1:8890/`. Russian and Hebrew interfaces include RTL support. [Help](http://127.0.0.1:8890/help) provides task-oriented instructions; [About and versions](http://127.0.0.1:8890/about) displays the running release and expandable release notes.
- Local data/models are centralized on the configured media drive (this installation uses `E:/EmberVideo`). Source and application runtime: E:/EmberVideo/app. Voice and model runtimes remain under E:/EmberVideo. The launcher is not a portable installer. Keep the computer and required workers online during generation or publication.

### Implemented capabilities

| Area | Available capabilities and entry point |
| --- | --- |
| Projects and continuity | Saved IDs and revisions, scripts, scenes, media references, source ranges, exports and workspace handoff. Search existing projects and channel history before starting a duplicate. A new chat can read saved work and change a specific part. Studio home and project tools. |
| Voice studio | Installed engine/voice discovery, language and speed controls, script preparation, pronunciation/pause controls where supported, audio processing, audition, original/processed audio and download history. `/#studio`, `/#processing`; selected-engine RAM reuse, safe memory release and batched audio submission. |
| Recording enhancement | Local denoise/restoration, original/result comparison, adjustable strength, batch uploads, downloads, cancellation and chat attachment processing. `/enhance`. |
| Voice library and design | Uploaded references, saved voice profiles, categories, names and samples; voice design/mixing workflows where supported by the selected engine. Mixing weights do not guarantee a perceptual identity ratio. `/#library`, `/#clone`. |
| Voice training | Multi-file datasets, original transcripts, segmentation/review and correction, training jobs and trained adapters. Reference cloning and fine-tuning are distinct; inspect the job and selected model rather than assuming a long upload trains a model. Training controls in the voice workflow. |
| Scene editor | Project timeline and focused scene regions; shots, images, video, narration/music selection, text/image/cutout layers, timing, position, size and motion. Regions can share continuous footage rather than force a restart. `/scene-builder`. |
| Effects and graphics | 22 reusable templates with animated previews and bilingual category/search metadata: titles, zoom/bounce/spin/blur, neon/shake, smoke/sparks, flash/wipes, confetti and six original transparent stickers. Editable template parameters; same catalog/apply contract exposed to GPT. |
| Captions | Alignment and editable word/phrase/range/global styling, font/size/color/position, multiple caption effects and preview. Export creates a new video; saving edits does not overwrite an old MP4. `/#video`. |
| Translation and dubbing | Upload video or import YouTube/TikTok; automatic language/speaker detection, editable timed transcript/translation and speaker-to-voice assignment. Per-fragment RU/HE/EN/AR source detection with advisory language hints, local translation to RU/HE/EN, per-turn cached synthesis, original/duck/dub gain controls, selectable-subtitle-only MP4/SRT export. Revision history, asynchronous progress and chat create/read/edit/run/cancel tools. `/dubbing-studio`. |
| Text-to-image | Local Z-Image Turbo GGUF, prompt, seed, orientation/quality presets, durable job history, cancellation, PNG downloads, prompt reuse and handoff to image animation/project. `/text-image`; see `docs/LOCAL_IMAGE_STUDIO.md`. |
| Image-to-video | Installed local animation engine, source image/motion prompt, orientation and bounded segment length; continuation from the last frame and append to a saved project. `/image-video`. Each continuation is another generation job, not unlimited instantaneous video. |
| Media sourcing | File and supported URL imports, stock search, frame/contact-sheet review, source provenance, selected time ranges, playback speed and clip audio controls. Review notes distinguish observed, illustrative and corroborated material. `/#tools`. |
| Music | Upload, preview, category/genre/mood/tag filters, favorites, metadata edits and reversible archive. Project/scene/time-range music, source offsets, gain, fades, looping and ducking; music replacement reuses existing narration. `/#music`. |
| Sound effects | Searchable folders/tags, audition, phrase/time cues, offsets, gain/duration/loop controls and audio-only mixes. `/#sounds`. |
| Rendering | Native comic page-turn or dissolve transitions, adjustable duration; saved storyboards, scene-aware media/audio reuse, job history, export and download. Edits can preserve unaffected assets; an updated final export still requires rendering/composition. |
| Tracking | Live system tasks and per-project plans, completed/total units, stages, labels, event records and signed monitoring links. Percent is planned work completed, not an ETA. `/activity`. |
| Channels and history | Optional manual brand/channel assignment plus associations from confirmed publications; channel/platform/language/title/script history for duplicate-topic checks. Does not infer ownership from a title or enumerate every external upload automatically. |
| Publishing | Connected YouTube accounts, saved publication drafts and receipts; TikTok inbox upload with creator completion, or explicit on-demand TikTok publication through Buffer. Unknown outcomes block blind retries. No automatic YouTube-to-TikTok crossposting. `/#social`. |
| Comments | Shared cache of all connected YouTube channels, complete conversation threads, video context, unanswered filter, independent sync progress and guarded replies. `/social/inbox/page`. |
| AI assistants (MCP) | Tools to inspect capabilities, search assets/effects/projects, read/edit revisions, generate/monitor results, update music timelines, inspect channel history and publish when requested. The connector and UI share saved data; refreshing connector discovery may be needed after a tool update. `/#api`, `/#connections`. |
| Operations | Per-service start/stop, dependency-aware startup, GPU admission, persistent jobs, selected worker recovery, reverse-relay health checks, bilingual errors, signed media delivery and encrypted local publishing credentials. |

### Recommended workflow and limitations

1. Find or create a clearly named project, assign its channel if useful, and save the work plan. Return the project ID and monitoring link immediately when an AI assistant does the work.
2. Import and review source media; preserve source URLs, time ranges and descriptive notes. Correct training transcripts before voice training and audition narration before a long render.
3. Edit scene regions, layers, captions, music and effects. For a small change, read the current revision and patch only that section; retain existing audio/images/clips unless the request requires replacement.
4. Export and inspect the final video, then explicitly choose a destination account. Check the durable publication status before retrying. Accepted/uploaded is not necessarily publicly published.
5. To resume in a new chat, provide the project ID or searchable title/channel and ask it to read the saved project, assets, plan and prior results. Submitted server jobs may continue after a chat closes; steps never submitted do not start themselves.

Quality, language support, speed, accents and memory use depend on engine/hardware. Generated motion can drift across extensions. Editor previews are not a guarantee of final render quality. No automatic beat detection or arbitrary third-party GIF import is claimed. Source licenses remain asset-specific; downloaded media is not automatically unrestricted.

Local library snapshot on 2026-10-29: **477 music tracks**, including **104 newly imported Mixkit hip-hop/trap tracks** (187.1 minutes), and **543 sound effects**. All 104 new audio files decoded at 44.1 kHz stereo, had unique hashes and were visible through the existing library; actual GPT asset search was verified. These counts describe this installation, not assets bundled with the repository. Mixkit permits commercial online/social videos under its Stock Music Free License, with restrictions on standalone redistribution, games, broadcasts and Content ID. Original source/license evidence is retained locally. Not every track was auditioned in full.

### Documentation maintenance

Help content uses matching `ui.local_voice.docs_*` keys in RU/HE. The About page reads `VERSION` and the existing `app/guide_releases.json`, so future registered releases appear automatically. Older entries retain pre-separation history, including other components, for provenance only; they are not current operating instructions. Older untranslated entries are explicitly marked as Russian. The full README archive is linked for releases predating the structured journal. Update this capability inventory and Help when behavior changes, alongside the required release entry.

### Windows credential shell (0.3.439)
Windows credential readers/writers use PowerShell 7 when installed, otherwise the built-in Windows PowerShell executable. The same DPAPI protection and user scope are retained; no account reset or plaintext credential file is introduced.

## Windows repair (RC7)
Select the existing Ember installation folder or its parent if it contains only one recognized installation. The installer updates application code in place and keeps .tools, .venv, logs, and existing configuration. Select compatible components. Previous completion is not an inference test. Private SSH bridge configuration is optional and is not bundled. See docs/WINDOWS_RELEASE_0440_RC3.md.

## Temporary legacy relay testing
Local MCP is the default. An optional example in examples describes the temporary external relay. Configure a separate authorized SSH identity and verified host key; never distribute private credentials. Do not share one reverse port between installations.

RC19: durable Python installer logs, repeated runtime detection, and automatic repair after failed validation.
RC20: reconcile existing dependencies and model caches; retain public reference downloads; distinguish optional omissions from critical failures.
RC21: resumable HTTP downloads with range validation, retries and strict digest checks; damaged public references backed up before repair.

### RC23
FLEURS reference installation provisions SoundFile in the application virtual environment and performs hash-preserving normalization there.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.
