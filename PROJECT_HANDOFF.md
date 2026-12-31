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

### RC36 build correction — 2026-12-23

Owner YakCompiler reported CS0120 at `WindowsSetup.cs:30`: the instance-specific Repair destination guard had been inserted into the static startup-log helper. Move the guard into `ExtractAndInstall`, immediately before creating the destination; restore the startup-log helper. RC36 remains the same version because its first build failed. Windows compilation and runtime acceptance remain owner-operated.

## 0.3.440-rc36 — in-place Windows repair recovery

RC35 incident: the active installation was under `C:\EmberVideo\EmberVideo-0.3.440-rc34` (historical folder name). An update hit snapshot links reported as escaping the model cache and reference-voice backup PermissionError; a later focused repair incorrectly created a separate RC35 folder and had no pinned manifest. The exact Windows link targets and cause of the access denial remain unconfirmed.

- Prefer the existing desktop/Start Menu shortcut target; a parent directory resolves to its unique installed application. Multiple installed applications require an explicit folder. Repair refuses an empty or repair-only stub before writing; normal updates retain the application directory and saved selections. Existing installations are confirmed explicitly and their own services stopped before dependency repair. The actual current hardware is still checked; drivers are untouched.
- Include pinned model metadata in the isolated Repair payload and selected target support files. Normalize Windows link containment; classify stale/out-of-cache links as repair candidates, never mutate external targets or shared blobs. Stage pinned files and check size plus SHA-256/Git blob identity, then transactionally replace only the damaged leaf. Capture only authoritative pinned files; a previous failed attempt does not force a verified model or reference to be reinstalled.
- Check reference hashes without unnecessary rereads. Preserve damaged or unreadable installer-owned reference leaves by rename instead of opening them to make a backup; restore them on failure. If Windows denies rename or a parent is redirected, report the failure and retain the data. No global permission changes. A valid existing reference remains untouched.
- The historical installation folder name need not change. Do not delete either of the friend's existing directories automatically. The RC35 MCP voice catalog and OAuth behavior remain intact.

Source checkpoint on `rc12-copper`, base `ab0ce05160edcfbd586704d72bc03fa46d748b54`. Owner builds with YakCompiler and publishes via the existing release procedure. No tests, syntax checks, compilation, Windows acceptance, or Actions performed here. Next physical acceptance: run RC36 as administrator, confirm the existing RC34-named active directory, reconcile the selected components and verify Chatterbox, Whisper and reference voice results. Then synthesize Hebrew, transcribe audio, and check the MCP catalog. A focused Repair alone does not upgrade the entire application version; use normal in-place RC36 update for application code.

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

Source-only handoff. No tests, syntax checks, Windows build, installation, live connection or Actions were run. Owner acceptance: confirm a missing-token request returns 401 with resource_metadata and scope but no invalid_token; both discovery documents identify the exact origin/resource; invalid bearer remains 401 invalid_token; DCR, S256 authorize, browser consent, tray code preview/approval, redirect and token exchange complete; initialize and list tools with the issued token, reject an expired/denied request and confirm no secrets in the connection log. Compare the HTTP status sequence in the new log if Connect still stops before browser launch. Preserve existing configured origins and the RC33 installer improvements. Build via unchanged YakCompiler/Defender gates.

## 0.3.440-rc33 — standard OAuth and target-version reconciliation

- HTTP MCP/OAuth is the primary connection: browser pairing code, Windows tray notification, matching client/callback preview, explicit allow/deny, PKCE and automatic callback. Opening Ember starts the installed voice, MCP and management services. Image/animation generators remain opt-in.
- CPU, AMD, Intel and generic profiles share the CPU audio dependency recipe. Target package versions and file integrity can establish compatibility across recipe revisions; valid legacy core/audio/model components can be adopted with package/upstream evidence. Unknown content is reconciled, never trusted by version or directory presence alone.
- Setup records installed-release.json and per-attempt update-plan.json with previous/target versions and outcomes. It compares the current target directly, so skipped releases need no repeated installers. Existing selected/new/missing components are reconciled individually. The UI shows reused, updated, repaired or newly installed.

