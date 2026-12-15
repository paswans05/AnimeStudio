<div align="center">
  <h1><sub><img src="docs/logo.png" alt="" width="36" height="36" /></sub> AnimeStudio</h1>
  <h2>Create animated videos, dubbing, and AI voices locally.</h2>
  <p>Turn a short prompt into storyboarded MP4 animations using built-in visual styles, then pair them with local voiceovers, cloning, dubbing, and narration.</p>
  <p>
    <a href="https://github.com/paswans05/AnimeStudio">Source</a> ·
    <a href="https://github.com/paswans05/AnimeStudio/releases">Releases</a> ·
    <a href="#get-started">Get started</a> ·
    <a href="#documentation">Docs</a> ·
    <a href="#contribute">Contribute</a> ·
    <a href="#sponsors">Sponsor</a>
  </p>
  <!-- README_LANGUAGES_START -->
  <a id="readme-languages"></a>
  <p><sub>
    <strong lang="en">🇬🇧 English</strong> · <a href="docs/readme/README_CN.md" lang="zh-CN">🇨🇳 简体中文</a> · <a href="docs/readme/README_JA.md" lang="ja">🇯🇵 日本語</a> · <a href="docs/readme/README_KO.md" lang="ko">🇰🇷 한국어</a> · <a href="docs/readme/README_RU.md" lang="ru">🇷🇺 Русский</a> · <a href="docs/readme/README_AR.md" lang="ar">🇸🇦 العربية</a> · <a href="docs/readme/README_DE.md" lang="de">🇩🇪 Deutsch</a> · <a href="docs/readme/README_ES.md" lang="es">🇪🇸 Español</a> · <a href="docs/readme/README_FR.md" lang="fr">🇫🇷 Français</a> · <a href="docs/readme/README_HI.md" lang="hi">🇮🇳 हिन्दी</a><br />
    <a href="docs/readme/README_ID.md" lang="id">🇮🇩 Bahasa Indonesia</a> · <a href="docs/readme/README_IT.md" lang="it">🇮🇹 Italiano</a> · <a href="docs/readme/README_NL.md" lang="nl">🇳🇱 Nederlands</a> · <a href="docs/readme/README_PL.md" lang="pl">🇵🇱 Polski</a> · <a href="docs/readme/README_PT.md" lang="pt">🇵🇹 Português</a> · <a href="docs/readme/README_TH.md" lang="th">🇹🇭 ไทย</a> · <a href="docs/readme/README_TR.md" lang="tr">🇹🇷 Türkçe</a> · <a href="docs/readme/README_TW.md" lang="zh-TW">🇹🇼 繁體中文</a> · <a href="docs/readme/README_UK.md" lang="uk">🇺🇦 Українська</a> · <a href="docs/readme/README_VI.md" lang="vi">🇻🇳 Tiếng Việt</a>
  </sub></p>
  <!-- README_LANGUAGES_END -->

  <p>
    <a href="https://github.com/paswans05/AnimeStudio/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/paswans05/AnimeStudio/ci.yml?branch=main&amp;style=flat-square&amp;label=build&amp;labelColor=27272a" alt="CI" /></a>
    <a href="https://github.com/paswans05/AnimeStudio/releases/latest"><img src="https://img.shields.io/github/v/release/paswans05/AnimeStudio?style=flat-square&amp;labelColor=27272a&amp;color=52525b" alt="Latest release" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-52525b?style=flat-square&amp;labelColor=27272a" alt="AGPL-3.0" /></a>
    <a href="https://supermetry.com"><img src="https://app.supermetry.com/px/zfjiv7psp4ed.svg?c=AnimeStudio" alt="views" /></a>
    <a href="https://discord.gg/xvetq26HP"><img src="https://img.shields.io/badge/Discord-Join%20the%20community-5865F2?style=flat-square&amp;logo=discord&amp;logoColor=white" alt="Join Discord" /></a>
    <a href="https://github.com/sponsors/paswans05"><img src="https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?style=flat-square&amp;logo=githubsponsors&amp;logoColor=white" alt="Sponsor on GitHub" /></a>
    <a href="https://github.com/paswans05/AnimeStudio/pulls"><img src="https://img.shields.io/badge/PRs-welcome-22c55e?style=flat-square&amp;labelColor=27272a" alt="PRs Welcome" /></a>
  </p>
  <br />
