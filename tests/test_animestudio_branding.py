"""AnimeStudio release-brand and source-launch contracts."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from packaging.version import Version


ROOT = Path(__file__).resolve().parents[1]
CURRENT_VERSION = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]


def test_current_version_is_in_lockstep_everywhere() -> None:
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert package["version"] == CURRENT_VERSION

    mirrors = {
        "pyproject.toml": r'(?m)^version = "([^"]+)"',
        "backend/core/version.py": r'(?m)^_FALLBACK_VERSION = "([^"]+)"',
    }
    for path, pattern in mirrors.items():
        match = re.search(pattern, (ROOT / path).read_text(encoding="utf-8"))
        assert match and match.group(1) == CURRENT_VERSION, path

    lock_contracts = {"uv.lock": r'name = "omnivoice"\s+version = "([^"]+)"'}
    for path, pattern in lock_contracts.items():
        match = re.search(pattern, (ROOT / path).read_text(encoding="utf-8"))
        # uv writes the PEP 440 form of a beta (0.5.9b1 for 0.5.9-beta.1).
        assert match and Version(match.group(1)) == Version(CURRENT_VERSION), path


def test_visible_brand_surfaces_say_animestudio() -> None:
    visible_files = ("electron/build/Info.plist", "electron/src/renderer/index.html")
    product_name = json.loads((ROOT / "config/app.json").read_text(encoding="utf-8"))["productName"]
    assert product_name == "AnimeStudio"
    for path in visible_files:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "__APP_PRODUCT_NAME__" in text, path
        assert "OmniVoice needs" not in text, path
        assert "OmniVoice may" not in text, path
        assert "OmniVoice Gallery" not in text, path

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "**AnimeStudio** (default, powered by k2-fsa/OmniVoice)" in readme
    assert "**OmniVoice** (default)" not in readme


def test_primary_logo_svgs_embed_the_provided_image() -> None:
    import base64

    source = (ROOT / "docs/logo-source.png").read_bytes()
    encoded = base64.b64encode(source).decode("ascii")
    for path in (
        "docs/logo.svg",
        "electron/public/favicon.svg",
        "electron/src/shared/assets/integrations/animestudio.svg",
        "mobile/ios/AnimeStudio/AppIcon.svg",
    ):
        svg = (ROOT / path).read_text(encoding="utf-8")
        assert f"data:image/png;base64,{encoded}" in svg, path
    app_icon = (ROOT / "mobile/ios/AnimeStudio/AppIcon.svg").read_text(encoding="utf-8")
    assert '#090D2A' in app_icon


def test_macos_icns_is_regenerated_as_a_valid_icon() -> None:
    from PIL import Image

    with Image.open(ROOT / "electron/build/icons/icon.icns") as icon:
        assert icon.format == "ICNS"
        assert icon.size == (1024, 1024)


def test_social_card_uses_the_new_logo_on_brand_background() -> None:
    from PIL import Image

    with Image.open(ROOT / "electron/public/social/animestudio.jpg") as image:
        assert image.size == (400, 400)
        assert image.getpixel((0, 0)) == (9, 13, 42)
        assert image.getpixel((200, 200)) != (9, 13, 42)


def test_raster_icons_have_no_black_band() -> None:
    from PIL import Image

    # Regenerated from the supplied image embedded in docs/logo.svg.
    for name in ("docs/logo.png", "docs/logo-256.png", "electron/build/icons/icon.png", "electron/build/icons/32x32.png"):
        icon = Image.open(ROOT / name).convert("RGBA")
        width, height = icon.size
        assert icon.getpixel((width // 2, int(height * 0.53)))[:3] != (0, 0, 0), name


def test_android_artwork_uses_the_supplied_logo_and_its_alpha_mask(tmp_path: Path) -> None:
    import runpy
    from PIL import Image, ImageChops

    generator = runpy.run_path(str(ROOT / "mobile/android/scripts/generate_brand_resources.py"))
    generator["generate"](ROOT, tmp_path)
    canonical = Image.open(ROOT / "docs/logo.png").convert("RGBA")
    logo = Image.open(tmp_path / "drawable-nodpi/vs_logo.png").convert("RGBA")
    assert ImageChops.difference(canonical, logo).getbbox() is None

    foreground = Image.open(tmp_path / "drawable-nodpi/vs_launcher_foreground.png").convert("RGBA")
    monochrome = Image.open(tmp_path / "drawable-nodpi/vs_launcher_monochrome.png").convert("RGBA")
    assert foreground.size == monochrome.size == (432, 432)
    assert ImageChops.difference(foreground.getchannel("A"), monochrome.getchannel("A")).getbbox() is None
    assert all(pixel[:3] == (255, 255, 255) for pixel in monochrome.getdata() if pixel[3])


@pytest.mark.parametrize("event", ("push", "pull_request"))
def test_canonical_logo_changes_run_mobile_builds(event: str) -> None:
    from fnmatch import fnmatchcase

    import yaml

    workflow = yaml.load((ROOT / ".github/workflows/mobile.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert any(fnmatchcase("docs/logo.svg", pattern) for pattern in workflow["on"][event]["paths"])


def test_python_package_metadata_points_to_animestudio() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'Homepage = "https://github.com/paswans05/AnimeStudio"' in pyproject
    assert 'Repository = "https://github.com/paswans05/AnimeStudio"' in pyproject
    assert '"Upstream TTS Model" = "https://github.com/k2-fsa/OmniVoice"' in pyproject


def test_engine_help_names_the_app_not_the_upstream_model() -> None:
    paths = (
        "backend/engines/confucius4/__init__.py",
        "backend/engines/confucius4/bootstrap.py",
        "backend/engines/dots_tts/__init__.py",
        "backend/engines/dots_tts/bootstrap.py",
        "backend/engines/indextts/__init__.py",
        "backend/engines/ming_tts/__init__.py",
        "backend/engines/ming_tts/bootstrap.py",
        "backend/engines/indextts/bootstrap.py",
        "backend/engines/moss_tts_v15/__init__.py",
        "backend/engines/moss_tts_v15/bootstrap.py",
    )
    stale_help = re.compile(r"(?:restart|reinstall|re-launch|Run) OmniVoice")
    for path in paths:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert not stale_help.search(text), path


def test_compatibility_identifiers_stay_stable() -> None:
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert package["name"] == "omnivoice-studio-monorepo"
    assert 'name = "omnivoice"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    app_config = json.loads((ROOT / "config/app.json").read_text(encoding="utf-8"))
    assert app_config["appId"] == "com.animestudio.desktop"


def test_active_source_launch_is_electron_and_web_ports_clean_quietly() -> None:
    scripts = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["scripts"]
    assert scripts["dev"] == "bun run --cwd electron dev"
    assert not any("tauri" in name for name in scripts)
    command = scripts["predev:web"]
    assert command.endswith("bun scripts/clear-dev-ports.mjs")
    assert "|| true" not in command


def test_electron_launch_preserves_an_existing_backend():
    scripts = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["scripts"]
    for name in ("predev", "predesktop"):
        assert "clear-dev-ports" not in scripts[name]
        assert "desktop-runtime-preflight" not in scripts[name]
    assert scripts["dev"] == "bun run --cwd electron dev"
    assert scripts["desktop-prod:run"] == "bun run start"
    assert scripts["start"] == "bun run --cwd electron start"


def test_android_launcher_uses_logo_layers_and_the_shared_canvas(tmp_path: Path) -> None:
    import runpy
    import xml.etree.ElementTree as ET

    runpy.run_path(str(ROOT / "mobile/android/scripts/generate_brand_resources.py"))["generate"](ROOT, tmp_path)
    android = "{http://schemas.android.com/apk/res/android}"
    icon = ET.parse(tmp_path / "mipmap-anydpi/ic_launcher.xml").getroot()
    assert icon.find("background").get(android + "drawable") == "@drawable/vs_launcher_background"
    assert icon.find("foreground").get(android + "drawable") == "@drawable/vs_launcher_foreground"
    assert icon.find("monochrome").get(android + "drawable") == "@drawable/vs_launcher_monochrome"
    background = ET.parse(tmp_path / "drawable/vs_launcher_background.xml").getroot()
    assert background.find("solid").get(android + "color") == "@color/vs_canvas"
    colors = ET.parse(tmp_path / "values/brand_colors.xml").getroot()
    assert colors.find("color").get("name") == "vs_canvas"
    splash = (ROOT / "mobile/android/app/src/main/res/values-v31/styles.xml").read_text(encoding="utf-8")
    assert ">@mipmap/ic_launcher<" in splash


def test_play_icon_is_the_full_bleed_ios_icon() -> None:
    from PIL import Image, ImageChops

    play = Image.open(ROOT / "store/google-play/icon-512.png").convert("RGB")
    ios = Image.open(ROOT / "mobile/ios/AnimeStudio/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png")
    expected = ios.convert("RGB").resize(play.size, Image.LANCZOS)
    # Both stores mask a full-bleed square; a framed tile would show as an icon inside an icon.
    assert max(channel for band in ImageChops.difference(play, expected).getextrema() for channel in band) <= 8


def test_android_brand_generator_needs_only_the_canonical_logo_png(tmp_path: Path) -> None:
    import runpy
    import shutil

    generator = runpy.run_path(str(ROOT / "mobile/android/scripts/generate_brand_resources.py"))
    for rel in ("docs/logo.png", "mobile/contract/tokens.json", "scripts/prepare_mobile_contributors.py",
                "electron/src/renderer/src/components/brand-icons.tsx"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    generator["generate"](tmp_path, tmp_path / "out")
    assert (tmp_path / "out/drawable-nodpi/vs_logo.png").read_bytes() == (tmp_path / "docs/logo.png").read_bytes()
