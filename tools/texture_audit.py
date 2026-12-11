"""Read-only inventory of Unity textures, sprites, and text-bearing assets.

Usage:
    python tools/texture_audit.py GAME_DATA_DIR [--output Textures/_audit]

This utility never writes inside GAME_DATA_DIR. The contact sheets are for
human review; the JSON manifest records the original Unity object identities.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import UnityPy
from PIL import Image, ImageDraw, ImageFont, ImageOps


ASSET_FILES = (
    "globalgamemanagers.assets",
    "resources.assets",
    "sharedassets0.assets",
    "sharedassets1.assets",
    "sharedassets2.assets",
    "level0",
    "level1",
    "level2",
)
IMAGE_EXPORTS = {
    "EXIT", "SixCatsUnder", "TitleScreen_bg", "Play", "dragtomove",
    "controlsAnimation_291x39", "CONTINUE_", "CreditsText",
    "room", "TV_1_cartoons_25x19", "TV_2_animal_41x29", "TV_3_food_25x19",
    "dialoguebox", "VCR_OSD_MONO_1 Atlas",
}


def contact_sheet(images: list[tuple[str, Image.Image]], dest: Path, columns: int = 4) -> None:
    """Export labeled image grid without modifying source pixel data."""
    width, height, margin, header = 340, 222, 12, 44
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * width, rows * height), (31, 33, 38))
    draw = ImageDraw.Draw(sheet)
    for i, (name, original) in enumerate(images):
        x, y = (i % columns) * width, (i // columns) * height
        preview = ImageOps.contain(original.convert("RGBA"), (width - 2 * margin, height - header - margin))
        # Checkerboard helps spot transparency and white-on-transparent lettering.
        tile = Image.new("RGB", (width - 2 * margin, height - header - margin), (191, 191, 191))
        check = ImageDraw.Draw(tile)
        for cy in range(0, tile.height, 18):
            for cx in range(0, tile.width, 18):
                if (cx // 18 + cy // 18) % 2:
                    check.rectangle((cx, cy, cx + 17, cy + 17), fill=(222, 222, 222))
        tile.paste(preview, ((tile.width - preview.width) // 2, (tile.height - preview.height) // 2), preview)
        sheet.paste(tile, (x + margin, y + header))
        draw.text((x + margin, y + 5), name[:40], fill=(245, 245, 245))
        draw.text((x + margin, y + 22), f"{original.width} x {original.height}", fill=(170, 170, 170))
    sheet.save(dest, optimize=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("game_data", type=Path, help="Unity *_Data directory")
    ap.add_argument("--output", type=Path, default=Path("Textures/_audit"))
    args = ap.parse_args()
    if not (args.game_data / "globalgamemanagers.assets").is_file():
        ap.error(f"not a Unity game data directory: {args.game_data}")
    args.output.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, object] = {"game_data": str(args.game_data), "assets": [], "textures": [], "sprites": [], "text_assets": []}
    for filename in ASSET_FILES:
        source = args.game_data / filename
        if not source.exists():
            continue
        env = UnityPy.load(str(source))
        classes = Counter(obj.type.name for obj in env.objects)
        manifest["assets"].append({"file": filename, "classes": dict(classes)})
        samples: list[tuple[str, Image.Image]] = []
        for obj in env.objects:
            kind = obj.type.name
            if kind not in {"Texture2D", "Sprite", "TextAsset"}:
                continue
            try:
                name = obj.peek_name() or f"unnamed_{obj.path_id}"
            except Exception:
                name = f"unreadable_{obj.path_id}"
            basic = {"file": filename, "path_id": obj.path_id, "name": name}
            if kind == "Sprite":
                manifest["sprites"].append(basic)
            elif kind == "TextAsset":
                manifest["text_assets"].append(basic)
            else:
                try:
                    data = obj.read()
                    basic.update(width=int(data.m_Width), height=int(data.m_Height), format=str(data.m_TextureFormat))
                    im = data.image.convert("RGBA")
                    samples.append((f"{obj.path_id} {name}", im))
                    basic["has_alpha"] = im.getchannel("A").getextrema()[0] < 255
                    if name in IMAGE_EXPORTS:
                        save_path = args.output / f"{filename}_{obj.path_id}_{name}.png"
                        im.save(save_path, optimize=True)
                        basic["preview"] = str(save_path)
                except Exception as exc:
                    basic["error"] = f"{type(exc).__name__}: {exc}"
                manifest["textures"].append(basic)
        for page, offset in enumerate(range(0, len(samples), 28), start=1):
            contact_sheet(samples[offset : offset + 28], args.output / f"contact_{filename}_{page}.png")
        print(f"{filename}: {classes['Texture2D']} textures, {classes['Sprite']} sprites, "
              f"{classes['TextAsset']} text assets, {len(samples)} previewed")

    manifest_path = args.output / "asset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {manifest_path}; {len(manifest['textures'])} textures / {len(manifest['sprites'])} sprites")


if __name__ == "__main__":
    main()