</div>

<p align="center">
  <a href="docs/media/electron/animestudio.mp4">
    <picture>
      <source media="(prefers-reduced-motion: reduce) and (max-width: 768px)" srcset="docs/media/electron/voice-cloning.webp" />
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/electron/voice-cloning.png" />
      <img src="docs/media/electron/animestudio.gif" alt="A tour of the app: voice cloning, voice design, dubbing, and model management" width="100%" />
    </picture>
  </a><br />
  <sub>Demo workspace · Default dark theme · <a href="docs/media/electron/animestudio.mp4">Watch the HD tour</a></sub>
</p>

<p align="center">
  <a href="#get-started"><img src="https://img.shields.io/badge/Get%20started-27272a?style=for-the-badge" alt="Get started" height="24" /></a>
</p>

## What you can do

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/media/electron/voice-cloning.png"><img src="docs/media/electron/voice-cloning.webp" alt="Voice cloning workspace with the bundled demo voice" width="100%" /></a><br />
      <strong><a href="docs/audio-quality.md">Voice cloning</a></strong><br />
      Turn a clean reference recording into speech in a familiar voice.
    </td>
    <td width="50%" valign="top">
      <a href="docs/media/electron/dubbing.png"><img src="docs/media/electron/dubbing.webp" alt="Video dubbing workspace" width="100%" /></a><br />
      <strong><a href="docs/electron-dubbing.md">Video dubbing</a></strong><br />
      Translate and dub videos with speech timed to the original.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/media/electron/voice-design.png"><img src="docs/media/electron/voice-design.webp" alt="Describe a voice in the voice design workspace" width="100%" /></a><br />
      <strong><a href="docs/electron-voice-design.md">Voice design</a></strong><br />
      Describe a voice in words and generate it.
    </td>
    <td width="50%" valign="top">
      <a href="docs/media/electron/models.png"><img src="docs/media/electron/models.webp" alt="Install and manage local speech models" width="100%" /></a><br />
      <strong><a href="docs/downloading-models.md">Local models</a></strong><br />
      Choose your engines and download only the models you need.
    </td>
  </tr>
</table>

<details>
<summary><strong>More screenshots</strong></summary>

<table>
  <tr>
    <td width="50%"><a href="docs/media/electron/overview.png"><img src="docs/media/electron/overview.webp" alt="Workspace overview" width="100%" /></a><br /><strong>Workspace overview</strong></td>
    <td width="50%"><a href="docs/media/electron/model-packs.png"><img src="docs/media/electron/model-packs.webp" alt="Model packs" width="100%" /></a><br /><strong>Model packs</strong></td>
  </tr>
</table>

</details>

- **Animate from a prompt** — Pick a visual style (Kurzgesagt, Vox Paper Collage, Low Poly 3D, Minecraft Voxel, 3D Map Route, Graph, Breakdown, and more), preview it, and render local MP4 videos with storyboard beats
- **Dictate & transcribe** — A floating dictation widget and local transcription
- **Narrate & batch** — Animate, audiobooks and queued jobs
- **Connect & automate** — Local API, MCP, reusable recipes and watch folders

Start with **AnimeStudio** (local animation rendering + k2-fsa/OmniVoice), or pick from dozens of other engines in the Model Manager. See the [features & engine catalog](docs/feature-catalog.md).

<p align="center"><a href="https://discord.gg/xvetq26HP"><img src="docs/assets/discord-community.svg" alt="Come say hello! Join us on Discord" height="64" /></a></p>

## Platforms

