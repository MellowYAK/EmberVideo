# Historical archive — not current operating instructions

Retained as provenance from before product separation. Paths, commands, service ownership and capabilities below may be obsolete. For current setup use [the root README](../../README.md) and [architecture](../ARCHITECTURE.md). Do not run game deployment or service commands from this archive for Ember Video. Original relative links below are preserved as historical text and may no longer resolve.

---

# Current topology — 0.3.307

Use `ember-video.bat` for the independent audio studio and its supervisor (8892), and `ember-table.bat` for the game supervisor (8891). Canonical audio sources are now in `ember_video/`; see [Ember Video](../ember_video/README.md). The cloud server is a reverse proxy only. The game-owned HTTP adapter consumes the studio API, and the studio no longer starts game/3D services. Existing `.tools/voice` data stays in place. Earlier entries below are retained as historical implementation notes. The pronunciation dictionary is now `ember_video/hebrew_pronunciations.json`.

# Local voice workbench — 0.3.225

Open http://127.0.0.1:8890/ on the publishing computer. Desktop `Ember Table` contains start/stop shortcuts for the local game, TripoSR bridge, Hunyuan bridge and voice server. The remote game remains independently hosted. The voice panel also controls these allowlisted local processes and uploads selected generated audio to a campaign's DM library. Upload does not play audio or change a character.

The game's connection panel selects Local Chatterbox or ElevenLabs. Local narration uses an authenticated outbound queue and the existing speech publication path; no public port is opened on the computer. Offline local jobs wait for the computer. There is no automatic paid fallback. External and local character voice IDs are retained independently.

## Installed runtime

- `.tools/voice/venv`: Python 3.12, torch/torchaudio 2.6.0 CUDA 12.4, chatterbox-tts 0.1.7 from official source commit `5de7a54aa4e5e2baadb0182dde554908b48b85c2` (see local checkout for authoritative revision), faster-whisper 1.2.1, av 16.1.0, dicta-onnx 1.0.9. The exact installed packages are recorded in `.tools/voice/installed-requirements.txt`.
- `.tools/voice/models`: Chatterbox multilingual v3 and conversion weights, Whisper small, Dicta INT8 and Hebrew tokenizer. Hebrew normalization explicitly uses the downloaded Dicta model instead of its missing default path.
- `.tools/voice/voices`: private voice references and category metadata. `.tools/voice/jobs`: private input/output audio. Neither directory is committed or included in game-only backups.
- Official sources: https://github.com/resemble-ai/chatterbox, https://github.com/SYSTRAN/faster-whisper, https://github.com/thewh1teagle/dicta-onnx.

## Voice references and limitations

Hebrew is the panel default; Russian and English are supported. Use a clean recording in the target language, one speaker, little background noise. Quick enrollment selects a continuous clip of up to 10 seconds. Extended enrollment accepts up to 60 minutes and samples up to 32 clean segments throughout the file; quality TTS averages their speaker embeddings. This is conditioning, not model fine-tuning. Only selected reference audio is retained after enrollment; keep your original recording separately. Voice conversion uses a short target reference and processes the source recording in 20-second segments. Listen for boundaries and pronunciation issues before publishing.

Built-in NPC categories are pitch/tempo variations of the base synthetic voice, not professionally recorded separate speakers. A custom voice assigned to a category is preferred for that role. Naturalness, accent and likeness need listening approval against the actual user's recording. Automatic transcription is a useful intelligibility check, not subjective audio quality approval. Hebrew smoke tests had occasional word errors.

The panel retains selected voice/language/delivery settings in this browser. TTS offers speed, pitch and expression; conversion currently preserves source timing and has no expressive TTS controls. Studio inputs are capped at 512 MiB. In-game speech completion is capped at ten minutes; studio library imports at one hour.

Inference is serialized with the existing 3D GPU lock. Model modules move off GPU after generation; residual conditioning/cache allocations may remain until the two-minute idle unload. The reusable inference child process exits after two idle minutes, releasing native allocators and CUDA allocations. Only the lightweight panel/queue bridge remains resident. Warm requests are faster; after idle unload a cold start is expected. Whisper runs CPU int8. Tripo/Hunyuan bridge processes wait for jobs, and backend-filtered claims prevent one engine from taking the other's jobs.

## Validation and backup

