# CosyVoice 3 local engine

An additional engine, ID `cosyvoice3`, alongside Chatterbox, ESpeech and Qwen.
The initial product integration exposes Russian only. Other upstream languages
are not claimed as tested. Existing voice IDs and adapters are preserved.

## Runtime provenance

- Source: https://github.com/QwenAudio/CosyVoice, revision
  `074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc`, recursive Matcha-TTS submodule.
- Model: https://huggingface.co/FunAudioLLM/Fun-CosyVoice3-0.5B-2512,
  revision `29e01c4e8d000f4bcd70751be16fa94bf3d85a18`.
- Upstream code and model are Apache-2.0. User recordings retain their original
  provenance and provider terms; they are not public-domain assets.
- Runtime: `EMBER_VOICE_HOME/cosyvoice-venv`; source: `cosyvoice-source`;
  model: `models/Fun-CosyVoice3-0.5B-2512`. This installation uses
  `E:/EmberVideo/voice`. The original source and downloaded model are retained.
- Python 3.12; dedicated packages: Transformers 4.51.3, tokenizers 0.21.4,
  huggingface-hub 0.36.0, HyperPyYAML 1.2.3, diffusers 0.29.0,
  modelscope 1.20.0, lightning 2.2.4, openai-whisper 20231117,
  inflect 7.3.1, setuptools 80.9.0, plus tiktoken, pyworld, gdown,
  beautifulsoup4, more-itertools, ruamel.yaml and its C extension.
- The environment borrows installed Torch 2.6.0+cu124 and supporting packages
  from the existing ESpeech and voice environments via a `.pth` file. It is
  isolated for overrides but not portable independently of those environments.
- No cloud inference. Tokenizer runs on CPU; synthesis and training use the
  shared GPU lease. Optional TRT/vLLM are not enabled on Windows.

## Contract

Choose the new engine in the studio or pass `model="cosyvoice3"` to `create_audio`.
Choose `engine="cosyvoice3", language="ru"` when creating a training session.
An adapter is engine-specific: an ESpeech-trained voice is not a CosyVoice adapter.

`voice_cosy_control.py` keeps style instructions separate from spoken text.
Its bounded style tags select localized catalog prompts; native event tokens
remain in text for the model. All styles share one voice/adapter. Unknown tags
are rejected before queueing. This integration does not translate arbitrary
ElevenLabs tags automatically, nor promise that every emotion follows perfectly.
The ordinary Chatterbox expression control does not control CosyVoice emotion.

From 0.3.399, same-style sentences share bounded passages (up to 400 characters),
rather than restarting generation after short sentences. Repeating the current
style does not force a split. Explicit pauses and style changes still split a
passage. A five-millisecond smooth ramp at each processed passage edge prevents
hard sample discontinuities; no samples or words are removed or overlapped.
This reduces mechanical joins, but does not guarantee identical delivery across
necessary separate model calls or remove artifacts generated within a passage.

Since 0.3.400 a separate conservative onset check detects isolated impulses
20–45 ms into each generated passage before tempo processing. It interpolates
only a 12 ms window when quiet-context and endpoint checks pass, preserving
duration and all samples outside that window. `onset-repairs.json` records the
decision; repaired passages retain `segment-NNN-before-declick.wav` for review.
This is a heuristic, not a general speech-restoration guarantee: speech transients
can resemble clicks. Compare the retained original if an onset sounds altered.

Training uses the upstream CosyVoice3 causal speech-token loss, including
`instruct_token`, rather than stripping the style labels. Base weights are frozen;
rank-8 Q/V LoRA parameters are trained, then merged into the inference LLM.
Batch size one, four-step accumulation and gradient checkpointing bound memory.
Flow and vocoder weights remain unchanged. Acoustic-token caches avoid repeated
encoding after an interruption. Dataset clips are immutable during a queued run.

## Dataset and verification limits

The personal combined session retains 18 original recordings and their supplied
transcripts, including MICHAEL V2, subsequent MIKERU recordings and today's
expressive speech/reactions. 474 clips are included; 24 mismatched clips remain
excluded and preserved for review. Five short reaction recordings use supplied
transcripts with approximate compatible native-event mappings; precise event
timing and perceived emotion require listening. Unsupported throat-clearing
directions are not represented as a fabricated native token.

No claim of perfect emotion or identical quality to ElevenLabs follows from loss
or successful synthesis. The training receipt retains `quality_verified=false`.
User listening determines whether the new voice is preferable for production.
The prior voices remain available for comparison and fallback.
