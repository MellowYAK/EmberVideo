# Image and video engines

Ember can create pictures and short clips with several local models. All of them are optional. The page is `/visual-engines`, in the menu under Images and linked from `/text-image` and `/image-video`.

## Parts

| File | Purpose |
|---|---|
| `ember_video/visual_models.json` | Catalog: pinned files (URL, revision, size, SHA-256), license, memory, sizes, steps, frame counts, fps and LoRAs |
| `ember_video/visual_download.py` | Finding, downloading and unpacking. Standard library only |
| `ember_video/visual_engines.py` | Settings, graphics cards, the `sd-cli` command, connected servers, routes |
| `ember_video/visual-engines.html`, `visual-engines.js` | Settings page |

Three kinds of engines exist:

- `sdcpp`: a model of the catalog, run with stable-diffusion.cpp. One process per job, so the memory is free afterwards.
- The two older engines, Z-Image Q5 in `.tools/t2i` and LTX 2B in `.tools/i2v`. They keep their own workers and appear only when they are installed.
- `http`: a program that the person connects. Images only. It uses `POST /v1/images/generations` (OpenAI-compatible) or `POST /sdapi/v1/txt2img` (AUTOMATIC1111 style).

## Finding models

Ember looks for `models/<id>` in this order: the folder chosen on the page, the common engines folder of the library settings (also its `visual` subfolder), then `.tools/visual`. Files found elsewhere are used in place. Ember never moves, renames or deletes them.

A download shows its name, size, license, folder and the free space first. It continues after a break, checks size and SHA-256, and refuses to start when the drive would have less than 1 GB left. A different file with the same name is never replaced.

## Graphics cards

Cards come from `nvidia-smi`. "Automatic" takes the card with the most free memory that meets the model's minimum. The choice reaches only the child process, through `CUDA_VISIBLE_DEVICES=<UUID>`.

Each card has its own lease, so a long clip on a second card does not delay speech. The card of the voice engines keeps the existing shared lease. When another program uses the memory, the job waits up to a minute and then stops with a message. Ember never stops the other program.

`min_vram_mb` is the free memory a model needs, `full_vram_mb` the amount at which nothing is moved out of the card. Between them the job runs with `--max-vram`, and the remaining weights wait in RAM.

## Measurements

Measured with the pinned build on a Tesla P40 (24 GB) in a PC with 32 GB of RAM. The time is for the whole process, with loading.

| Model | Picture | Steps | Memory budget | Time | Peak card memory |
|---|---|---|---|---|---|
| Z-Image Turbo Q8 | 1024×1024 | 8 | none | 52.5 s | 11.2 GB |
| Z-Image Turbo Q8 | 768×1344 | 8 | 6.5 GB | 58.4 s | 7.0 GB |
| Qwen-Image-2512 Q6 | 1664×928 | 4, Lightning LoRA | none | 185.5 s | 23.3 GB |
| Qwen-Image-2512 Q6 | 928×1664 | 4, Lightning LoRA | 14.5 GB | 298.8 s | 15.2 GB |
| Qwen-Image-2512 Q6 | 1328×1328 | 20, no LoRA, CFG 2.5 | none | 725 s | 22.0 GB |

The budget rows were measured on the P40, not on a card of that size.

| Model | Clip | Steps | Time | Peak card memory |
|---|---|---|---|---|
| Wan 2.2 I2V A14B Q6 | 832×480, 17 frames at 16 fps | 2 + 2, lightx2v LoRAs | 216 s | 19.0 GB |
| Wan 2.2 I2V A14B Q6 | 832×480, 81 frames at 16 fps | 2 + 2, lightx2v LoRAs | 1287 s | 23.8 GB |

The least free RAM during the Wan runs was 2.6 GB on a PC with 32 GB. A model marked `untested` in the catalog stays out of every list.

## Settings and keys

`visual-engines.json` in the Ember data folder holds the models folder, the default models, the card of each model and the connected engines. Keys are in a separate local file. No route, page, log or MCP tool returns a key; the page shows only that one exists. A key belongs to its address and is removed when the address changes. Redirects are not followed.

## MCP

- `list_visual_models`: models, installed or not, card, sizes, frame counts, license, speed and the defaults. It returns no folders or addresses.
- `set_visual_defaults`: default image model, default video model, card of one model.
- `create_text_image`, `create_image_video` and `continue_image_video` take an optional `model`. Without it the default model runs, and older calls work as before. When a call names no model and its size or length does not exist in the default model, the nearest supported value is used. When it names a model, an unsupported value is refused.

Adding an address or a key is possible only on the local page.

## Command safety

`sd-cli` starts from an argument list without a shell. Model IDs must be in the catalog. Angle brackets and control characters are removed from prompts, so a prompt cannot load a LoRA, and it is always the value of `-p`, so it cannot add an option.

## Profiles

A profile is a named set of values for one model: size, shape, length, seed, and the values the model supports (steps, guidance, flow shift, sampler, LoRA strength). `ember_video/visual_profiles.py` holds the rules and `ember_video/visual-profiles.js` the controls that both pages share.

- "Recommended" comes from `recommended` in `visual_models.json`. It cannot be renamed, changed or deleted. `limits` in the same file gives the lowest value, the highest value and the step of each number. The server checks every value and names the allowed range when it refuses one.
- Saved profiles and the default of each model are in `visual-profiles.json` in the Ember data folder. Updates do not write there. A damaged file is reported and left as it is.
- A job uses the recommended values, then the profile, then the values given for that job. Its `spec.json` keeps the profile name and the exact values. With "New every time" it keeps the seed that was really used, so "Use these settings again" gives the same picture.
- A saved value that a later version no longer supports falls back to the recommended one.
- Wan samples with two models, each for half of the steps, so its number of steps is even.
- Tools: `list_visual_models` returns profiles and limits, `manage_visual_profiles` edits them, and the create tools take `profile` and `settings`. Deleting needs `confirm=true`; without it the tool returns the question to ask.
- LTX 2B, the older Z-Image Q5 and connected servers have fixed steps and guidance, so their profiles hold only size, shape, length and seed.

## Setup

The installer has one page for these engines. Nothing on it is ticked in a new installation. Ticking an engine turns on its feature. Updates keep the saved choice and everything that is installed.

Unattended: `--models qwen-image` or `--models wan-video`, together with the other model names. The word `all` does not include these two, because of their size. Stages are `visual-qwen-image` and `visual-wan-video`; each writes a receipt in `.tools/visual` with the folder it uses. A failed engine does not fail the setup.
