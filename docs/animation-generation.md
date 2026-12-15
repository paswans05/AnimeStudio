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

Each enabled style uses a fixed template. On Generate, the app sends the prompt
to the currently configured AI provider after displaying which provider will
receive it. The provider returns a short storyboard and template fields; the
backend validates those fields and does not execute model-generated code.
Templates animate only the content their fields support. They do not create
arbitrary characters, actions, or cinematography.

The Preview button renders a real MP4 from the selected template's sample
content and does not call an AI provider. Generated videos and storyboards are
available in project history; active jobs report planning/rendering stages and
can be cancelled.

## Local rendering requirements

Rendering uses the pinned HyperFrames CLI, bundled GSAP/Three.js assets, a
locally installed Chrome, Chromium, or Edge browser, and FFmpeg. The app does
not download browsers or run upstream install scripts. If a browser or FFmpeg
is missing, the renderer reports that requirement and does not claim a render
succeeded. HyperFrames uses screenshot capture instead of its experimental
fast-capture path for compatibility with current Chrome canvas behavior.
Animation jobs run on the local backend and completed files are stored in the
app data directory.

The LLM request is the only generation step that sends the prompt outside the
local machine, and it goes only to the provider the user configured and
confirmed. Sample previews use no provider. Optional voiceover and audio are
not required for video generation.

## Upstream attribution

Vendored templates and helper code are adapted from
[claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills)
at commit `e225238a715e5533c0c8f1579eb159a2b849760a`. Its MIT license is kept in
`backend/resources/animation/vendor/claude-animation-skills/LICENSE`. Font
files and their notices are retained in the vendored `kit/fonts` directory.
The bundled GSAP license header and HyperFrames/Three.js package notices remain
with their respective assets or packages.
