## 0.3.440-rc52 — saved settings for image and video models, and optional engines in setup

- Setup: image and video engines have their own page and are not ticked in a new installation. Each one shows its download size, the graphics card it needs, its speed and its license. Updates keep the saved choice and everything that is installed.
- Profiles for image and video models: save your own settings under a name, choose the default, and return to "Recommended" with one click. Every picture and clip remembers its settings, and "Use these settings again" brings them back. MCP: `manage_visual_profiles`, and `profile` and `settings` in the create tools.
- A request over MCP or Spark that leaves out the shape, quality, length or seed now uses the default profile of the model, so its pictures can be larger than before.

## 0.3.440-rc51 — image and video engines, and folders inside voice folders

- A voice folder can hold subfolders, up to five levels. The path above the voices leads back to every level.
- Move a whole folder into another one or back to the main level, or move only what is inside it: its voices and subfolders. The window says where the voices will be, and the move can be undone.
- Removing a folder lifts its voices and subfolders one level up. Voice files, names and settings never change.
- The same is possible over MCP and in Spark with `move_voice_folder`; `put_voices_in_folder` accepts a path such as `Narrator/Calm`.
- Choose the model on the "Pictures from text" and "Image to video" pages: Z-Image Turbo, Qwen-Image-2512, LTX 2B or Wan 2.2. Sizes, clip lengths and speed notes follow the chosen model.
- New "Image and video engines" page: default models, the graphics card of each model, the models folder, and downloads that show size, license and free space first, continue after a break and are checked with SHA-256. Model files that are already on the computer are used where they are.
- Connect another image program with an OpenAI-compatible or AUTOMATIC1111 API. An optional key stays on this computer.
- A job on a second graphics card no longer makes speech wait. If another program uses the card's memory, Ember says so and does not stop it.
- MCP: `list_visual_models`, `set_visual_defaults`, and an optional `model` in `create_text_image`, `create_image_video` and `continue_image_video`. Earlier calls work as before.
- Every MCP tool description, guide and answer for an AI assistant is in English. The interface stays in the chosen language.

## 0.3.440-rc50 — captions that follow the script, and a clearer guide for assistants

- Long sentences are divided evenly into captions, at a comma when possible, so the last word no longer appears alone. A caption waits for its own scene and leaves before the picture changes.
- New captions of a narration that Ember made are corrected from its script when a word was misheard. Word times do not change, and captions of uploaded audio stay as they were heard.
- The guide and tool texts that an AI assistant reads are in English, fit any assistant and start with a short path to a simple video, over MCP and in Spark.
- An assistant can save a project back exactly as Ember returned it. A project sent under the identity of another one is refused.
- The chosen item in the side menu stays visible above the update sign, and the variation names on voice cards use the right Hebrew font.
- On a low screen the update sign no longer covers the chosen page in the menu.
- Hebrew variation names on voice cards use the same font as the rest of the page.

## 0.3.440-rc49 — what is new, with pictures, and a clear Delete

- "What's new and versions" shows each version with its new features, improvements and fixes, with a picture and a short text in three languages, back to RC39. Older notes stay below.
- The update card shows the same cards for the new version before it is installed. Pictures come from the release itself. `docs/WHATS_NEW.md` explains what every new feature must add.
- Deleting a voice looked as if nothing happened when the disk was busy: saving could take many seconds and the page said nothing. The card now fades at once, a message names the voice and offers Undo, and a failure is explained.
- "Deleted voices" in the Voice library brings back deleted voices. Deleting only hides a voice; its files stay on the computer. MCP: `manage_chat_voice` has `list_deleted` and `restore`.
- Questions in the voice pages are shown inside the page, because a browser can silently block its own confirmation window.

## 0.3.440-rc48 — update signal, voice folders, My videos, templates and Spark

- Voices of one person can be kept in one folder in the Voice library, each with its own variation, such as angry, sad or sarcastic. The voice list on Create audio is grouped in the same way. Voice files and IDs do not change.
- MCP: `put_voices_in_folder` collects variations of one voice; `edit_voice_details` also takes a folder and a variation.
- A new version is shown in red in the menu of every page, on the dashboard and on the tray icon. Green means up to date. Grey means that Ember could not check, for example without internet.
- Ember checks when it opens and then every two hours while it stays open. After a failed check it tries again in ten minutes.
- Setup: the Hebrew niqqud models are now always installed together with Chatterbox, so natural Hebrew reading (the default) works right after installation.
- On the tray icon, red now means only an update. A connection problem is orange.

