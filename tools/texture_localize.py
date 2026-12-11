"""Rebuild the six Russian UI raster textures at the exact original dimensions.

Run after texture_audit.py. Uses a locally installed pixel font only to render
pixels; font files are neither copied nor embedded in the resulting PNGs.
Every exported PNG has the original Unity Texture2D.name for hot replacement.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


TITLE = (178, 124, 100)
TUTORIAL = (142, 103, 74)
CONTROLS = (140, 101, 74)


def find_font() -> Path:
    options = (
        Path("C:/Windows/Fonts/MrPixel-RTLC.ttf"),
        Path("C:/Windows/Fonts/MrPixel.ttf"),
        Path("C:/Windows/Fonts/Fixedsys Excelsior.otf"),
    )
    for candidate in options:
        if candidate.exists():
            return candidate
    raise SystemExit("No Cyrillic-capable pixel font found; pass --font FONT_PATH")


def raster_text(text: str, font_path: Path, size: int, max_width: int, max_height: int) -> Image.Image:
    """Draw crisp binary-alpha glyphs sized for Unity's existing sprite bounds."""
    font = ImageFont.truetype(str(font_path), size)
    xy = font.getbbox(text)
    if not xy or xy[2] <= xy[0] or xy[3] <= xy[1]:
        raise ValueError(f"font rendered no glyphs for {text!r}")
    glyph = Image.new("L", (xy[2] - xy[0] + 2, xy[3] - xy[1] + 2), 0)
    ImageDraw.Draw(glyph).text((1 - xy[0], 1 - xy[1]), text, font=font, fill=255, stroke_width=0)
    bounds = glyph.getbbox()
    if not bounds:
        raise ValueError(f"font rendered transparent glyphs for {text!r}")
    glyph = glyph.crop(bounds)
    # Preserve the designed height; only compress horizontally to fit the UI.
    target_width = min(max_width, glyph.width)
    target_height = min(max_height, glyph.height)
    if (glyph.width, glyph.height) != (target_width, target_height):
        glyph = glyph.resize((target_width, target_height), Image.Resampling.NEAREST)
    # Masks in the source UI use hard, one-bit transparency.
    return glyph.point(lambda intensity: 255 if intensity >= 96 else 0)


def place(image: Image.Image, text: str, font: Path, fontsize: int, bounds: tuple[int, int, int, int],
          rgb: tuple[int, int, int], bold: bool = False) -> None:
    x0, y0, x1, y1 = bounds
    if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
        raise ValueError((image.size, bounds))
    glyph = raster_text(text, font, fontsize, x1 - x0, y1 - y0)
    if bold:
        glyph = glyph.filter(ImageFilter.MaxFilter(3))
    overlay = Image.new("RGBA", glyph.size, (*rgb, 0))
    overlay.putalpha(glyph)
    x = x0 + (x1 - x0 - glyph.width) // 2
    y = y0 + (y1 - y0 - glyph.height) // 2
    image.alpha_composite(overlay, dest=(x, y))


def text_texture(source: Image.Image, text: str, font: Path, fontsize: int) -> Image.Image:
    rgb = TITLE
    result = Image.new("RGBA", source.size, (*rgb, 0))
    place(result, text, font, fontsize, (1, 1, source.width - 1, source.height - 1), rgb)
    return result


def title_texture(source: Image.Image, font: Path) -> Image.Image:
    result = Image.new("RGBA", source.size, (*TITLE, 0))
    # Two distinct typographic lines follow the original layout and graphic tone.
    place(result, "ШЕСТЬ КОШЕК", font, 31, (2, 0, 137, 38), TITLE, bold=True)
    place(result, "И ТОТ СВЕТ", font, 34, (3, 42, 136, 80), TITLE, bold=True)
    return result


def drag_texture(source: Image.Image, font: Path) -> Image.Image:
    result = source.copy().convert("RGBA")
    pixels = result.load()
    # Keep both arrows, including their thin brown outlines. The middle "TO"
    # lives between the arrows, while DRAG and MOVE occupy the top/bottom.
    for y in range(result.height):
        for x in range(result.width):
            is_letter_region = y < 30 or y >= 50 or (28 <= x <= 62)
            if is_letter_region and pixels[x, y] == (*TUTORIAL, 255):
                pixels[x, y] = (*TUTORIAL, 0)
    place(result, "ДВИГАЙ", font, 21, (7, 11, 84, 30), TUTORIAL)
    place(result, "ЭКРАН", font, 23, (7, 52, 84, 69), TUTORIAL)
    return result


def controls_texture(source: Image.Image, font: Path) -> Image.Image:
    """Replace captions in 26 frames, retaining cursor/keys and empty atlas cells."""
    result = source.copy().convert("RGBA")
    pixels = result.load()
    cell_w, cell_h, columns, frame_count = 291, 39, 3, 26
    for frame_index in range(frame_count):
        ox = (frame_index % columns) * cell_w
        oy = (frame_index // columns) * cell_h
        # The original frame background is 179-alpha white, including under
        # the English lettering. Only erase the two English text regions.
        for left, right in ((72, 94), (168, 291)):
            for y in range(oy, oy + cell_h):
                for x in range(ox + left, ox + right):
                    r, g, b, alpha = pixels[x, y]
                    if r < 215 and g < 185 and b < 165 and alpha >= 200:
                        pixels[x, y] = (255, 255, 255, 179)
        place(result, "ИЛИ", font, 17, (ox + 72, oy + 9, ox + 94, oy + 30), CONTROLS)
        # Together with the left/right keys this is an imperative, complete
        # instruction; «ЭКРАН» alone made the previous runtime UI ungrammatical.
        place(result, "ЛИСТАЙ", font, 25,
              (ox + 168, oy + 9, ox + 290, oy + 30), CONTROLS)
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=Path("Textures/_audit"))
    ap.add_argument("--dest", type=Path, default=Path("Textures"))
    ap.add_argument("--font", type=Path, default=None)
    args = ap.parse_args()
    font = args.font or find_font()
    args.dest.mkdir(parents=True, exist_ok=True)
    assets = {
        "EXIT": ("sharedassets0.assets_3_EXIT.png", lambda im: text_texture(im, "ВЫХОД", font, 23)),
        "Play": ("sharedassets0.assets_6_Play.png", lambda im: text_texture(im, "ИГРАТЬ", font, 24)),
        "SixCatsUnder": ("sharedassets0.assets_4_SixCatsUnder.png", lambda im: title_texture(im, font)),
        "CONTINUE_": ("sharedassets1.assets_73_CONTINUE_.png", lambda im: text_texture(im, "ПРОДОЛЖИТЬ", font, 21)),
        "dragtomove": ("sharedassets1.assets_17_dragtomove.png", lambda im: drag_texture(im, font)),
        "controlsAnimation_291x39": ("sharedassets1.assets_43_controlsAnimation_291x39.png", lambda im: controls_texture(im, font)),
    }
    for name, (original_name, transform) in assets.items():
        src_path = args.source / original_name
        if not src_path.is_file():
            ap.error(f"missing exported original {src_path}; run texture_audit.py")
        src = Image.open(src_path).convert("RGBA")
        translated = transform(src)
        if translated.size != src.size:
            raise AssertionError(f"dimensions changed for {name}: {src.size} => {translated.size}")
        output = args.dest / (name + ".png")
        translated.save(output, optimize=True)
        print(f"{name}: {translated.width}x{translated.height}, {output}")


if __name__ == "__main__":
    main()