Use the source build in [Get started](#get-started) or platform installers below as releases are published.

Experimental [Windows ROCm setup](docs/install/windows-rocm.md) supports selected RDNA 2 RX 6000 GPUs with targets `gfx1030`, `gfx1031` or `gfx1032`; RX 6500 XT (`gfx1034`) is excluded. GPU transcription uses a CTranslate2 build with native
`gfx1031` kernels that this repository builds from upstream source and pins by
hash, and setup checks actual GPU kernel execution. RX 6700 XT tests also cover native Torch speech generation and
PyTorch Whisper. ROCm 10 faster-whisper uses a separate inference process to
preserve safe CPU selection and fallback. Other cards and workloads retain the qualification limits in the guide.
Performance presets validate changed engine selections in an offline child
process before saving them, preserving fallback when an installed runtime fails.

Choose your system, then expand an installation method.

Native GGUF engines additionally support engine-specific Vulkan acceleration on AMD, Intel and NVIDIA GPUs ([OmniVoice](docs/engines/omnivoice-gguf.md#vulkan-acceleration), [CosyVoice](docs/engines/cosyvoice-gguf.md)). OmniVoice GGUF selects its GPU and model size automatically on Windows and Linux. Vulkan discovery retries a stalled hidden probe with a native summary; Windows and Linux desktop builds fail rather than silently ship without their Vulkan module.

<a id="install-macos"></a>

<details>
<summary><img src="docs/assets/platforms/apple.svg" alt="" width="20" height="20" /> <strong>macOS</strong> · Homebrew · DMG · installer</summary>

<blockquote>

**Stable · Apple Silicon**<br />macOS 13.3+ · Apple Silicon: local engines with Metal (MPS).

<a href="https://github.com/debpalash/homebrew-tap"><img src="https://img.shields.io/badge/Homebrew-27272a?style=flat-square&amp;logo=homebrew&amp;logoColor=ffffff" alt="Homebrew" height="20" /></a>

```sh
brew tap debpalash/tap
brew trust --cask debpalash/tap/animestudio
brew install --cask debpalash/tap/animestudio
```

<details>
<summary>DMG</summary>

Download the DMG for your Mac, open it and drag AnimeStudio into Applications.

[Download](https://github.com/paswans05/AnimeStudio/releases/latest) · [Guide](docs/install/macos.md)

</details>

<details>
<summary>One-command installer</summary>

```sh
curl -fsSL https://animestudio.sh/install | sh
```

</details>

<details>
<summary>Intel Mac · remote backend · Limited</summary>

The app UI runs on Intel; connect it to a AnimeStudio backend on another computer.

[Guide](docs/install/macos.md)

</details>

> [!NOTE]
> On macOS, "AnimeStudio is damaged and can't be opened" means Gatekeeper blocked the app, not that the download is broken. See the [Gatekeeper fix](docs/install/macos.md#gatekeeper-quarantine).

</blockquote>

</details>

<a id="install-windows"></a>

<details>
<summary><img src="docs/assets/platforms/windows.svg" alt="" width="20" height="20" /> <strong>Windows</strong> · PowerShell · EXE</summary>

<blockquote>

**Stable · x64**<br />Windows 10/11 x64 · NVIDIA CUDA · AMD ROCm (opt-in) · CPU.

<a href="https://apps.microsoft.com/detail/9PDMFM4FG106"><img src="https://img.shields.io/badge/Microsoft%20Store-27272a?style=flat-square&amp;logo=microsoft&amp;logoColor=ffffff" alt="Microsoft Store" height="20" /></a>

```powershell
irm https://animestudio.sh/install.ps1 | iex
```

[Download the Windows installer](https://github.com/paswans05/AnimeStudio/releases/latest) · [Guide](docs/install/windows.md) · [AMD ROCm](docs/install/windows-rocm.md)

<details>
<summary>Windows on ARM · experimental</summary>

Native app UI; the x64 Python backend runs under emulation on the CPU.

[Download](https://github.com/paswans05/AnimeStudio/releases/latest) · [Guide](docs/install/windows.md)

</details>

</blockquote>

</details>

<a id="install-linux"></a>

<details open>
<summary><img src="docs/assets/platforms/linux.svg" alt="" width="20" height="20" /> <strong>Linux</strong> · AUR · Snap · DEB · AppImage · Nix</summary>

<blockquote>

**Stable · x64**<br />Linux x64 · NVIDIA CUDA · CPU · Vulkan for supported GGUF engines.

<details>
<summary>One-command installer</summary>

```sh
curl -fsSL https://animestudio.sh/install | sh
```

</details>

<details>
<summary>Arch / Manjaro / EndeavourOS · AUR</summary>

<a href="https://aur.archlinux.org/packages/animestudio-bin"><img src="https://img.shields.io/badge/AUR-1793d1?style=flat-square&amp;logo=archlinux&amp;logoColor=ffffff" alt="AUR" height="20" /></a>

```sh
yay -S animestudio-bin
```

Also available through `paru -S animestudio-bin`.

[Development sources](https://aur.archlinux.org/packages/animestudio-git) · `yay -S animestudio-git`

<details>
<summary>Build from AUR and install with pacman</summary>

```sh
sudo pacman -S --needed base-devel git
git clone https://aur.archlinux.org/animestudio-bin.git
cd animestudio-bin
makepkg -s
sudo pacman -U ./animestudio-bin-*.pkg.tar.zst
```

</details>

</details>

<details>
<summary>Ubuntu / Debian / Linux Mint · DEB</summary>

Download the `.deb` into the current folder, then install it:

[Download](https://github.com/paswans05/AnimeStudio/releases/latest)

```sh
sudo apt install ./AnimeStudio-*-linux-x64.deb
```

</details>

<details>
<summary>Snap · Ubuntu, Fedora, openSUSE and more</summary>

<a href="https://snapcraft.io/animestudio"><img src="https://img.shields.io/badge/Snap%20Store-27272a?style=flat-square&amp;logo=snapcraft&amp;logoColor=ffffff" alt="Snap Store" height="20" /></a>

With [snapd installed](https://snapcraft.io/docs/installing-snapd):

```sh
sudo snap install animestudio
```

To enable microphone access:

```sh
sudo snap connect animestudio:audio-record
```

</details>

<details>
<summary>Any Linux distribution · AppImage</summary>

Download the AppImage into the current folder, then launch it:

[Download](https://github.com/paswans05/AnimeStudio/releases/latest)

```sh
chmod +x AnimeStudio-*-linux-x64.AppImage
./AnimeStudio-*-linux-x64.AppImage
```

</details>

<details>
<summary>Nix / NixOS · source environment</summary>

Enter the repository’s FHS development environment, then run from source:

```sh
git clone https://github.com/paswans05/AnimeStudio.git
cd AnimeStudio
nix develop .#fhs
bun run dev
```

[Guide](docs/install/nix.md)

</details>

[Guide](docs/install/linux.md)

</blockquote>

</details>

<a id="install-docker"></a>

<details>
<summary><img src="docs/assets/platforms/docker.svg" alt="" width="20" height="20" /> <strong>Docker</strong> · GHCR · Docker Hub</summary>

<blockquote>

Stable images · CPU · NVIDIA CUDA · AMD ROCm.

<a href="https://github.com/paswans05/AnimeStudio/pkgs/container/animestudio"><img src="https://img.shields.io/badge/GHCR-27272a?style=flat-square&amp;logo=github&amp;logoColor=ffffff" alt="GHCR" height="20" /></a>

**Run locally on the CPU (Bash)**

```sh
export OMNIVOICE_API_KEY="$(openssl rand -hex 32)"
docker run -d --name omnivoice \
  -p 127.0.0.1:3900:3900 \
  -e OMNIVOICE_API_KEY \
  -e OMNIVOICE_DATA_DIR=/app/omnivoice_data \
  -v omnivoice-data:/app/omnivoice_data \
  ghcr.io/debpalash/animestudio:stable
printf 'API key: %s\n' "$OMNIVOICE_API_KEY"
```

Open http://localhost:3900 and use the API key printed below.

[NVIDIA, AMD ROCm and Compose instructions](docs/install/docker.md)

[Docker Hub mirror](https://hub.docker.com/r/palashdeb/omnivoice-studio): `palashdeb/omnivoice-studio:stable`

</blockquote>

</details>

<a id="install-android"></a>

<details>
<summary><img src="docs/assets/platforms/android.svg" alt="" width="20" height="20" /> <strong>Android</strong> · APK · Obtainium · F-Droid repository</summary>

<blockquote>

Android 10+ · Preview · On-device, offline after model download.

[Download APK](https://github.com/paswans05/AnimeStudio/releases/latest) · [Guide](docs/mobile.md#install)

<details>
<summary>F-Droid · AnimeStudio repository</summary>

Add this repository in an F-Droid-compatible client; verify the fingerprint in the guide.

```text
https://debpalash.github.io/AnimeStudio/fdroid/repo
```

[Guide](store/fdroid/README.md)

</details>

<details>
<summary>Obtainium · GitHub releases</summary>

Add this source in Obtainium, or import the provided configuration.

```text
https://github.com/paswans05/AnimeStudio
```

[Import configuration](https://debpalash.github.io/AnimeStudio/obtainium.json)

</details>

<details>
<summary>Install over USB with adb</summary>

```sh
adb install -r AnimeStudio-*-android.apk
```

</details>

</blockquote>

</details>

<a id="install-ios"></a>

<details>
<summary><img src="docs/assets/platforms/apple.svg" alt="" width="20" height="20" /> <strong>iPhone / iPad</strong> · App Store · IPA</summary>

<blockquote>

iOS / iPadOS 17+ · Preview · On-device, offline after model download.

Install from the App Store, or download the IPA and follow the signing and sideloading instructions.

[App Store](https://apps.apple.com/app/id6825961700) · [Download IPA](https://github.com/paswans05/AnimeStudio/releases/latest) · [Guide](docs/mobile.md#install)

</blockquote>

</details>

AnimeStudio does not yet publish release installers. Build from the source checkout below. The application remains usable on the CPU, just slower; native GGUF engines can also use Vulkan on AMD, Intel and NVIDIA GPUs ([OmniVoice](docs/engines/omnivoice-gguf.md#vulkan-acceleration), [CosyVoice](docs/engines/cosyvoice-gguf.md)).

## Get started

From the repository root, install the JavaScript dependencies and start the desktop app:

```bash
bun install --frozen-lockfile
bun run dev
```

`bun run dev` installs the JavaScript dependencies and, when using a supported
local backend, the Python dependencies before launching Electron. Run
`bun run setup:api` directly when you only need to rebuild the Python environment.

See [Electron setup](electron/README.md) for platform prerequisites and backend configuration.

## Documentation

[All guides](docs/README.md)

| Need             | Start here                                                                                                                                                                                                     |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Setup help       | [Troubleshooting](docs/install/troubleshooting.md) · [Model downloads](docs/downloading-models.md)                                                                                                             |
| Interface        | [Change the interface language](docs/electron-language-picker.md#change-the-interface-language) · 50 languages                                                                                                 |
| Guides           | [Multi-speaker dubbing](docs/dubbing/multi-speaker-guide.md) · [Expressive speech](docs/expressive-speech.md) · [Exporting dubs](docs/dubbing/export.md)                                                       |
| Models & quality | [Engine guides](docs/engines/README.md) · [whisper.cpp ASR](docs/engines/whisper-cpp.md) · [Benchmarks](docs/benchmarks.md)                                                                                    |
| Integrations     | [CLI](docs/install/script.md#terminal-command) · [Local API](docs/speech-platform.md) · [MCP](docs/mcp.md) · [Examples](examples/README.md)                                                                    |
| Phone apps       | [iOS and Android](docs/mobile.md)                                                                                                                                                                              |
| Development      | [Contributing](.github/CONTRIBUTING.md) ([sign the CLA](.github/CONTRIBUTING.md#contribution-licensing) before your first PR) · [Changelog](CHANGELOG.md) · [Code signing policy](docs/code-signing-policy.md) |

Agent skills: `npx skills add paswans05/AnimeStudio` (**animestudio** for audio work, **animestudio-maintainer** for the repo).

## Contribute

Contributions of all kinds are welcome — code, bug reports, UI polish, translations, and documentation.

- **Find an issue:** Browse [good first issues](https://github.com/paswans05/AnimeStudio/labels/good%20first%20issue) or [open issues](https://github.com/paswans05/AnimeStudio/issues)
- **Read the guide:** Check [CONTRIBUTING.md](.github/CONTRIBUTING.md) before opening a pull request
- **Translate:** Help improve any of the 50+ supported interface languages
- **Discuss ideas:** Join the community on [Discord](https://discord.gg/xvetq26HP)

## Sponsors

AnimeStudio is free, local-first, and open-source under AGPL-3.0. Sponsorships help fund development time, cross-platform builds, signing certificates, and test hardware.

<p>
  <a href="https://github.com/sponsors/paswans05"><img src="https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?style=for-the-badge&amp;logo=githubsponsors&amp;logoColor=white" alt="Sponsor on GitHub Sponsors" /></a>
</p>

- **Become a sponsor:** [GitHub Sponsors](https://github.com/sponsors/paswans05) · [Tiers &amp; benefits](SPONSORS.md)
- **Company / Logo placement:** [Open a sponsorship inquiry](https://github.com/paswans05/AnimeStudio/issues/new?template=sponsor.yml) or email [partner@animestudio.sh](mailto:partner@animestudio.sh)

## Team

### Core team

<table>
<tr>
<td align="center" width="200"><a href="https://github.com/paswans05"><img src="https://github.com/paswans05.png?size=160" width="80" height="80" alt="Sanjay Paswan"></a><br><b>Sanjay Paswan</b><br><sub>Creator and Core Team</sub><br><sub><a href="https://paswans05.dev">paswans.dev</a> · <a href="https://github.com/paswans05">GitHub</a> · <a href="https://x.com/unofficialsanju">X</a></sub></td>

<td align="center" width="200"><a href="https://github.com/mukul9897"><img src="https://github.com/mukul9897.png?size=160" width="80" height="80" alt="Mukul Sharma"></a><br><b>Mukul Sharma</b><br><sub>Core Team</sub><br><sub><a href="https://mukulsharma.dev">mukulsharma.dev</a> · <a href="https://github.com/mukul9897">GitHub</a> · <a href="https://x.com/MukulSh89889732">X</a></sub></td>

<td align="center" width="200"><a href="https://github.com/ps020291-blip"><img src="https://github.com/ps020291-blip.png?size=160" width="80" height="80" alt="Pushpendra Rathore"></a><br><b>Pushpendra Rathore</b><br><sub>Core Team</sub><br><sub><a href="https://pushpendrarathore.dev">pushpendrarathore.dev</a> · <a href="https://github.com/ps020291-blip">GitHub</a> · <a href="https://x.com/pushpendra_1990">X</a></sub></td>
</tr>
</table>

### Contributors

Thank you to everyone who sends code, reports, translations and ideas. [All contributors](https://github.com/paswans05/AnimeStudio/graphs/contributors) · [Contribute](.github/CONTRIBUTING.md)

## License & responsible use

[AGPL-3.0](LICENSE) covers the app, including commercial use under its terms. Model weights, voices and generated output have their own licences, which the Model Manager shows for each model ([inventory](docs/licensing/model-inventory.md)). Clone a voice only with its owner's permission. Details: [LICENSE-NOTICE.md](LICENSE-NOTICE.md).

## Community tutorials

<p align="center">
  
</p>

<p align="center"><a href="https://discord.gg/xvetq26HP"><img src="docs/assets/discord-community.svg" alt="Come say hello! Join us on Discord" height="64" /></a></p>

**Disclaimer**

AnimeStudio users are strictly prohibited from using it for unauthorized voice cloning, voice impersonation, fraud, scams, or any other illegal or unethical activities. All users shall ensure full compliance with applicable local laws, regulations, and ethical standards. The developers assume no liability for any misuse of AnimeStudio and advocate for responsible AI development and use, encouraging the community to uphold safety and ethical principles in AI research and applications.