### My videos and templates

- New "My videos" page: every project, where it belongs (YouTube, TikTok, Instagram, Facebook or any other place) and whether its video was uploaded. Uploads made from Ember are marked automatically; others can be marked by hand with a link. Marking never publishes anything.
- New "My templates" page: save a finished video's style under a name, with a picture and a short sample. Using it gives a new or existing project the same subtitles, format, movement and sound, and asks whether to keep the music, voice and overlays.
- MCP: `list_my_videos`, `set_project_destinations`, `mark_video_uploaded`, `list_video_templates`, `save_video_template`, `edit_video_template`, `preview_video_template`, `use_video_template`.

### Spark

- `spark.cmd` in the Ember folder does everything the MCP server and the interface do, from a terminal on this computer and without an MCP connection. See docs/SPARK.md.
- "Copy instructions for an AI chat" on the tray icon copies a text that teaches any AI chat to use it.
- Deleting, publishing, connecting and downloading need an explicit `--yes`.

## 0.3.440-rc47 — Hebrew recording fix, sort voices and prepare them for sharing

- Fixed: Hebrew recordings with Phonikud niqqud failed on an installed copy. Phonikud asked the internet for its tokenizer while the voice service works offline. It now uses the installed file, as Dicta does.
- A new "Sort voices" page goes through your own voices one at a time: name, short line, description, uses, tags, language, gender, settings and profiles. It shows what is still missing.
- A prepared voice now carries all of this, together with its engine, settings and shared profiles. Another person gets a voice that is ready to use, and is told when its engine is not installed.
- Several voices can be prepared at once, with one catalog file. Nothing is uploaded by this step.
- A voice whose samples were edited is prepared with its newest recording. Before, the old one was used.
- MCP: `edit_voice_details` also takes the short line, description and uses; `prepare_voices_for_sharing` prepares several voices.

## 0.3.440-rc46 — natural Hebrew reading and voice library

- Hebrew voices without their own settings now use Phonikud niqqud, connected sentences and quality mode. Before, every sentence was generated alone and joined with a short gap, which restarted the melody each time. This applies to new installations too.
- Settings saved for a voice are kept, and a changed general setting still wins. Dubbing into Hebrew and voices of other languages that speak Hebrew use the same default.
- A visible Hebrew reading profile on Create audio and in the sound settings, with a short explanation: B, connected reading (default), and A, separate sentences. The MCP tools accept the same choice as `hebrew_profile`.

### Voice library

- Every filter now updates the list. The voice type filter used to redraw the cards with an older function, which ignored the filters and removed the menus and buttons.
- Every card always shows Play, Choose, favourite, a voice type tag and a three-dots menu. The basic Hebrew voice has a sample and a menu too.
- The menu edits a voice and its tags, moves it to another category, opens its sound settings, saves it to a file and deletes it. Tags can be searched and filtered.
- Supplied voices are named in the chosen interface language, and the MCP tool `edit_voice_details` makes the same edits.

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

Source implementation only; live OAuth and Windows acceptance remain pending. See PROJECT_HANDOFF.md and VALIDATION.md.

## 0.3.440-rc33 — standard OAuth and target-version reconciliation

- HTTP MCP/OAuth is the primary connection: browser pairing code, Windows tray notification, matching client/callback preview, explicit allow/deny, PKCE and automatic callback. Opening Ember starts the installed voice, MCP and management services. Image/animation generators remain opt-in.
- CPU, AMD, Intel and generic profiles share the CPU audio dependency recipe. Target package versions and file integrity can establish compatibility across recipe revisions; valid legacy core/audio/model components can be adopted with package/upstream evidence. Unknown content is reconciled, never trusted by version or directory presence alone.
- Setup records installed-release.json and per-attempt update-plan.json with previous/target versions and outcomes. It compares the current target directly, so skipped releases need no repeated installers. Existing selected/new/missing components are reconciled individually. The UI shows reused, updated, repaired or newly installed.

Source delivery only; Windows build, installation and live OAuth/client acceptance remain pending.

## 0.3.440-rc32 — updates and standard MCP

