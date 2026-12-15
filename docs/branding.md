# AnimeStudio brand

AnimeStudio uses the glossy cyan, blue and violet play-cube image supplied for
the community rebrand. The product voice is clear, calm, and direct.

## Assets

| Surface | Source |
|---|---|
| Original artwork | `docs/logo-source.png` |
| Primary scalable mark | `docs/logo.svg` (self-contained SVG embedding the original artwork) |
| README mark | `docs/logo.png` and `docs/logo-256.png` |
| Browser icon | `electron/public/favicon.svg` |
| Social preview image | `electron/public/social/animestudio.jpg` |
| Integration directory mark | `electron/src/shared/assets/integrations/animestudio.svg` |
| Desktop/platform icons | `electron/build/icons/` |
| iOS App Store icon | `mobile/ios/AnimeStudio/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png` |
| Android launcher and splash | Generated `drawable-nodpi` images from `docs/logo.png` |
| Store listing icons | Generated from the iOS app icon by `scripts/create_google_play_assets.py` |
| macOS menu-bar templates | `electron/build/icons/trayTemplate.svg` and `trayRecordingTemplate.svg` |
| Electron sidebar and browser icon | `electron/public/favicon.svg` via `electron/src/renderer/src/lib/brand.ts` |
| Sidebar/launchpad artwork | `electron/public/signal-field.webp` |
| macOS DMG window background | `electron/build/dmg/background.svg` |

Regenerate the self-contained SVGs, README/browser/desktop icons, integration
directory mark and iOS app icon from the original artwork after changing it:

```sh
uv run scripts/render_brand_icons.py
```

It renders the canonical artwork into the README PNGs and desktop icons, makes
monochrome macOS tray templates from the logo's alpha channel, and creates the
opaque iOS icon on a midnight-blue field. It generates every icon format,
including `icon.icns`, on all supported platforms. Then run the Electron
packaging contract and `uv run scripts/create_google_play_assets.py` to refresh
store artwork.

The DMG install window uses the brand palette on the dark plum tile, with one
headline and one footer line. After editing its SVG, re-render the 1x and 2x
PNGs on macOS (needs `rsvg-convert`) with `bun run --cwd electron
dmg:background`. Keep its icon slots in step with the `dmg` block in
`electron/electron-builder.config.mjs`; `electron/tests/dmg-window.test.mjs`
checks the sizes, slots and title.

App icons can look grey on macOS 26 and later when **System Settings →
Appearance → Icon & widget style** is Clear or Tinted. macOS applies that style
to every app, Safari included; with the default style the ICNS shows in colour.

Android generates its adaptive foreground, themed monochrome layer and splash
logo from `docs/logo.png` with `mobile/android/scripts/generate_brand_resources.py`.
The original logo's alpha mask supplies the themed monochrome icon; the shared
canvas token supplies the adaptive background.

macOS artwork (`icon.icns` and `icon-macos.png`) keeps Apple's icon grid: the tile
spans the centred 824 px of a 1024 px canvas, so it matches other apps in the Dock,
Launchpad and Finder. `tests/test_macos_icon_grid.py` checks it.

Use `electron/src/renderer/src/lib/brand.ts` in React and the canonical SVG or
PNG source elsewhere. Do not redraw or approximate the logo.

## Palette

| Role | Color |
|---|---|
| Logo artwork | Continuous cyan, blue and violet gradient in `docs/logo-source.png` |
| iOS app-icon field | `#090D2A` |

The app's existing interface palette is unchanged. Do not put text over the
logo or add another enclosing shape.

## Name and copy

- Product name: **AnimeStudio**—one word, capital V and S.
- Voice: concise, professional, warm, and direct.
- Promise: local-first creation without a subscription or usage meter.
- Avoid absolute privacy claims: network-backed engines, downloads, analytics,
  and cloud integrations are explicit opt-ins, not nonexistent.
- Attribute the bundled default model as **k2-fsa/OmniVoice** where model lineage
  matters. OmniVoice is an upstream model/runtime name, not the product name.

## Compatibility names

The rebrand must not break existing installations. Keep these identifiers until
a separately tested migration exists:

- `omnivoice` Python imports and package name
- `omnivoice-studio` binary/package, Docker Hub path, and legacy GHCR alias
- `OMNIVOICE_*` environment variables and `X-OmniVoice-*` API headers
- existing OmniVoice data/cache directories and uninstall aliases
- upstream repositories, model IDs, classes, and engine IDs

Visible copy can explain those compatibility names, but must not silently rename
them on disk or over the wire.

Electron uses the shared multi-resolution ICO for Windows window/taskbar and tray
icons, the shared PNG for Linux runtime icons, `icon-macos.png` for the macOS Dock at
runtime, and the ICNS for the macOS bundle. The macOS menu bar uses monochrome template
images so the system can tint the logo's alpha silhouette for the current
appearance; its recording state adds a monochrome dot. Windows and Linux keep the color
tray artwork. The tray icon restores the window; closing the app retains its existing
quit behavior. Installed executable icons are applied when building the installer.