Active branch: rc12-copper; RC32 base d23795ea60d27f7fee2588063acc50693e9be7bf. Target source 0.3.440-rc33. This supersedes RC32's stdio-first presentation; the optional existing stdio entry point is compatibility only. There is no runtime dependency on YakIndex or any other application.

Owner evidence: supplied RC31→RC32 log shows 27/28 planned components reused, including music, sounds, all voice references and selected models. Only shared-audio was reconciled. Its prior recipe had profile amd and the target cpu, with identical recipe input digest and zero changed/missing files; this was an unnecessary compatibility miss. Shared audio means the voice Python/PyTorch environment, not the music/sound packs. Extraction copied 2,415,156 bytes and reused 72,314,538 bytes. Exit 0 proves installer completion, not a running server or inference acceptance.

OAuth reference: owner-authorized YakIndex source src/yakindex/oauth.py, client_metadata.py and VER/DIRECT_MCP_OAUTH.md were inspected. Ember adapts its independent HTTPS/loopback redirect policy, local pairing flow and bounded public metadata fetch while retaining Ember's existing MCP SDK, media tools, OAuth database and PKCE/token handling. Public clients can use DCR or HTTPS client metadata documents. Confidential DCR supports the SDK's basic/post secret methods. No support for every possible external identity provider or private_key_jwt is claimed.

At first connection, add the /mcp URL to an OAuth-capable client. The browser shows a 12-digit hexadecimal pairing code and client/callback. The Ember tray announces the request; open Approve MCP connection, paste the code, review the matching client/callback and allow or deny. The browser polls and returns to the registered callback; tokens are exchanged automatically. The management UI provides the same local-owner approval. Request expiry and one-time consumption remain enforced. No remote approval endpoint is exposed.

Exactly like YakIndex, cloud clients require an independently reachable HTTPS origin/reverse proxy preserving Host, forwarding to loopback port 8893. The installer does not create a public domain, certificate or reverse tunnel. Configure the origin in Ember's management UI while MCP is stopped, then start MCP; changing origin revokes prior OAuth records. Local clients can use loopback HTTP. Legacy private SSH forwarding is separate and hidden from normal service rows when unconfigured. Saving an origin is configuration, not proof of public reachability.

Installation identity lives in .tools/setup/installed-release.json, with target comparison in each attempt's update-plan.json and per-component content receipts. VERSION remains the shipped application version. A legacy installation without the new record falls back to existing VERSION/receipts. No sequence of intermediate installers is needed for current source/package reconciliation; explicit future data migrations would still need their own migration logic. Unsupported/unproven legacy resources use existing idempotent reconcilers, which retain valid downloads. A receipt or file-presence label is not an inference test.

Official references: https://developers.openai.com/plugins/build/auth and https://developers.openai.com/plugins/build/app-quickstart . Source-reference mechanism: https://github.com/MellowYAK/YakIndex/blob/main/VER/DIRECT_MCP_OAUTH.md .

Source only. No tests, syntax checks, builds, local-PC access, deployment, application launch or Actions were run. The owner builds with the unchanged YakCompiler builder and Defender gates. Required acceptance: Windows compilation, same-version and skipped-version updates, legacy adoption, CPU/AMD reuse, repair selection, real OAuth/tray handshake, expired/denied/parallel requests, and the owner's actual public HTTPS route. Do not report any of those as passed.

## 0.3.440-rc32 — updates and standard MCP

- Public RC discovery and manifest/installer downloads use GitHub release URLs independently of anonymous REST quotas; authenticated API fallback remains. Real rate limits carry a retry time. Release changes are displayed in Russian/Hebrew when the release supplies them.
- Standard MCP is installed with core. Connect YakRelay using command and args from .tools/services/mcp-client.json or the manager's MCP section. stdio needs no external IP, SSH sidecar or OAuth; the client starts the local audio backend and signed media gateway. HTTP retains OAuth.
- Repair includes Standard MCP with core and prerequisites. File-presence reminders distinguish missing files from content verified after confirmation. Optional private SSH bridge is labelled separately. Models, media, private relay settings and unrelated selections are preserved.

Active branch: rc12-copper. Base source: 40f4f221f0158f081dc2f23582f982e055977a1f (RC31). Main remains historical RC8. This checkpoint is RC32 source only. The owner builds with YakCompiler; no binary release, installation or successful live MCP connection is claimed.