- Public RC discovery and manifest/installer downloads use GitHub release URLs independently of anonymous REST quotas; authenticated API fallback remains. Real rate limits carry a retry time. Release changes are displayed in Russian/Hebrew when the release supplies them.
- Standard MCP is installed with core. Connect YakRelay using command and args from .tools/services/mcp-client.json or the manager's MCP section. stdio needs no external IP, SSH sidecar or OAuth; the client starts the local audio backend and signed media gateway. HTTP retains OAuth.
- Repair includes Standard MCP with core and prerequisites. File-presence reminders distinguish missing files from content verified after confirmation. Optional private SSH bridge is labelled separately. Models, media, private relay settings and unrelated selections are preserved.

## 0.3.440-rc31 — selective Repair

Added Repair before discovery, selection-scoped prerequisite and payload handling, independent attempt results and component failure phases. Preserved Standard and Low Resource. Added long-path backup handling, cleanup on failed copies and large-file verification reuse with change detection. Isolated ASR and dubbing setup from application imports.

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

## YakCompiler | Owner-operated Windows builds

Build entry point is D:\YAKCOMPILER\Start.cmd on the owner's Windows PC. Paste the repository, branch or full commit URL. The bare repository URL selects rc12-copper. The operator builds locally and may publish the verified files to a GitHub prerelease with a separate confirmation. No agent launch, Actions or automatic publication. A ready source is not a tested Windows release. RC25 is still the last reported release.



Current delivery is source in MellowYAK/EmberVideo on `rc12-copper`. RC25 remains the last reported release, RC22 the last reported VM installation. No RC26 EXE or release has been produced. The next task is the owner's Windows build. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) is the entry point. Older delivery instructions below are historical.

The build is pending. This checkpoint includes both cloud development stages.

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

# Changelog
Actual source changes only. Release delivery and runtime acceptance are separate; older details retained in README and docs/RELEASE_HISTORY.md.

## 0.3.440-rc23 — 2026-12-16
- Fixed missing SoundFile dependency in FLEURS reference provisioning; pinned soundfile==0.13.1 alongside pyarrow.
- Moved normalization to the provisioned application interpreter; retained exact row identity and final hash requirements.
- Updated VERSION and diagnostics version reference, README and VALIDATION.
- Built Windows installer and published prerelease v0.3.440-rc23; owner runtime acceptance pending. Source 3fbd884.

## 0.3.440-rc22
- On-demand connection diagnostics, local/public instance comparison, DNS/TCP/TLS/OAuth/relay status and optional authenticated MCP initialize/tools/list.
- Trusted local or authenticated GitHub release discovery, SHA256 staging, tray update controls and Windows breakaway installer handoff.
- In-place updates preserve data/settings with managed-source backup/rollback; Hebrew/Russian UI.
- Source 887a3e0, 96460a2, 1f90866; final prerelease published.

## RC21
- Resumable downloads and targeted reference repair (c56b710).
## RC20
- Incremental repair and completion with optional omissions (c89d517).
## RC19
- Python runtime provisioning recovery and retained diagnostics (7ef179e).
## RC18
- PowerShell Tools validation collision fix and MCP tunnel selection (595e7b6).
## RC17
- VM package option and progress propagated to nested model installers (f4e12a9).
## RC16
- Detailed category/download/install counts and explicit VM GPU package option (149d5ad).
## RC15
- Hardware-safe modular installer, optional licensed reference voices and original starter music, item counts instead of ETA (e9f76dc).
## RC14
- Restored classic RC11 installation flow with Copper artwork and bilingual explanations (b343206).
## Earlier history
See [README](README.md), [release history](docs/RELEASE_HISTORY.md), [RC12](RC12-HANDOFF.md), [RC13](RC13-HANDOFF.md), [RC14](RC14-HANDOFF.md), [RC15](RC15-HANDOFF.md). Historical runtime claims retain their original scope.


## RC24 development checkpoint — 2026-12-16
RC24 source checkpoint: be53bb5d9da58575a707b0430c7e5142f321ccc6. Public reference repair now stages and hash-verifies replacement before atomically replacing the existing file, preserving a full-hash backup. Independently verified by source inspection, not attributed to RC22 failures. RC22 log search timed out; older RC19 logs are not equivalent. No runtime tests or launch. Next: recover exact RC22 log, inspect remaining failures, finalize RC24 version/build/delivery; RC23 remains published version.


## RC24 release finalization — 2026-12-16
Development VERSION: 0.3.440-rc24. Reference replacement safety fix committed in be53bb5. RC22 unidentified optional failures are tracked separately and do not gate this release. Build, publication and deployment remain pending until actual evidence is recorded. No optional tests or application launch.


