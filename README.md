<div align="center">

<picture>
  <source media="(max-width: 600px)" srcset="docs/media/hero-m.webp">
  <img src="docs/media/hero-d.webp" width="100%" alt="Ember Video: turn an idea into a finished video. Three phones play a clip with moving captions, made in Ember.">
</picture>

<a href="https://github.com/MellowYAK/EmberVideo/releases"><img alt="Release" src="https://img.shields.io/github/v/release/MellowYAK/EmberVideo?include_prereleases&style=for-the-badge&color=ff7625&labelColor=14100d&label=release"></a>
<img alt="Windows" src="https://img.shields.io/badge/Windows-x64-ffbe53?style=for-the-badge&labelColor=14100d">
<img alt="MCP server included" src="https://img.shields.io/badge/MCP-server%20included-ffbe53?style=for-the-badge&labelColor=14100d">

### [⬇️ Download for Windows](https://github.com/MellowYAK/EmberVideo/releases)

</div>

# Ember Video: AI video studio for your own PC

**Ember Video is a Windows app that takes you from a script to a finished video.** It narrates your text, puts it on scenes, adds captions, music and effects, and exports an MP4 ready for YouTube, Shorts, TikTok or Reels.

The speech, image and animation models run on your computer. There is no subscription and no charge per word or per minute.

<sub>The clip in the phones was put together and exported by Ember, captions and effects included.</sub>

## How it works

<picture>
  <source media="(max-width: 600px)" srcset="docs/media/steps-m.webp">
  <img src="docs/media/steps-d.webp" width="100%" alt="Six steps: script, voice, visuals, sound, captions, publish">
</picture>

## Why use it

| Without Ember | With Ember |
| --- | --- |
| A separate app for voice, editing, captions and uploading | One project, from script to export |
| Voice services that bill by the character or the month | Speech made on your PC, as many takes as you like |
| Typing and timing captions by hand | Captions timed to the narration, word by word |
| Rebuilding the video for each platform | 16:9, 9:16, 4:5 and 1:1 from the same project |
| Uploading your voice and drafts to someone's cloud | Projects and voices stay on your computer |
| Starting over for another language | English, Russian and Hebrew speech and captions in one app |

## What you can make

- **Shorts, Reels and TikToks** with narration and moving captions
- **Story and explainer videos** without appearing on camera
- **The same video in English, Russian and Hebrew**
- **Voice-overs and dialogue** as separate audio files

## See the editor

<picture>
  <source media="(max-width: 600px)" srcset="docs/media/editor-m.webp">
  <img src="docs/media/editor-d.webp" width="100%" alt="Parts of the Ember Video editor: media library, preview and timeline">
</picture>

Close-ups from the editor. The interface comes in English, Russian and Hebrew.

## Titles, effects and stickers

<picture>
  <source media="(max-width: 600px)" srcset="docs/media/effects-m.webp">
  <img src="docs/media/effects-d.webp" width="100%" alt="Eight animated examples: word stack, neon, sparks, confetti, blur, shake, sticker and bounce">
</picture>

Eight of the 22 ready-made templates, drawn by Ember. Pick one, type your text and place it on the timeline.

## What is inside

| | |
| --- | --- |
| 🎙️ **Voices** | Four speech engines: Chatterbox, CosyVoice 3, Qwen3-TTS and ESpeech. Hebrew is spoken by Chatterbox. Create a voice from a sample, fine-tune one, and save its settings so it sounds the same next time. |
| 🎬 **Video editor** | Scenes, clips, zoom and pan, transitions, text, stickers and cut-outs. Export at 720p, 1080p or 4K. |
| 💬 **Captions** | Eight animated styles, with your own font, color and position. SRT and VTT files included. |
| 🌍 **Dubbing** | Turn English, Russian, Hebrew or Arabic speech into English, Russian or Hebrew. |
| 🖼️ **Images and motion** | Create images from text with Z-Image Turbo and turn a picture into a clip of up to about 4 seconds with LTX-Video. |
| 🎵 **Sound** | 449 bundled sound effects, your own music, and volume that drops under the narration. |
| 📤 **Publishing** | Send videos to YouTube and TikTok and answer comments from one inbox. |
| 🤖 **MCP server** | More than 100 tools for AI apps that support MCP, the open standard for connecting them to other software. Ask your assistant for a narration, a scene change or an export, and Ember does it on your PC. |

## Get started

1. Open the **[Releases page](https://github.com/MellowYAK/EmberVideo/releases)** and download `EmberVideo-Setup-….exe` from the newest version.
2. Run it and choose the parts you want. You can start with voices only and add images or dubbing later.
3. Open Ember from the desktop, press the start button, and create your first project.

**What you need**

- A 64-bit Windows PC. Current versions are tested on Windows 11.
- An NVIDIA graphics card for image generation, animation and voice training. Speech can also be installed for AMD, Intel or processor-only PCs, where it is slower.
- Free disk space. The full set of models takes tens of gigabytes, and you choose which ones to download.
- Internet for setup, downloads, stock clips and publishing.

## Where it stands

Ember is in active development, and every current version is a pre-release.

| Checked in recent versions | Not yet rechecked in recent versions |
| --- | --- |
| Installation on Windows 11 with an NVIDIA card | Installation on AMD, Intel and processor-only PCs |
| English, Russian and Hebrew speech, across all four engines | Dubbing, voice conversion and new voice training |
| Video editing, captions and MP4 export | Image generation, animation and publishing |

Found a problem? [Open an issue](https://github.com/MellowYAK/EmberVideo/issues) and attach the log.

## Questions

<details><summary><b>Is it free?</b></summary><br>

Yes, downloading and using Ember costs nothing, and there is no subscription. Services you choose to connect have their own terms. The repository does not have an open-source license yet, and each AI model comes with its own license.
</details>

<details><summary><b>Does my content leave my computer?</b></summary><br>

Speech, images, animation and rendering run locally. Content goes out when you ask for it: when you publish a video, search stock clips or connect an AI app through MCP.
</details>

<details><summary><b>Will an update remove my projects?</b></summary><br>

No. Projects, their media and connected accounts are kept in your Windows user folder, apart from the program, so updating or reinstalling leaves them in place.
</details>

<details><summary><b>Can I use anyone's voice?</b></summary><br>

Use your own voice, or one you have clear permission to use.
</details>

<details><summary><b>Do I need an AI assistant?</b></summary><br>

No. Everything is available in Ember's own interface. The MCP server is an extra way to control it.
</details>

<details><summary><b>Which AI apps can connect?</b></summary><br>

The server follows the MCP standard, over HTTP or stdio, and is not tied to one app. An app on the same PC can use the local address. An online one, such as ChatGPT, needs a public HTTPS address that you set up.
</details>

<details><summary><b>Can an assistant control Ember without MCP or internet?</b></summary><br>

Yes. [Spark](docs/SPARK.md) is a command in the Ember folder that does what the MCP server and the interface do, on your PC only. Publishing, stock clips and downloads still need internet.
</details>

## For developers

[Architecture](docs/ARCHITECTURE.md) · [Voices](docs/LOCAL_VOICE.md) · [Voice training](docs/VOICE_TRAINING.md) · [Images](docs/LOCAL_IMAGE_STUDIO.md) · [Animation](docs/IMAGE_VIDEO.md) · [Spark](docs/SPARK.md) · [Changelog](CHANGELOG.md)

If Ember is useful to you, a ⭐ helps other people find it.
