"""Validate Russian textures and every serialized original Unity Sprite rect."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import UnityPy
from PIL import Image


ORIGINALS = {
    "EXIT": ("sharedassets0.assets", 3, "sharedassets0.assets_3_EXIT.png"),
    "Play": ("sharedassets0.assets", 6, "sharedassets0.assets_6_Play.png"),
    "SixCatsUnder": ("sharedassets0.assets", 4, "sharedassets0.assets_4_SixCatsUnder.png"),
    "CONTINUE_": ("sharedassets1.assets", 73, "sharedassets1.assets_73_CONTINUE_.png"),
    "dragtomove": ("sharedassets1.assets", 17, "sharedassets1.assets_17_dragtomove.png"),
    "controlsAnimation_291x39": ("sharedassets1.assets", 43, "sharedassets1.assets_43_controlsAnimation_291x39.png"),
}


def verify_original_unity_sprites(game_data: Path, manifest: dict) -> None:
    """Check real UV/textureRect data for all sprites in the original build.

    Sprite Rect coordinates in a Unity serialized object start at BOTTOM-left;
    PIL image rows start at TOP-left. The conversion is h-(rect.y+rect.h).
    """
    expected_texture_count = sum(asset["classes"].get("Texture2D", 0) for asset in manifest["assets"])
    expected_sprite_count = sum(asset["classes"].get("Sprite", 0) for asset in manifest["assets"])
    assert expected_texture_count == 106, expected_texture_count
    assert expected_sprite_count == 1330, expected_sprite_count
    sprites_count = 0
    target_sprite_count = {name: 0 for name in ORIGINALS}
    control_frames: dict[int, tuple[int, int, int, int]] = {}
    settings = set()
    targeted_formats = {}
    for asset in manifest["assets"]:
        filename = asset["file"]
        environment = UnityPy.load(str(game_data / filename))
        textures = {}
        for obj in environment.objects:
            if obj.type.name != "Texture2D":
                continue
            data = obj.read(check_read=False)
            textures[obj.path_id] = data
            if data.m_Name in ORIGINALS:
                assert filename == ORIGINALS[data.m_Name][0], (filename, data.m_Name)
                assert obj.path_id == ORIGINALS[data.m_Name][1], (filename, obj.path_id)
                targeted_formats[data.m_Name] = {
                    "format": int(data.m_TextureFormat),
                    "readable": bool(data.m_IsReadable),
                    "filter": int(data.m_TextureSettings.m_FilterMode),
                    "mips": int(data.m_MipCount),
                }
        for obj in environment.objects:
            if obj.type.name != "Sprite":
                continue
            sprites_count += 1
            sprite = obj.read(check_read=False)
            tex_ref = sprite.m_RD.texture
            assert tex_ref.m_FileID == 0, (filename, obj.path_id, "external texture")
            assert tex_ref.m_PathID in textures, (filename, obj.path_id, tex_ref.m_PathID)
            texture = textures[tex_ref.m_PathID]
            rect = sprite.m_RD.textureRect
            assert rect.width > 0 and rect.height > 0, (filename, obj.path_id, rect)
            assert rect.x >= 0 and rect.y >= 0, (filename, obj.path_id, rect)
            assert rect.x + rect.width <= texture.m_Width + 0.001, (filename, obj.path_id, rect)
            assert rect.y + rect.height <= texture.m_Height + 0.001, (filename, obj.path_id, rect)
            settings.add(int(sprite.m_RD.settingsRaw))
            if texture.m_Name in target_sprite_count:
                target_sprite_count[texture.m_Name] += 1
                assert int(sprite.m_RD.settingsRaw) == 64, (filename, obj.path_id, "packed/rotated")
                full_rectangle = all(abs(getattr(sprite.m_Rect, field) - getattr(sprite.m_RD.textureRect, field)) < 0.001
                                     for field in ("x", "y", "width", "height"))
                # The tutorial drag hint is a tightly trimmed Sprite; the
                # title Sprite has a tight triangle mesh despite full bounds.
                assert full_rectangle == (texture.m_Name != "dragtomove"), (filename, obj.path_id, "unexpected trim")
                expected_vertices = 53 if texture.m_Name == "SixCatsUnder" else (37 if texture.m_Name == "dragtomove" else 4)
                actual_vertices = sum(int(mesh.vertexCount) for mesh in sprite.m_RD.m_SubMeshes)
                assert actual_vertices == expected_vertices, (filename, obj.path_id, actual_vertices, expected_vertices)
                if texture.m_Name == "controlsAnimation_291x39":
                    assert sprite.m_Name.startswith("controlsAnimation_291x39_"), sprite.m_Name
                    frame_no = int(sprite.m_Name.rsplit("_", 1)[-1])
                    # The bottom-up 26-grid tile index maps to 3 columns in
                    # the original PNG's top-left coordinate system.
                    control_frames[frame_no] = (
                        int(round(rect.x)),
                        int(round(texture.m_Height - rect.y - rect.height)),
                        int(round(rect.width)),
                        int(round(rect.height)),
                    )
    assert sprites_count == expected_sprite_count, (sprites_count, expected_sprite_count)
    assert len(targeted_formats) == len(ORIGINALS), targeted_formats
    assert set(control_frames) == set(range(26)), sorted(control_frames)
    for index in range(26):
        assert control_frames[index] == (index % 3 * 291, index // 3 * 39, 291, 39), (index, control_frames[index])
    assert target_sprite_count == {
        "EXIT": 1, "Play": 1, "SixCatsUnder": 1, "CONTINUE_": 1,
        "dragtomove": 1, "controlsAnimation_291x39": 26,
    }, target_sprite_count
    assert targeted_formats["controlsAnimation_291x39"]["format"] == 12, targeted_formats
    assert all(meta["format"] == 4 for name, meta in targeted_formats.items() if name != "controlsAnimation_291x39")
    assert all(meta["mips"] == 1 and meta["filter"] == 0 and not meta["readable"]
               for meta in targeted_formats.values()), targeted_formats
    # Verify the actual AnimatorController used for the top-of-screen tutorial
    # binds all 26 sprite frames, including fade-out and the initial frame.
    game_env = UnityPy.load(str(game_data / "sharedassets1.assets"))
    frame_ids = {
        o.path_id for o in game_env.objects
        if o.type.name == "Sprite" and o.peek_name().startswith("controlsAnimation_291x39_")
    }
    clips = {o.path_id: o.read(check_read=False) for o in game_env.objects
             if o.type.name == "AnimationClip" and o.path_id in (155, 156, 157)}
    assert len(clips) == 3
    for path_id in (155, 157):
        referenced = [ptr.m_PathID for ptr in clips[path_id].m_ClipBindingConstant.pptrCurveMapping]
        assert len(referenced) == 26 and set(referenced) == frame_ids, (path_id, referenced)
    fade_in = [ptr.m_PathID for ptr in clips[156].m_ClipBindingConstant.pptrCurveMapping]
    assert len(fade_in) == 1 and fade_in[0] in frame_ids
    controller = next(o.read(check_read=False) for o in game_env.objects if o.path_id == 274)
    assert {ptr.m_PathID for ptr in controller.m_AnimationClips} == {155, 156, 157}
    print(f"PASS Unity serialization: {expected_texture_count} Texture2D; {sprites_count} Sprite rects/refs valid")
    print("PASS localized Sprite mapping: 5 standalone sprites + 26 animated sprites; rects and references verified")
    print("WARNING: SixCatsUnder (53 vertices) / dragtomove (37 vertices) use tight render meshes")
    print("PASS original import settings: RGBA32 x5, DXT5 x1; point filtering; no mipmaps; non-readable")
    print("PASS 26 source Sprite.textureRect coordinates map to exact PNG frames (Y-axis converted)")
    print("PASS tutorial AnimatorController: 26/26 frame references in animation and fade-out, 1 valid fade-in frame")


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    out = root / "Textures"
    audit = out / "_audit"
    manifest = json.loads((audit / "asset_manifest.json").read_text(encoding="utf-8"))
    originals = {(t["file"], t["path_id"], t["name"]): t for t in manifest["textures"]}

    loaded: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for name, (asset_file, path_id, source_file) in ORIGINALS.items():
        record = originals[(asset_file, path_id, name)]
        source = np.asarray(Image.open(audit / source_file).convert("RGBA"))
        translated_file = out / (name + ".png")
        with Image.open(translated_file) as decoded:
            assert decoded.format == "PNG", translated_file
            assert decoded.mode in ("RGB", "RGBA"), translated_file
            translated = np.asarray(decoded.convert("RGBA"))
        assert source.shape == translated.shape, name
        assert record["width"] == source.shape[1] and record["height"] == source.shape[0], name
        assert np.any(source != translated), f"unchanged English texture: {name}"
        # A patch must use only colours/alpha values that already occur in
        # its corresponding original texture. This detects blurred glyphs,
        # translucent halos and accidental palette changes.
        source_palette = set(map(tuple, np.unique(source.reshape(-1, 4), axis=0)))
        translated_palette = set(map(tuple, np.unique(translated.reshape(-1, 4), axis=0)))
        assert translated_palette.issubset(source_palette), (name, translated_palette - source_palette)
        loaded[name] = (source, translated)
        print(f"PASS {name:27s} {source.shape[1]}x{source.shape[0]}")

    # Text-only textures have binary alpha and exactly the original brown RGB.
    for name in ("EXIT", "Play", "SixCatsUnder", "CONTINUE_"):
        old, new = loaded[name]
        assert set(np.unique(new[:, :, 3])) <= {0, 255}, name
        assert np.all(new[:, :, :3] == [178, 124, 100]), name

    # Both directional arrows (white interiors AND brown outlines) must remain
    # pixel-identical; this catches collateral erasure of their borders.
    old, new = loaded["dragtomove"]
    arrows = np.all(old == [255, 255, 255, 255], axis=2)
    assert arrows.sum() == 260, f"unexpected source arrow area {arrows.sum()}"
    assert np.array_equal(old[arrows], new[arrows]), "arrows changed"
    assert np.array_equal(old[30:50, :28], new[30:50, :28]), "left arrow outline changed"
    assert np.array_equal(old[30:50, 63:], new[30:50, 63:]), "right arrow outline changed"

    # Atlas has 26 Sprite objects, arranged 3 columns x 9 rows. The last
    # unused cell and any nonletter UI pixels must be byte-for-byte identical.
    original, translated = loaded["controlsAnimation_291x39"]
    sprites = [s for s in manifest["sprites"] if s["file"] == "sharedassets1.assets"
               and s["name"].startswith("controlsAnimation_291x39_")]
    assert len(sprites) == 26 and {s["name"].split("_")[-1] for s in sprites} == {str(i) for i in range(26)}
    allowed = np.zeros(original.shape[:2], dtype=bool)
    for index in range(26):
        x, y = (index % 3) * 291, (index // 3) * 39
        allowed[y:y+39, x+72:x+94] = True
        allowed[y:y+39, x+168:x+291] = True
        assert np.any(original[y:y+39, x+168:x+291] != translated[y:y+39, x+168:x+291]), index
        # Source captions are constant across all animation frames: changes
        # elsewhere originate from moving hand graphics, never English text.
        assert np.array_equal(original[y+9:y+30, x+72:x+94], original[9:30, 72:94]), index
        assert np.array_equal(original[y+9:y+30, x+168:x+291], original[9:30, 168:291]), index
        assert np.array_equal(translated[y+9:y+30, x+72:x+94], translated[9:30, 72:94]), index
        assert np.array_equal(translated[y+9:y+30, x+168:x+291], translated[9:30, 168:291]), index
        # The two original arrow-key icons, including brown outlines, must
        # retain exactly their original pixel data in all frames.
        assert np.array_equal(original[y:y+39, x+104:x+160], translated[y:y+39, x+104:x+160]), index
    changed = np.any(original != translated, axis=2)
    assert not np.any(changed & ~allowed), "atlas outside text regions was changed"
    assert np.count_nonzero(changed) > 2500, "too few localized animation pixels"
    print(f"PASS atlas: {len(sprites)} sprite frames; {np.count_nonzero(changed)} changed pixels inside captions")
    print("PASS arrow pixels unchanged; size, source RGBA palette and alpha verified for six assets")
    data_dir = Path(manifest["game_data"])
    assert data_dir.is_dir(), f"source Unity data directory not accessible: {data_dir}"
    verify_original_unity_sprites(data_dir, manifest)


if __name__ == "__main__":
    main()