Owner path: build this source, run the RC32 installer against the exact current installation, choose Repair then Standard MCP if completing only the connection. This includes the application/core dependencies and writes installation-specific settings without installing inference models unnecessarily. In YakRelay select stdio and copy command and args from the generated JSON or manager. The client launches MCP and the local media services; no public address is required. Existing remote HTTP integrations remain available separately. On RC31 with a broken updater, the first upgrade to RC32 requires the owner-built installer.

The supplied diagnostics show the local voice service and gateway stopped, the private relay unconfigured, and no authorized HTTP client. They do not prove that MCP packages were absent. RC32 gives stdio an independent entry point and startup path; the SSH relay's absence no longer describes standard MCP as missing. File presence is not a runtime test.

Public release discovery uses releases.atom (including RCs), exact-tag release-manifest.json and fixed installer filenames. Size and SHA-256 remain mandatory before execution. The private API fallback and user confirmation remain. Exact-tag release-notes.json supplies translated highlights with manifest/body fallback. An API rate-limit message is not evidence of the owner's recent GitHub activity; quotas may be shared by the network exit. Public network blocking can still prevent discovery.

Next owner action: compile the exact source with the unchanged trusted builder and existing Defender gates, publish all mandatory assets with the source tag, then exercise updates, selected Repair and YakRelay initialization/tools on Windows. No tests, syntax checks, builds, local access, launch, deployment or Actions were performed for RC32. Source delivery does not establish Windows acceptance.

## 0.3.440-rc31 — selective Repair

Branch rc12-copper. RC30 source HEAD was 9b87c9efbd234ab7efd179f4a39afc4ca85ac9bf. The supplied log confirms RC28 → RC30 under the historical rc19 directory with 27/28 completed and exit 0 with warnings. It contains no build SHA. RC31 is source only. Read VALIDATION.md before a Windows build.

Choose Standard (default), Low Resource or Repair on the first page. For Repair select the exact existing directory, including a partial install, or a parent for a new versioned directory. Skip pages freely or use Select everything and deselect items. On an empty computer a standalone selection provisions only its dependencies. Select core to deploy the application. A repair attempt has its own provisioning.json, compute and inventory records. Preserve normal options and online-install.json. Check failure_stages and the current run directory before interpreting older warnings.

WindowsSetup.cs selects embedded helpers and support files. Setup.ps1 gates prerequisites. online_setup.py uses the same component actions with --focused, separate metadata and an explicit core switch. component_state.py handles receipt comparison, large-file reuse and rollback. When adding an item update the wizard catalog, its row, Required/SupportFile dependencies, Python options and corresponding action/receipt. Training uses the existing engine capability. Next step is Windows acceptance on fresh, interrupted, RC28 and RC30 warning targets.

## 0.3.440-rc30 — Defender release validation

