#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=12.1.0", "resvg-py==0.5.0"]
# ///
"""Regenerate app icons and embedded marks from docs/logo-source.png.

Run after changing the artwork: uv run scripts/render_brand_icons.py
"""
import io
import base64
import pathlib

import resvg_py
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/logo.svg"
SOURCE_PNG = ROOT / "docs/logo-source.png"
ICONS = ROOT / "electron/build/icons"
IOS_ICON = ROOT / "mobile/ios/AnimeStudio/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
IOS_ICON_SVG = ROOT / "mobile/ios/AnimeStudio/AppIcon.svg"
ICO_SIZES = [16, 24, 32, 48, 64, 256]
RECORDING = (0xEF, 0x44, 0x44, 255)
IOS_BACKGROUND = "#090D2A"


def rasterize(svg):
    png = resvg_py.svg_to_bytes(svg_string=svg.read_text(), width=1024, height=1024)
    return Image.open(io.BytesIO(bytes(png))).convert("RGBA")


def embedded_image(image_data, *, title, description, background=None, image_inset=0):
    encoded = base64.b64encode(image_data).decode("ascii")
    backdrop = f'<rect width="768" height="768" fill="{background}"/>' if background else ""
    image_size = 768 - 2 * image_inset
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="768" height="768" viewBox="0 0 768 768" role="img" aria-labelledby="title description">
  <title id="title">{title}</title>
  <desc id="description">{description}</desc>
  {backdrop}
  <image x="{image_inset}" y="{image_inset}" width="{image_size}" height="{image_size}" href="data:image/png;base64,{encoded}" preserveAspectRatio="xMidYMid meet"/>
</svg>
"""


def tray_svg(image_data, recording=False):
    encoded = base64.b64encode(image_data).decode("ascii")
    dot = '<circle cx="640" cy="640" r="92" fill="#000"/>' if recording else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 768 768">
  <image width="768" height="768" href="data:image/png;base64,{encoded}" preserveAspectRatio="xMidYMid meet"/>
  {dot}
</svg>
"""


def scaled(master, size):
    return master.resize((size, size), Image.LANCZOS)


def macos_master(master):
    # Apple's icon grid: the tile spans the centred 824 px of a 1024 px canvas,
    # so the icon matches other apps in the Dock, Launchpad and Finder (#2744).
    # The logo carries its own margin, so fit its visible tile, not the canvas.
    tile = master.crop(master.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox())
    canvas = Image.new("RGBA", master.size, (0, 0, 0, 0))
    body = round(master.width * 824 / 1024)
    tile = tile.resize((body, body), Image.LANCZOS)
    offset = (master.width - body) // 2
    canvas.paste(tile, (offset, offset))
    return canvas


def recording(master):
    icon = scaled(master, 128)
    ImageDraw.Draw(icon).ellipse((84, 84, 124, 124), fill=RECORDING, outline=(255, 255, 255, 255), width=4)
    return icon.resize((32, 32), Image.LANCZOS)


def main():
    ICONS.mkdir(parents=True, exist_ok=True)
    source_data = SOURCE_PNG.read_bytes()
    SOURCE.write_text(
        embedded_image(
            source_data,
            title="AnimeStudio",
            description="Glossy cyan, blue and violet play-cube logo.",
        ),
        encoding="utf-8",
    )
    (ROOT / "electron/public/favicon.svg").write_text(
        embedded_image(
            source_data,
            title="AnimeStudio",
            description="Glossy cyan, blue and violet play-cube logo.",
        ),
        encoding="utf-8",
    )
    (ROOT / "electron/src/shared/assets/integrations/animestudio.svg").write_text(
        embedded_image(
            source_data,
            title="AnimeStudio",
            description="Glossy cyan, blue and violet play-cube logo.",
        ),
        encoding="utf-8",
    )
    social_card = Image.new("RGB", (400, 400), tuple(int(IOS_BACKGROUND[i:i + 2], 16) for i in (1, 3, 5)))
    source_image = Image.open(io.BytesIO(source_data)).convert("RGBA")
    social_logo = source_image.resize((320, 320), Image.LANCZOS)
    social_card.paste(social_logo, (40, 40), social_logo)
    social_card.save(ROOT / "electron/public/social/animestudio.jpg", quality=95, optimize=True)
    IOS_ICON_SVG.write_text(
        embedded_image(
            source_data,
            title="AnimeStudio",
            description="Glossy cyan, blue and violet play-cube logo on a midnight-blue background.",
            background=IOS_BACKGROUND,
            image_inset=34,
        ),
        encoding="utf-8",
    )
    mono = Image.new("RGBA", source_image.size, (255, 255, 255, 0))
    mono.putalpha(source_image.getchannel("A"))
    mono_bytes = io.BytesIO()
    mono.save(mono_bytes, format="PNG", optimize=True)
    (ICONS / "trayTemplate.svg").write_text(tray_svg(mono_bytes.getvalue()), encoding="utf-8")
    (ICONS / "trayRecordingTemplate.svg").write_text(
        tray_svg(mono_bytes.getvalue(), recording=True), encoding="utf-8"
    )

    master = rasterize(SOURCE)
    scaled(master, 512).save(ROOT / "docs/logo.png")
    scaled(master, 256).save(ROOT / "docs/logo-256.png")
    scaled(master, 512).save(ICONS / "icon.png")
    scaled(master, 32).save(ICONS / "32x32.png")
    mac = macos_master(master)
    scaled(mac, 512).save(ICONS / "icon-macos.png")
    recording(master).save(ICONS / "tray-recording.png")
    master.save(ICONS / "icon.ico", sizes=[(size, size) for size in ICO_SIZES])
    app_icon = Image.new("RGB", (1024, 1024), IOS_BACKGROUND)
    foreground = master.resize((900, 900), Image.LANCZOS)
    app_icon.paste(foreground, (62, 62), foreground)
    app_icon.save(IOS_ICON, optimize=True)
    icns = scaled(mac, 1024)
    icns.save(
        ICONS / "icon.icns",
        format="ICNS",
        append_images=[scaled(mac, size) for size in (32, 64, 128, 256, 512)],
    )


if __name__ == "__main__":
    main()