## RC24 published delivery — 2026-12-16
Version 0.3.440-rc24 was built successfully from commit `8b2d6bdf9ff2a8b0cad4f09e3bb7ea5623db8230` with `-SkipSyntaxValidation` (no optional tests). Windows installer, source ZIP, tray executable, launcher and SHA256SUMS published as GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc24 . The same deliverables were copied to `D:/SHARE/EmberVideo-RC24-FINAL/` along with `release-manifest.json`, and `D:/SHARE/EMBER-VIDEO-RC24-LATEST-LOCATION.txt` points to the EXE. Installer SHA256: `cd2053afca7e588e6a33656d4bcbdb32a7192bed00189774f74b4037bd1283ac`. Actual installation into maintained runtime `E:/EmberVideo/app` has **not** been run because the standing constraint forbids launching the application after deployment and actual owner runtime acceptance is separate. RC22 other optional failures remain unresolved, tracked independently; exact log was not recovered. Next: owner installation and runtime acceptance when authorized, or independent approved roadmap tasks. Never claim installation acceptance based on file delivery.


## RC25 source checkpoint — 2026-12-16
- Active development branch: `rc12-copper`; VERSION `0.3.440-rc25`. Source implementation committed to GitHub. Source code and an owner-accepted Windows release remain different states.
- Fixed build pipeline to produce `release-manifest.json` with version, installer filename, SHA-256, source commit. Publisher must attach manifest and checksums to release. RC24 omitted its manifest asset and is not discoverable by the RC22 GitHub updater.
- Implemented six-hour dashboard-driven asynchronous GitHub version discovery; downloads and installer execution remain owner-confirmed. GitHub private access uses external environment/gh credential, never bundled secrets.
- Windows installer now skips byte-identical files, protects junction ancestors during extraction, retains source rollback and existing options/selection receipts. Python optional provisioning writes read-only candidate component inventory (installed/missing/update/failed), preserves previous downloads and model caches. The UI renders the inventory with localized Hebrew/Russian text.
- Exact next unfinished task: build the RC25 Windows installer from clean maintained release checkout, publish installer/source/tray/launcher/SHA256SUMS.txt/release-manifest.json to GitHub prerelease, verify publication read-back and document commit/artifact evidence. Runtime install and acceptance on owner's VM remain pending. Do not run optional tests, dry runs, Actions or application after build.
- Known limitation: inventory statuses are based on files and receipts, not verified dependency-runtime compatibility; component reconciliation still invokes existing optional installers for compatibility. RC22 unidentified optional failures remain separately unresolved, not attributed to RC25.


## RC25 released — 2026-12-16
- Active branch `rc12-copper`; build source commit `a45f3f5e3effd099e22e6dd20f88c6feef771c66`, VERSION `0.3.440-rc25`.
- Windows C# installer compiled successfully with `-SkipSyntaxValidation` and no optional tests; nonfatal compiler warning CS0414 on unused `Setup.full`. Output installer size: 66,153,984 bytes.
- Published GitHub prerelease: https://github.com/MellowYAK/EmberVideo/releases/tag/v0.3.440-rc25 . Verified release assets: `EmberVideo-Setup-0.3.440-rc25.exe`, `EmberVideo-0.3.440-rc25-source.zip`, `EmberTray.exe`, `Launch-EmberVideo-Setup-0.3.440-rc25.cmd`, `SHA256SUMS.txt`, `release-manifest.json`. All six have uploaded status; GitHub release targets the build commit.
- Verified installer SHA-256: `c62b0b7b4f92da957cb5e8b4dcefcf723a5b28b9d751239cdb46c703bdf0f1a3` matched local manifest and GitHub asset digest. Versioned local release copy: `D:/SHARE/EmberVideo-RC25-FINAL/`.
- RC25 is a published source/binary delivery, **not** an accepted installation. No VM installation, no automatic software startup, no GitHub Actions, tests or dry runs. RC22 remains the last owner-confirmed VM version.
- First remaining acceptance action: owner authenticates GitHub access for private repository under their Windows user if needed, opens existing RC22 updater and requests update check. Owner confirms stage/install; if old updater fails, use RC25 EXE for one-time in-place upgrade pointed at current installation (never fresh reinstall), and preserve user data. Observe component inventory and actual receipts. Fix only evidenced failures.
- Future enhancement remains: strong compatible dependency inventory/version verification and targeted retries for all engines; current optional model routines still reconcile rather than skipping based solely on markers. Exact unresolved RC22 optional failure logs remain unavailable.
