"""Detect localized pixels hidden by ORIGINAL tight Sprite geometry.

Unity Sprite render meshes are serialized separately from Texture2D pixels.
ImageConversion.LoadImage modifies the texture but does not rebuild its Sprite
triangles. A replacement glyph outside an old tight mesh remains invisible.
This program analyses mesh triangles and renders bright QA overlays. It does
not edit any original game files.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
import UnityPy
from PIL import Image, ImageDraw


SRC = {
    "SixCatsUnder": ("sharedassets0.assets", "sharedassets0.assets_4_SixCatsUnder.png"),
    "dragtomove": ("sharedassets1.assets", "sharedassets1.assets_17_dragtomove.png"),
}
FULL_RECT = {
    "Play": ("sharedassets0.assets", 6, "sharedassets0.assets_6_Play.png"),
    "EXIT": ("sharedassets0.assets", 3, "sharedassets0.assets_3_EXIT.png"),
    "CONTINUE_": ("sharedassets1.assets", 73, "sharedassets1.assets_73_CONTINUE_.png"),
    "controlsAnimation_291x39": (
        "sharedassets1.assets", 43, "sharedassets1.assets_43_controlsAnimation_291x39.png"
    ),
}
SCALE = 4


def sprite_mesh_mask(sprite, original: Image.Image) -> np.ndarray:
    """Union of all original Sprite triangles, with 1-pixel edge tolerance."""
    data = sprite.m_RD.m_VertexData
    count = int(data.m_VertexCount)
    # Unity 2019: stream 0 position=float32x3 at byte-offset 0, stride 12.
    assert data.m_Channels[0].dimension == 3 and data.m_Channels[0].format == 0
    positions = [struct.unpack_from("<fff", data.m_DataSize, 12 * i) for i in range(count)]
    index_data = sprite.m_RD.m_IndexBuffer
    index_list = struct.unpack_from("<" + "H" * (len(index_data) // 2), bytes(index_data))
    # Unity stores mesh vertices in world units. The title logo has 139
    # pixels per unit, whereas the gameplay hint has 1 pixel per unit.
    assert sprite.m_PixelsToUnits > 0
    assert math.isclose(sprite.m_Pivot.x, 0.5) and math.isclose(sprite.m_Pivot.y, 0.5)
    rendered = Image.new("L", (original.width * SCALE, original.height * SCALE), 0)
    pen = ImageDraw.Draw(rendered)
    for submesh in sprite.m_RD.m_SubMeshes:
        assert submesh.topology == 0
        first = int(submesh.firstByte) // 2
        indices = index_list[first:first + int(submesh.indexCount)]
        assert len(indices) % 3 == 0
        for i in range(0, len(indices), 3):
            points = []
            for idx in indices[i:i+3]:
                # Sprite positions are relative to the pivot (local units).
                x, y, _ = positions[idx]
                points.append(((x * sprite.m_PixelsToUnits + sprite.m_Rect.width * 0.5) * SCALE,
                               (sprite.m_Rect.height * 0.5 - y * sprite.m_PixelsToUnits) * SCALE))
            pen.polygon(points, fill=255)
    # Any triangle touching the source pixel counts as visible: conservative
    # wrt clipping and reliable for ranking substantial lost letter coverage.
    pixels = np.asarray(rendered.resize(original.size, Image.Resampling.BOX)) > 0
    return pixels


def write_controls_all_frames_preview(source: Image.Image, translated: Image.Image, target: Path) -> None:
    """Show every animated 291x39 frame beside its Russian replacement."""
    zoom, frame_w, frame_h, gutter = 2, 291, 39, 20
    stride = frame_h * zoom + gutter
    sheet = Image.new("RGB", (frame_w * zoom * 2 + 36, stride * 26), (45, 45, 47))
    pen = ImageDraw.Draw(sheet)
    for frame_index in range(26):
        sx, sy = frame_index % 3 * frame_w, frame_index // 3 * frame_h
        for column, atlas in enumerate((source, translated)):
            frame = atlas.crop((sx, sy, sx + frame_w, sy + frame_h)).convert("RGBA")
            background = Image.new("RGBA", frame.size, (245, 241, 238, 255))
            merged = Image.alpha_composite(background, frame).convert("RGB")
            sheet.paste(merged.resize((frame_w * zoom, frame_h * zoom), Image.Resampling.NEAREST),
                        (column * (frame_w * zoom + 36), frame_index * stride + gutter))
        pen.text((4, frame_index * stride + 2), f"frame {frame_index:02d}", fill=(240, 240, 240))
        pen.text((frame_w * zoom + 40, frame_index * stride + 2), "RU", fill=(240, 240, 240))
    sheet.save(target, optimize=True)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    audit = root / "Textures" / "_audit"
    manifest = json.loads((audit / "asset_manifest.json").read_text(encoding="utf-8"))
    data_root = Path(manifest["game_data"])
    metrics: dict[str, dict] = {}
    for name, (file, raw_name) in SRC.items():
        env = UnityPy.load(str(data_root / file))
        sprite_obj = next(o for o in env.objects if o.type.name == "Sprite" and o.peek_name() == name)
        sprite = sprite_obj.read(check_read=False)
        before = Image.open(audit / raw_name).convert("RGBA")
        after = Image.open(root / "Textures" / (name + ".png")).convert("RGBA")
        assert before.size == after.size
        mesh = sprite_mesh_mask(sprite, before)
        old_a = np.asarray(before.getchannel("A")) > 0
        new_a = np.asarray(after.getchannel("A")) > 0
        invisible = new_a & ~mesh
        invisible_original = old_a & ~mesh
        visible_new = int(np.count_nonzero(new_a & mesh))
        lost_new = int(np.count_nonzero(invisible))
        lost_old = int(np.count_nonzero(invisible_original))

        # Render the exported PNG with a red overlay over guaranteed-
        # inaccessible areas under the existing Sprite render mesh.
        overlay = Image.alpha_composite(Image.new("RGBA", after.size, (239, 238, 232, 255)), after)
        rgba = np.asarray(overlay).copy()
        rgba[invisible, :] = [255, 40, 50, 255]
        preview = Image.fromarray(rgba, "RGBA")
        preview.resize((preview.width * SCALE, preview.height * SCALE), Image.Resampling.NEAREST).save(
            audit / f"mesh_preview_{name}.png"
        )
        metrics[name] = {
            "sprite_path_id": sprite_obj.path_id,
            "render_vertices": int(sprite.m_RD.m_VertexData.m_VertexCount),
            "render_triangles": sum(int(x.indexCount) // 3 for x in sprite.m_RD.m_SubMeshes),
            "original_opaque_px_outside_mesh": lost_old,
            "russian_opaque_px_outside_mesh": lost_new,
            "russian_opaque_px_inside_mesh": visible_new,
            "lost_pct": round(100 * lost_new / max(1, visible_new + lost_new), 2),
        }
        print(f"{name}: mesh vertices={metrics[name]['render_vertices']}, "
              f"lost_original={lost_old}, lost_russian={lost_new} ({metrics[name]['lost_pct']}%)")
        assert lost_old == 0, (name, "original pixels missing from original mesh")

    # Confirm that every other localized asset, including all 26 referenced
    # animation frames, uses complete quad meshes and covers every new pixel.
    for name, (file, texture_id, source_png) in FULL_RECT.items():
        env = UnityPy.load(str(data_root / file))
        sprites = [o.read(check_read=False) for o in env.objects if o.type.name == "Sprite"
                   and o.read(check_read=False).m_RD.texture.m_PathID == texture_id]
        expected = 26 if name == "controlsAnimation_291x39" else 1
        assert len(sprites) == expected, (name, len(sprites), expected)
        source = Image.open(audit / source_png).convert("RGBA")
        translated = Image.open(root / "Textures" / (name + ".png")).convert("RGBA")
        assert source.size == translated.size, name
        if name == "controlsAnimation_291x39":
            write_controls_all_frames_preview(source, translated, audit / "review_controls_all26.png")
        for sprite in sprites:
            data = sprite.m_RD.m_VertexData
            assert data.m_VertexCount == 4, (name, sprite.m_Name, data.m_VertexCount)
            assert len(sprite.m_RD.m_SubMeshes) == 1 and sprite.m_RD.m_SubMeshes[0].indexCount == 6
            rect = sprite.m_RD.textureRect
            left = int(round(rect.x))
            top = int(round(source.height - rect.y - rect.height))
            right = left + int(round(rect.width))
            bottom = top + int(round(rect.height))
            assert left >= 0 and top >= 0 and right <= source.width and bottom <= source.height
            raw_frame = source.crop((left, top, right, bottom))
            new_frame = translated.crop((left, top, right, bottom))
            mesh = sprite_mesh_mask(sprite, raw_frame)
            assert not np.any((np.asarray(raw_frame.getchannel("A")) > 0) & ~mesh), (name, sprite.m_Name, "source clipping")
            assert not np.any((np.asarray(new_frame.getchannel("A")) > 0) & ~mesh), (name, sprite.m_Name, "RU clipping")
        metrics[name] = {"sprite_count": len(sprites), "render_vertices_per_sprite": 4,
                         "russian_opaque_px_outside_mesh": 0, "lost_pct": 0.0}
        print(f"{name}: {len(sprites)} sprite(s), 4 vertices each; 0 source/RU pixels outside mesh")
    (audit / "mesh_coverage.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(audit / "mesh_coverage.json")


if __name__ == "__main__":
    main()