32 isolated tests cover speech publication, stale leases, provider identity, worker authentication/origin checks, panel host/CSRF checks, job validation, backend separation and localization. `scripts/voice_smoke.py` generates and transcribes Hebrew/Russian/English locally. Measured short outputs: about 34 seconds cold and 8–10 seconds warm on RTX 3050 8 GiB. `scripts/voice_reference_smoke.py` exercised a synthetic 34-minute reference (32 segments), reference-conditioned TTS and conversion. Synthetic tests do not certify personal voice likeness.

`scripts/backup_game_release.py` saves committed game source and a consistent remote SQLite/media/config snapshot to `.tools/game-backups`, verifies the archive, and records hashes. Inference installations and model weights are excluded. Keep this backup private: it includes game configuration and campaign media. Restore source and state separately; do not replace a live database without a planned restore.


## Progress and acceleration (0.3.225)

The panel polls every half second and shows queue/model/conditioning/synthesis/decoder/finalization stages, actual speech-token counts, elapsed time, an estimated progress bar and approximate remaining time. Estimates use observed token throughput and text length; they are withdrawn when exhausted rather than displaying a false zero. Loading and GPU queue waits are indeterminate. The active job survives a panel refresh in the same tab.

Both TTS modes use bounded CUDA graph decoding and avoid the unused CFG batch when its weight is zero. Quality retains FP32 token weights; returning from fast mode reloads the original full-precision checkpoint rather than widening rounded weights. Fast uses FP16 token weights and groups nearby sentences within the existing 220-character limit. The complete audio decoder, sample rate, watermark and sampling temperature remain unchanged. Extended reference embedding aggregation remains available in quality mode. Graph caches fall back to eager decoding on overflow; graphs are released before CPU offload, and a reusable warm-up stream avoids per-request CUDA workspace growth. `EMBER_VOICE_DISABLE_ACCELERATION=1` before restarting the service is the diagnostic rollback switch.

Repeated fixed-seed local tests on RTX 3050: short Hebrew warm jobs improved from 10.42–10.86 seconds to about 6 seconds. A three-sentence Hebrew narration improved from 23.84–24.38 seconds to 12.03–12.08 seconds (approximately 2x); generated lengths were 19.72 and 19.16 seconds respectively. This is not a universal 2–2.5x promise: cold loading remains and short jobs gain less. FP16 may change sampling and prosody; automatic transcription checks do not establish perceptual equivalence. Hebrew pronunciation errors present in the original model remain.

Reusable checks: `scripts/voice_benchmark.py` (isolated baseline/experimental flags), `scripts/voice_acceleration_check.py` (three languages and synthetic reference), and `scripts/voice_graph_check.py` (eager-vs-graph numerical parity, CFG and cache-overflow behavior on a tiny CUDA model). Private synthetic WAVs and reports remain under `.tools/voice/benchmarks` and `.tools/voice/validation` for comparison.


## Recorded speaker library (0.3.226)

The authoritative bundled manifest is `assets/local_voices/manifest.json`. Recordings come from Nabu Casa / OHF Voice datasets, CC0, pinned by commit and SHA-256; `SOURCE.md` retains attribution. Two English speakers (Joe, Kathleen) and two Russian speakers (Denis, Dmitri) replace the former pitch-only pretend identities. The Hebrew base remains. The personal installation also contains a SASPEECH/Shaul reference under its custom non-commercial license, with evidence in `.tools/voice/sources/saspeech`; this private installation is not distributed in Git.

Language selection filters the list; the source recording can be played before synthesis. Names, languages and categories can be edited. Bundled overrides live in `.tools/voice/library-overrides.json` without modifying source media. Categories select a matching recorded speaker; absent roles fall back to a language speaker, never synthesize child/elder identities with pitch. Manual delivery controls are separate. `scripts/voice_library_check.py` runs local synthesis across installed references, with receipts in `.tools/voice/validation/library`. Hebrew pronunciation and all subjective likeness still require listening review.


### Library browser (0.3.227)
Eight English references now include VCTK p225/p226/p227/p228/p229/p232, selected by Kyutai (CC BY 4.0, source card retained). Four female and four male speakers are available in English; Russian remains two male references. Library filters describe recording language and explicit speaker gender, separate from editable game role. Opt-in cross-language selection permits any reference with another synthesis language; accent and pronunciation may transfer. An empty female/native-Russian filter is shown as empty, not silently filled with a male voice. The private Hebrew reference is male; the default model voice has unspecified gender.


## Hebrew frontends and authored delivery — 0.3.301

