#!/usr/bin/env python3
"""Generate Android launcher and splash artwork from the canonical logo PNG."""
import argparse
import json
import runpy
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image

ANDROID = 'http://schemas.android.com/apk/res/android'
ET.register_namespace('android', ANDROID)


def android(**attrs):
    return {f'{{{ANDROID}}}{key}': str(value) for key, value in attrs.items()}


def generate(repository, output):
    contributors = runpy.run_path(str(repository / "scripts/prepare_mobile_contributors.py"))
    contributors["prepare_android_icons"](repository, output)
    tokens = json.loads((repository / 'mobile/contract/tokens.json').read_text())
    canvas = next(p for p in tokens['palettes'] if p['id'] == 'default')['colors'][tokens['defaultMode']]['canvas']
    logo = Image.open(repository / 'docs/logo.png').convert('RGBA')

    def save_image(image, name):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, format='PNG', optimize=True)

    def launcher_image(monochrome=False):
        size = 432
        mark = logo.resize((round(size * 0.6), round(size * 0.6)), Image.Resampling.LANCZOS)
        if monochrome:
            mark = Image.new('RGBA', mark.size, (255, 255, 255, 0))
            mark.putalpha(logo.resize(mark.size, Image.Resampling.LANCZOS).getchannel('A'))
        image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        image.alpha_composite(mark, ((size - mark.width) // 2, (size - mark.height) // 2))
        return image

    logo_path = output / 'drawable-nodpi/vs_logo.png'
    logo_path.parent.mkdir(parents=True, exist_ok=True)
    logo_path.write_bytes((repository / 'docs/logo.png').read_bytes())
    save_image(launcher_image(), 'drawable-nodpi/vs_launcher_foreground.png')
    save_image(launcher_image(monochrome=True), 'drawable-nodpi/vs_launcher_monochrome.png')

    def write(name, node):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.indent(node)
        ET.ElementTree(node).write(target, encoding='utf-8', xml_declaration=True)

    colors = ET.Element('resources')
    ET.SubElement(colors, 'color', {'name': 'vs_canvas'}).text = canvas
    write('values/brand_colors.xml', colors)

    background = ET.Element('shape', android(shape='rectangle'))
    ET.SubElement(background, 'solid', android(color='@color/vs_canvas'))
    write('drawable/vs_launcher_background.xml', background)

    icon = ET.Element('adaptive-icon')
    ET.SubElement(icon, 'background', android(drawable='@drawable/vs_launcher_background'))
    ET.SubElement(icon, 'foreground', android(drawable='@drawable/vs_launcher_foreground'))
    ET.SubElement(icon, 'monochrome', android(drawable='@drawable/vs_launcher_monochrome'))
    write('mipmap-anydpi/ic_launcher.xml', icon)

    splash = ET.Element('layer-list')
    ET.SubElement(splash, 'item', android(drawable='@color/vs_canvas'))
    ET.SubElement(splash, 'item', android(drawable='@drawable/vs_logo', gravity='center', width='96dp', height='96dp'))
    write('drawable/vs_splash.xml', splash)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    generate(Path(__file__).resolve().parents[3], args.output)