The owner reported that Microsoft Defender blocked and removed the published RC29 installer during download. Detection was `Trojan:Win32/Wacatac.B!ml` (2147735505) with `DidThreatExecute=False`. The observed classification applies to the downloaded RC29 binary. Whether the classification was accurate and what triggered it remain undetermined. Microsoft references: [detection](https://www.microsoft.com/en-us/wdsi/threats/malware-encyclopedia-description?name=Trojan%3AWin32%2FWacatac.B%21ml&threatid=2147735505) and [file analysis](https://www.microsoft.com/en-us/wdsi/filesubmission).

RC30 requires active Defender and current definitions for release builds. It scans the exact setup EXE, source ZIP, tray EXE and launcher, rechecks their SHA-256 values, and writes the updater manifest and checksums after every artifact passes. The manifest records Defender engine, platform, signature version and scan time. A build with detections, scanner errors or changed artifacts must not be published. Leave the RC29 block in place and compare the original YakCompiler output with the published RC29 SHA-256 when investigating that file.

Owner acceptance: review and update YakCompiler's trusted builder digest if its profile requires it. Build RC30 into a new output directory with Defender active, review each scan result, then verify the actual download on Windows before wider distribution. The RC30 source checkpoint does not establish a Windows scan result or a Microsoft determination about RC29.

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

## Current checkpoint: RC27 source update — 2026-12-16

This section supersedes stale release/build instructions below. Active upstream
branch: `rc12-copper`. Base: `aba095846dafe13d40df463a42826aea62352f8a`
(tag `v0.3.440-rc26`). This delivery is an uncommitted cloud source patch for
`0.3.440-rc27`; it has not been pushed, built, published or installed.
RC26 is the latest verified published binary, not RC25. Public release metadata
and manifest confirm installer size 66,253,824 bytes and SHA-256
`2d4ab2849794687b2c549c682203332cff1d01e697b6b765319c6469cb4787f6`.

Owner's RC26 log ends with `installed_with_omissions`: 24/28 components completed,
4 failed. ESpeech failed building transformers-stream-generator with WinError
206 (temporary build path too long); CosyVoice and Enhance were blocked by that
dependency. Sound pack failed because desktop.ini was treated as audio payload.
All four FLEURS samples were reconstructed and matched their original hashes.
This is installation evidence, not full studio/GPU/runtime acceptance. Existing
packages, environments and downloads were reused; the outcome label `updated`
also includes reconciliation and does not mean everything was reinstalled.

RC27 source changes: visible scan phase/component/file/byte progress and chunked
cancellable hashing; public-first GitHub requests with credential fallback and
separate rate-limit/access errors; translated neutral access labels; consolidation
of installation-owned diagnostics in installer-live.log; short isolated pip build
directories; removal of two OS metadata files from the sound integrity manifest.
Media and reference hashes remain strict. Native prerequisite logs are retained.

Next action: owner applies this patch to the exact RC26 source, reviews and commits
it on the active branch, then explicitly requests/runs their Windows build via
YakCompiler. Build script is unchanged. No agent local access, build, installation,
launch, tests, GitHub Actions or publication is authorized by this delivery.
Static Python syntax and JSON/TSV checks are the only new validation. Windows C#,
PowerShell, actual public updater, short-path wheel build and recovery require
owner acceptance. API/network errors must not be described as proven private-repo
requirements. Persistent model integrity scans remain potentially expensive.

The consolidated log includes native setup stdout/stderr, file/rollback decisions,
root setup *.log files, selected setup receipts and inventories, dependency-backup
journals, setup-startup.log and setup-launcher.log, with existing secret redaction.
It does not recursively ingest personal configuration, media, models or arbitrary
system logs. Logs written only outside these installation-owned locations by an
external tool, crashes/power loss before consolidation, and a launcher exit line
written after the GUI exits are outside that snapshot. Collection failures are
explicitly recorded. The button opens this one consolidated installer-live.log.

The owner's current cloud/file-delivery/no-push instructions override older
connector, direct-write and no-chat-package instructions below. Preserve i18n,
existing data, selections, update validation, rollback and the YakCompiler contract.

### Earlier checkpoint and standing architectural context

## YakCompiler | Owner-operated Windows builds

Build entry point is D:\YAKCOMPILER\Start.cmd on the owner's Windows PC. Paste the repository, branch or full commit URL. The bare repository URL selects rc12-copper. The operator builds locally and may publish the verified files to a GitHub prerelease with a separate confirmation. No agent launch, Actions or automatic publication. A ready source is not a tested Windows release. RC25 is still the last reported release.

### Contract for each future source update

Keep YAKCOMPILER.json at the root. Set ready to false during incomplete development. At handoff synchronize version with VERSION, set notes to plain release highlights and ready to true. Keep schema 1, profile ember-video-windows-x64 and channel rc. Never include shell commands, tokens, paths, URLs or publication permissions in this file. Update delivery-files.json last, hashing committed bytes of all tracked files except the index. Commit to rc12-copper and give the owner a link to the exact commit and this handoff. The owner runs YakCompiler without MCP.

The local profile invokes scripts/build_windows_release.ps1 with -OutputDirectory and -SkipSyntaxValidation. Changing that builder requires review and updating its trusted digest in YakCompiler. It produces the existing setup, tray, launch CMD, embedded source archive, SHA256SUMS.txt and release-manifest.json. Preserve their names and rc channel. Publication targets the built SHA, without modifying source code. Record actual release evidence after owner confirmation.

## Ember Video 0.3.440-rc26 | Stage 2 source | 2026-12-16

- Import local images, audio and video by picker or drop. Identify legacy duplicates, attach media to projects, and use library tracks and clips for transcription, scenes and dubbing.
- Reconcile components using receipts and content hashes. Preserve existing choices, isolate reference reconstruction, and record managed rollback and installation outcomes.
- Check for releases when the manager starts and every six hours while active. Verify staged installers before user-confirmed execution.

Current delivery is source in MellowYAK/EmberVideo on `rc12-copper`. RC25 remains the last reported release, RC22 the last reported VM installation. No RC26 EXE or release has been produced. The next task is the owner's Windows build. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) is the entry point. Older delivery instructions below are historical.

### Resume here

Read this section first. It supersedes the older build-first and archive-only checkpoints below. Retrieve the current branch tip and VERSION. The Git commit containing this section combines the previous cloud-only stage 1 work and stage 2 on top of `a89a414bf4f71b2cfd5cc4b3ed9d16af75ba7e1d`. The first two RC26 commits remain in history. Continue from this source, without reapplying any earlier patches.

### Stage 3 | Owner builds on Windows

The owner will build from the GitHub source. Keep the existing full installer and incremental provisioning. No separate binary delta package was requested. No GitHub Actions, remote access to the owner's computer, testing, application launch, release or installation by an agent without updated instructions. For subsequent changes work directly on the active Git branch and transfer only changed files. Do not produce additional source downloads in chat.

From the repository root in a clean Windows x64 checkout with Git, Python 3.12 and .NET Framework 4.x csc with Windows Forms, the owner's build command is

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_windows_release.ps1 -OutputDirectory ..\EmberVideo-rc26-build -SkipSyntaxValidation
```

Use a new output directory outside the checkout. The build embeds the source payload and produces EmberVideo-Setup-0.3.440-rc26.exe, EmberTray.exe, the diagnostic CMD, source payload, release-manifest.json and SHA256SUMS.txt. Verify the size and SHA-256 of each generated artifact, and match the manifest to VERSION, installer name and Git HEAD before publishing. A downloaded GitHub source snapshot without .git uses delivery-files.json instead. Recompute that index from tracked source files excluding the index itself whenever source changes. Prefer a Git checkout for source commit provenance.

### Implementation map

- Setup.ps1 and scripts/WindowsSetup.cs handle signed prerequisite caching, explicit selection precedence, sanitized logging, source rollback and tray replacement. scripts/component_state.py and scripts/online_setup.py maintain content receipts and managed backups. The 464 sound payloads are listed in requirements-windows/sounds.json. Reference voice reconstruction uses a separate Python environment and must match the original manifest hash.
- ember_video/panel.py and release_updates.py schedule checks independently of browser refresh. Staging retries transient downloads, compares the GitHub digest when present and verifies the file again before launch. Private credentials stay in the owner environment or GitHub CLI. Automatic discovery does not authorize installation.
- POST /media/local accepts multipart field file. GET /media/local lists imported tracks and clips. Images use /media/assets. local_library.py caches SHA-256 by file metadata and matches active originals or canonical outputs. No legacy catalog rewrite. Music and clip identifiers are valid transcription sources. Project attachment accepts music. Dubbing accepts existing clips. The scene builder imports local images and clips. Both language catalogs have been updated.
- Limits are 20 MiB for images and 100 MiB for audio or video, up to 30 minutes of audio or 10 minutes of video. Unsupported inputs are reported individually. Re-encoded video uses imageio-ffmpeg. Source files remain untouched. An uploaded file can finish processing after its client disconnects.

### Evidence still required

Cloud source checks cover Python compilation, JavaScript compilation without execution, locale data and Git content integrity. C#, PowerShell, Windows installation, playback and real FLEURS outputs remain unverified. Hash equality detects identical bytes and supported normalized outputs, not arbitrary perceptual matches. Third-party caches without vendor hashes may require reconciliation. Automatic rollback covers handled changes to managed resources and source files. It cannot undo system-wide prerequisite changes, hard termination or every external installer action. Review disk capacity before retaining large environment backups. Record build and acceptance results separately. Never describe unverified deployment as accepted.

# Ember Video — permanent project handoff
Checkpoint: 2026-12-16. Start here in every new conversation.

## Project and actual state
Standalone local audio/video production studio with browser UI, HTTP API and authenticated MCP gateway. Narration, voice profiles/training, dubbing/transcription, scenes/captions, media rendering, image/video engines and publishing integrations. Ember Table is separate; optional integration is HTTP only.
- Repository: https://github.com/MellowYAK/EmberVideo ; active development branch: rc12-copper (not default main).
- Release checkout: D:/EmberVideo-Release-0.3.440-rc18/FILES/release-git. Maintained runtime checkout per architecture: E:/EmberVideo/app; voice/data junction targets E:/EmberVideo/voice and E:/EmberVideo/data. Fresh installations use .venv and .tools. Latest owner installation log used E:/en/EmberVideo-0.3.440-rc19; do not assume that folder name equals installed version.
- Development VERSION: 0.3.440-rc26. Last published Windows release: 0.3.440-rc25. Owner VM installation remains RC22 (reported). Release: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc25 .
- RC25 installer delivered to D:/SHARE/EmberVideo-RC25-FINAL/EmberVideo-Setup-0.3.440-rc25.exe. Build output D:/EmberVideo-Release-0.3.440-rc25/FILES. Owner VM confirmed RC22 installation; RC25 installation and runtime acceptance pending. Last observed RC22 install reported exit 0 with optional failures.
- RC25 installer SHA256: c62b0b7b4f92da957cb5e8b4dcefcf723a5b28b9d751239cdb46c703bdf0f1a3.

## Architecture and interfaces
Python 3.12+, local web services, HTML/CSS/JS, FFmpeg, optional inference environments, Windows native C# Copper installer/tray and PowerShell provisioning; Linux core shell installer. See [architecture](docs/ARCHITECTURE.md).
- ember_video/: gateway.py, panel.py, manage.py, voice_server.py, relay.py; voice_* adapters, dubbing*, scene*, media*, transcription.py, image_video*, text_image*, social.py, youtube.py, tiktok.py, buffer_social.py. connection_diagnostics.py and release_updates.py implement RC22 diagnostics and updater.
- scripts/: WindowsSetup.cs, EmberTray.cs, build_windows_release.ps1, setup_media_packs.py, bootstrap.py; root Setup.ps1, install.ps1/install.sh, start.ps1/start.sh.
- app/locales/{ru,he}.json: matching translation keys; no hardcoded UI strings.
- assets/local_voices/: manifest and source/license evidence; tests/ isolated tests (not authorized to run in current workflow).
- Studio 127.0.0.1:8890; manager 8892; gateway health 8893/health. MCP via authenticated gateway/optional HTTPS relay; discover current tool schemas from authorized connector or gateway source, never invent names. Default services voice_service, video_gateway, video_panel, configured video_relay; image/animation opt-in.
- Development tools: GitHub connector for repository reads/writes, MellowCodex authorized Windows command/file tools, Ember Video MCP for production operations. Rediscover current tools each session; do not assume prior connection failures persist. CLI: git, gh, PowerShell, Python; lifecycle commands documented in README (owner execution only unless explicitly authorized).

## Build and delivery
Commit source on active branch, bump VERSION for new binary releases, update README/VALIDATION and memory files, push. From release checkout use scripts/build_windows_release.ps1 -OutputDirectory <versioned output> -SkipSyntaxValidation. Copy installer, source ZIP, launcher, tray and SHA256SUMS to versioned D:/SHARE folder; generate release-manifest.json with version/channel/filename/sha256/git_commit; publish prerelease via gh release create targeting exact source commit. Do not overwrite locked installers; use versioned folder and pointer. RC22 updater supports trusted local manifest or authenticated GitHub Releases, verifies hash, preserves data and managed-source rollback. Credentials remain external. No automatic GPU drivers or CUDA toolkit; respect hardware profile and CPU fallback.

## Permanent protocol
1. Read this file, PROGRESS, ROADMAP, CHANGELOG, AGENTS, architecture and relevant source before changes. Check actual branch, HEAD, VERSION, working tree and release/installation evidence; distinguish source, build, publication and installed acceptance.
2. Select first unfinished approved requirement. Preserve completed work, unrelated changes, user media, junctions, settings and accounts. Rediscover authorized tools; use alternative authorized routes when needed. Continue implementation, not status-only replies, until completion or genuine blocker.
3. Commit actual source and update documentation at each feature, milestone, version, requirement, research finding, architecture decision, significant issue, build/deployment or changed next task. Push checkpoints to Git. Record exact next task, source paths, commit references, blockers and acceptance status. Documentation supports implementation, never substitutes for it.
4. Owner constraints: no optional tests, dry runs, GitHub Actions or automatic software/installer launch after delivery; no test-driven detours. Owner performs runtime acceptance. Do not silently change these constraints. Never store passwords, tokens, private keys, personal recordings, model weights or runtime state in Git.
5. New ideas enter ROADMAP as approved or proposed, with dependencies and completion criteria. Never mark planned or unverified behavior as completed. Historical docs are provenance, not current instructions.

## Next unfinished task
Follow the owner build instructions above. Record actual build evidence and wait for explicit publication authorization.

## Documentation
[Progress](PROGRESS.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Rules](AGENTS.md) · [README](README.md) · [Validation](VALIDATION.md) · [Architecture](docs/ARCHITECTURE.md) · [Historical releases](docs/RELEASE_HISTORY.md) · [Separation](docs/SEPARATION.md) · [Voice](docs/LOCAL_VOICE.md) · [Training](docs/VOICE_TRAINING.md) · [Image](docs/LOCAL_IMAGE_STUDIO.md) · [Video](docs/IMAGE_VIDEO.md) · [Hardware acceptance](docs/WINDOWS_HARDWARE_ACCEPTANCE.md).


## Historical release records

## RC24 development checkpoint — 2026-12-16
RC24 source checkpoint: be53bb5d9da58575a707b0430c7e5142f321ccc6. Public reference repair now stages and hash-verifies replacement before atomically replacing the existing file, preserving a full-hash backup. Independently verified by source inspection, not attributed to RC22 failures. RC22 log search timed out; older RC19 logs are not equivalent. No runtime tests or launch. Next: owner installation/acceptance of RC24 on maintained runtime when authorized; RC22 evidence recovery is tracked separately.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.


## RC24 published delivery — 2026-12-16
Version 0.3.440-rc24 was built successfully from commit `8b2d6bdf9ff2a8b0cad4f09e3bb7ea5623db8230` with `-SkipSyntaxValidation` (no optional tests). Windows installer, source ZIP, tray executable, launcher and SHA256SUMS published as GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc24 . The same deliverables were copied to `D:/SHARE/EmberVideo-RC24-FINAL/` along with `release-manifest.json`, and `D:/SHARE/EMBER-VIDEO-RC24-LATEST-LOCATION.txt` points to the EXE. Installer SHA256: `cd2053afca7e588e6a33656d4bcbdb32a7192bed00189774f74b4037bd1283ac`. Actual installation into maintained runtime `E:/EmberVideo/app` has **not** been run. The no-launch constraint does not prohibit installation; owner now prefers GitHub-based updates instead of routine direct deployment. RC22 other optional failures remain unresolved, tracked independently; exact log was not recovered. Next: owner installation and runtime acceptance when authorized, or independent approved roadmap tasks. Never claim installation acceptance based on file delivery.


## RC25 source checkpoint — 2026-12-16
- Active development branch: `rc12-copper`; VERSION `0.3.440-rc25`. Source implementation committed to GitHub. Source code and an owner-accepted Windows release remain different states.
- Fixed build pipeline to produce `release-manifest.json` with version, installer filename, SHA-256, source commit. Publisher must attach manifest and checksums to release. RC24 omitted its manifest asset and is not discoverable by the RC22 GitHub updater.
- Implemented six-hour dashboard-driven asynchronous GitHub version discovery; downloads and installer execution remain owner-confirmed. GitHub private access uses external environment/gh credential, never bundled secrets.
- Windows installer now skips byte-identical files, protects junction ancestors during extraction, retains source rollback and existing options/selection receipts. Python optional provisioning writes read-only candidate component inventory (installed/missing/update/failed), preserves previous downloads and model caches. The UI renders the inventory with localized Hebrew/Russian text.
- RC25 Windows build and GitHub publication have completed. Exact next unfinished task: user-authorized in-place updater acceptance from the RC22 VM, followed by evidence-grounded fixes for any component compatibility issues. No forced fresh VM installation.  Do not run optional tests, dry runs, Actions or application after build.
- Known limitation: inventory statuses are based on files and receipts, not verified dependency-runtime compatibility; component reconciliation still invokes existing optional installers for compatibility. RC22 unidentified optional failures remain separately unresolved, not attributed to RC25.

## RC25 approved priority — incremental GitHub updates (2026-12-16)
Owner VM screenshot confirms installed 0.3.440-rc22 and local-only update UI reporting no configured source. RC24 is published, not confirmed installed. Existing release_updates.py on active branch already supports GitHub Releases with optional external authentication and SHA256 verification; online_setup.py already has inventory, receipts, missing pins and reuse logic. RC24 published asset list did not include release-manifest.json, although it was created locally; updater requires this asset. Do not assume RC22 can bootstrap itself from GitHub: inspect its tagged updater and UI. No clean reinstall or deletion of existing VM data is requested.
Exact next task: implement RC25 end-to-end incremental updater, first inspect RC22/RC24 installer and update flow, then fix release build/publication to always include manifest, correct GitHub default and localized UI, provide one-time in-place bootstrap for RC22 if necessary, automatic periodic version checks (owner confirms installation), secure private-repo access without embedded secrets, preserve prior selections and reconcile all existing components including Python, browsers, animation, graphics, audio, music, effects, English/Russian/Hebrew voices and model caches. Retry missing/failed items only; update incompatible or changed items only; inventory screen with installed/missing/update/failed status. Preserve user projects, settings, data, junctions and rollback. Compare release inventories without reinstalling VM. Publish RC25 with installer, manifest and checksums, no optional tests/dry runs/Actions/application launch. Cloud-first GitHub workflow; no routine direct deployment to owner PC. Owner updates from UI. Acceptance pending until owner verifies actual update. Model weights are downloaded, not bundled; preserve existing bundled voice/media assets and download manifests. No automatic installation without owner confirmation. Continue repository memory protocol V2: verify branch/version/commit and release separately, maintain handoff/progress/roadmap/changelog/AGENTS throughout, commit actual implementation and checkpoints, preserve approved requirements, no secrets, no unauthorized branch changes.


## RC25 released — 2026-12-16
- Active branch `rc12-copper`; build source commit `a45f3f5e3effd099e22e6dd20f88c6feef771c66`, VERSION `0.3.440-rc25`.
- Windows C# installer compiled successfully with `-SkipSyntaxValidation` and no optional tests; nonfatal compiler warning CS0414 on unused `Setup.full`. Output installer size: 66,153,984 bytes.
- Published GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc25 . Verified release assets: `EmberVideo-Setup-0.3.440-rc25.exe`, `EmberVideo-0.3.440-rc25-source.zip`, `EmberTray.exe`, `Launch-EmberVideo-Setup-0.3.440-rc25.cmd`, `SHA256SUMS.txt`, `release-manifest.json`. All six have uploaded status; GitHub release targets the build commit.
- Verified installer SHA-256: `c62b0b7b4f92da957cb5e8b4dcefcf723a5b28b9d751239cdb46c703bdf0f1a3` matched local manifest and GitHub asset digest. Versioned local release copy: `D:/SHARE/EmberVideo-RC25-FINAL/`.
- RC25 is a published source/binary delivery, **not** an accepted installation. No VM installation, no automatic software startup, no GitHub Actions, tests or dry runs. RC22 remains the last owner-confirmed VM version.
- First remaining acceptance action: owner authenticates GitHub access for private repository under their Windows user if needed, opens existing RC22 updater and requests update check. Owner confirms stage/install; if old updater fails, use RC25 EXE for one-time in-place upgrade pointed at current installation (never fresh reinstall), and preserve user data. Observe component inventory and actual receipts. Fix only evidenced failures.
- Future enhancement remains: strong compatible dependency inventory/version verification and targeted retries for all engines; current optional model routines still reconcile rather than skipping based solely on markers. Exact unresolved RC22 optional failure logs remain unavailable.