The studio processing settings now select `hebrew_frontend=dicta|phonikud` and `phrasing=legacy|narrative`, globally or per voice. Existing defaults remain Dicta/legacy until a listening comparison is accepted. The game worker reads the same saved settings for new clips.

Installed locally: `phonikud-onnx==1.0.6`, `phonikud==0.4.1`. Reproduce with the voice environment's `python -m pip install phonikud-onnx==1.0.6 phonikud==0.4.1`. Model: https://huggingface.co/thewh1teagle/phonikud-onnx/resolve/b806189fe1fc0085b1012b7560ffb5e8ecfd72a2/phonikud-1.0.int8.onnx ; save to `.tools/voice/models/phonikud-1.0.int8.onnx`. SHA-256: `113afb58d3140502aa1e7691cdc6b240b56cf97e5852fc870e1a7fb5a400dd62`. Source metadata reports MIT; local provenance is retained in `phonikud-source.json`. Use the existing `HF_HOME=.tools/voice/models` tokenizer cache for offline operation. The adapter removes nonstandard stress symbols because Chatterbox expects ordinary Hebrew nikud, not IPA. It does not double-process Phonikud output through Dicta.

Speech text may contain `[neutral]`, `[surprised]`, `[angry]`, `[sad]`, `[happy]`, `[curious]`, `[calm]`, `[storytelling]`, `[punchline]`, and `[pause=0.6]`. Style persists until the next style; pause is bounded to 0–2 seconds. Hebrew/Russian aliases are authored in the Russian locale catalogue. Unsupported bracket directions fail rather than being spoken. The GPT speech contract explains these limits. Commands retain a speech script for local synthesis but clean captions; cloud jobs reject this local-only markup transactionally. Studio text uses the same parser. Rendered delivery plans are saved beside generated audio for diagnosis.

These are approximate Chatterbox expression/timing recipes, not a semantically instruction-trained acting model. They do not guarantee sadness, surprise or anger. No voice identity or pitch substitution is used. As of 0.3.302, delivery tags never change playback speed: automatic phase-vocoder stretching could smear transients and sound echo-like. Explicit user speed changes still use time stretching. Narrative phrasing groups connected sentences and adds room after questions and paragraph breaks; it ignores comma-pause splitting. No paid provider was called. Compare `.tools/voice/benchmarks/he-directed-20261021/` against the earlier joke before changing defaults.

## Multiple recordings — 0.3.303

The enrollment file picker accepts up to 20 files of one speaker (512 MB and one hour combined, each at least three seconds). Extended mode is the panel default. Analysis selects at most 32 bounded samples across sources, rejecting files with no qualifying non-silent/non-clipped window. Energy screening is not noise removal or speaker verification. Source files are archived under `.tools/voice/voices/sources/<voice_id>/`; metadata stores durations and exact selected segment boundaries. Quality mode averages speaker embeddings over these fragments. The decoder prompt remains a single continuous sample up to ten seconds; fast modes retain that sample. This is reference conditioning, not full model training.

## Hebrew pronunciation — 0.3.305

Both frontends run a shared final pass using `scripts/hebrew_pronunciations.json`. Keys are whole Hebrew words with canonical geresh; ASCII/curly apostrophe variants match. Explicit authored nikud wins when word sequences align. Entries correct Page to pe with dagesh and tsere, and Jobs to native geresh and bet with dagesh. Loan consonants use Hebrew geresh instead of ASCII/curly apostrophes. No global P/F substitution is performed. Dictionary changes apply to new synthesis across all voices and do not modify displayed text. Phonikud also retains ASCII geresh since 0.3.304.

## Standalone studio and API — 0.3.306

Open `http://127.0.0.1:8890/`. Navigation separates audio creation, library, cloning, processing, API documentation and optional Ember Table integration. Creation/downloads do not require a campaign. The API tab generates a Python standard-library example for a selected voice, including multipart POST, polling and WAV download. Existing loopback host/origin restrictions remain; this is not a publicly hosted service.

Jobs accept `pronunciations`, a dictionary of up to 32 literal source/replacement pairs (100 characters per side). UI syntax is one `source = pronunciation` per line. Replacements affect spoken segments only, do not cascade, and use word boundaries. Delivery markup is not accepted inside aliases. Names can use English spelling; the Jobs default uses the user-verified `Jobs` spelling. Source text and alias rules remain in the job specification.
