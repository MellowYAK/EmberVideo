# Changelog text for the next release: image and video engines

Copy the list into `CHANGELOG.md` when the version is set, then remove this file.

### Image and video engines

- Choose the model on the "Pictures from text" and "Image to video" pages: Z-Image Turbo, Qwen-Image-2512, LTX 2B or Wan 2.2. Sizes, clip lengths and speed notes follow the chosen model.
- New "Image and video engines" page: default models, the graphics card of each model, the models folder, and downloads that show size, license and free space first, continue after a break and are checked with SHA-256. Model files that are already on the computer are used where they are.
- Connect another image program with an OpenAI-compatible or AUTOMATIC1111 API. An optional key stays on this computer.
- A job on a second graphics card no longer makes speech wait. If another program uses the card's memory, Ember says so and does not stop it.
- MCP: `list_visual_models`, `set_visual_defaults`, and an optional `model` in `create_text_image`, `create_image_video` and `continue_image_video`. Earlier calls work as before.
