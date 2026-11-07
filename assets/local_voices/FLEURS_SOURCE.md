# Native Hebrew and Russian reference recordings

Source: [Google FLEURS](https://huggingface.co/datasets/google/fleurs), by Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia, Jason Riesa, Clara Rivera and Ankur Bapna (2022).

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). The original dataset card is preserved in FLEURS_DATASET_CARD.md. The manifest records the source split URL, zero-based row, original audio filename, gender metadata and SHA-256 of each distributed reference.

Selections: Hebrew validation row 2 (male), Hebrew train row 8 (female); Russian validation row 12 (male) and row 3 (female). Whole utterances are decoded and saved as mono PCM16 WAV without pitch, timing or speaker effects.

FLEURS does not publish speaker IDs in these rows. We therefore select only one recording per gender per language, and do not market multiple utterances of an unidentified speaker as different voices. Names in the UI describe language and gender, not a fabricated identity. Gender classifications come from the dataset; fantasy roles are routing preferences, not claims about a recording.

Original downloaded archives and the extracted Hebrew training source remain in the local ignored .tools/voice/sources/fleurs directory. References and source evidence are retained, not disposable scratch.

Local speech synthesis is reference-conditioned; a native reference does not guarantee perfect pronunciation or exact voice reproduction.
