# Voice repository

Ember reads `assets/voice-catalog.json` from the `rc12-copper` branch. A voice added there appears in every installation without a program update. The files are assets of the `voices` release.

Each entry states the name, language, gender, `kind` (`fine_tuned`: the engine was trained on this voice; `sample`: the engine imitates a recording), the engines it works with and `best_engine`. Ember accepts an entry only with all of these, a size, a SHA-256 and a URL in this repository's releases.

## Add a voice

1. Get the permission of the person whose voice it is. The repository is public and a published voice cannot really be withdrawn.
2. In Ember open the voice library and select "Prepare for sharing", ask the connected chat to do it, or run `python scripts/make_voice_pack.py <voice id> <output folder>`. The ZIP has the short reference recording, voice settings and, for a fine-tuned voice, its adapter. Original recordings and transcripts are left out.
3. Others can propose a voice by opening an issue with the prepared entry. The owner reviews it, uploads the ZIP to the `voices` release and adds the entry to the catalog.
