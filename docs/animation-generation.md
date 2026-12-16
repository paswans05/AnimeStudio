# Animation generation

AnimeStudio includes a separate animation workspace. It keeps existing voice,
transcription, dubbing, and workflow features intact.

## What works

The style library presents 15 distinct styles from the 16 upstream skill
folders; `zach-3d-films` and `zach-d-films` are aliases for one style. Thirteen
styles currently use the upstream shared HTML-template renderer:

- Anthropic-style Animation
- Breakdown Animation
- Dan Koe Animation
- Graph Animation
- Kurzgesagt Animation
- Low Poly 3D
- 3D Map Route
- Minecraft Voxel Animation
- Minimalistic Graphics Animation
- PS2 Animation
- Roblox Animation
- Sims Animation
- Vox Paper Collage Animation

Stick Figure Animation and 3D Cartoon Explainer (Zach D. Films) are listed but
disabled. Their upstream folders contain example-specific shot engines rather
than builders compatible with the shared template interface. They need separate
adaptation and render tests before they can generate videos.

Each enabled style uses a fixed template. Download the optional Qwen2.5 1.5B
Instruct planner from Settings → Models → Script & Scene (also listed under
LLM) or point `ANIMESTUDIO_SCRIPT_SCENE_MODEL` at a local folder before
generating. Animate runs that model inside AnimeStudio to turn the prompt into
a short storyboard, scene script/narration, and template or visual prompts; it
does not use Ollama, another model server, or a remote provider. The backend
validates the result and does not execute model-generated code. Templates
animate only the content their fields support. They do not create arbitrary
characters, actions, or cinematography.

The Preview button renders a real MP4 from the selected template's sample
content and does not call an AI provider. Generated videos and storyboards are
available in project history; active jobs report live completion percentage and
planning/rendering/finalizing stage progress, support matching a target audio
duration (`target_duration`), and can be cancelled. Story Editor lines can also
attach or generate synchronized visuals alongside each narrator and display them
on a separate timeline video track.

## Local rendering requirements

Rendering uses the pinned HyperFrames CLI, bundled GSAP/Three.js assets, a
locally installed Chrome, Chromium, or Edge browser, and FFmpeg. The app does
not download browsers or run upstream install scripts. If a browser or FFmpeg
is missing, the renderer reports that requirement and does not claim a render
succeeded. HyperFrames uses screenshot capture instead of its experimental
fast-capture path for compatibility with current Chrome canvas behavior.
Animation jobs run on the local backend and completed files are stored in the
app data directory.

Prompts and model inference stay on the local machine. The planner is an
optional, explicit download in the model catalogue; without it, Animate asks
the user to download it rather than falling back to a network provider. Sample
previews use no language model. Optional voiceover and audio are not required
for video generation.

## Local video diffusion: Wan 2.1 (1.3B GGUF)

Animate also supports **Wan 2.1 (1.3B GGUF)** (`wan-2.1-1.3b-gguf`) as an
optional local 480p (`832x480`) video-diffusion backend alongside the
template-based HTML renderer:

- **Quantizations**: `Q4_K_M` (~4.8 GB, 6.0 GB VRAM recommended) and `Q5_K_M`
  (~5.0 GB, 6.5 GB VRAM recommended).
- **Required artifacts**:
  - `Wan2.1-T2V-1.3B-Q4_K_M.gguf` or `Wan2.1-T2V-1.3B-Q5_K_M.gguf`
  - `umt5_xxl_fp8_e4m3fn_scaled.safetensors` (umT5-XXL text encoder)
  - `wan_2.1_vae.safetensors` (Wan 2.1 VAE)
- **Local path**: Place the files under `<DATA_DIR>/models/wan-2.1-1.3b-gguf/` or
  set `ANIMESTUDIO_WAN_MODEL` to your local Wan 2.1 directory.
- **Compositing**: Raw 480p clips are scaled/padded, retimed when
  `target_duration` is provided, and optionally muxed with voiceover audio and
  captions via local FFmpeg. Use `POST /animation/wan/unload` to free VRAM/RAM
  after generation.

## Upstream attribution

Vendored templates and helper code are adapted from
[claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills)
at commit `e225238a715e5533c0c8f1579eb159a2b849760a`. Its MIT license is kept in
`backend/resources/animation/vendor/claude-animation-skills/LICENSE`. Font
files and their notices are retained in the vendored `kit/fonts` directory.
The bundled GSAP license header and HyperFrames/Three.js package notices remain
with their respective assets or packages.
