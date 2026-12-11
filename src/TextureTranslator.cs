using System;
using System.Collections.Generic;
using System.IO;
using BepInEx.Logging;
using UnityEngine;
using UnityEngine.UI;

namespace RTLC.SixCatsUnder
{
    internal static class TextureTranslator
    {
        private sealed class Replacement
        {
            internal byte[] Png;
            internal int Width;
            internal int Height;
        }

        private static readonly Dictionary<string, Replacement> Replacements =
            new Dictionary<string, Replacement>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<int> Processed = new HashSet<int>();
        // Unity serializes the original Title and drag-help sprites with tight triangle
        // meshes following their English lettering. Merely swapping PNG pixels leaves
        // Russian letters outside those triangles invisible. Rebuild only these two
        // sprites using full rectangle meshes and preserve the original pivot and PPU.
        private static readonly HashSet<string> NeedsFullRect =
            new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "SixCatsUnder", "dragtomove" };
        private static readonly Dictionary<int, Sprite> FullRectSprites = new Dictionary<int, Sprite>();
        private static ManualLogSource _log;

        internal static void Initialize(string folder, ManualLogSource log)
        {
            _log = log;
            Replacements.Clear();
            Processed.Clear();
            FullRectSprites.Clear();
            if (!Directory.Exists(folder))
            {
                log.LogInfo("No texture substitutions directory found.");
                return;
            }
            foreach (var file in Directory.GetFiles(folder, "*.png", SearchOption.TopDirectoryOnly))
            {
                try
                {
                    var png = File.ReadAllBytes(file);
                    if (png.Length < 24 || png[0] != 137 || png[1] != 80 || png[2] != 78 || png[3] != 71)
                    {
                        log.LogWarning("Not a PNG: " + file);
                        continue;
                    }
                    var width = ReadBE32(png, 16);
                    var height = ReadBE32(png, 20);
                    if (width <= 0 || height <= 0 || width > 8192 || height > 8192)
                    {
                        log.LogWarning("Invalid texture dimensions: " + file);
                        continue;
                    }
                    Replacements[Path.GetFileNameWithoutExtension(file)] = new Replacement
                    {
                        Png = png,
                        Width = width,
                        Height = height
                    };
                }
                catch (Exception ex)
                {
                    log.LogWarning("Cannot load replacement " + file + ": " + ex.Message);
                }
            }
            log.LogInfo("Localized textures available: " + Replacements.Count);
        }

        private static int ReadBE32(byte[] buffer, int offset)
        {
            return (buffer[offset] << 24) | (buffer[offset + 1] << 16) |
                   (buffer[offset + 2] << 8) | buffer[offset + 3];
        }

        internal static void Scan()
        {
            if (Replacements.Count == 0) return;
            foreach (var texture in Resources.FindObjectsOfTypeAll<Texture2D>())
            {
                if (!texture || !Replacements.TryGetValue(texture.name, out var replacement)) continue;
                var id = texture.GetInstanceID();
                if (!Processed.Add(id)) continue;
                if (texture.width != replacement.Width || texture.height != replacement.Height)
                {
                    _log.LogWarning("Skipped texture " + texture.name + " because dimensions differ (" +
                        texture.width + "x" + texture.height + " vs " + replacement.Width + "x" + replacement.Height + ").");
                    continue;
                }
                try
                {
                    if (ImageConversion.LoadImage(texture, replacement.Png, true))
                    {
                        _log.LogInfo("Translated texture: " + texture.name);
                    }
                    else
                    {
                        _log.LogWarning("Unity refused replacement texture " + texture.name);
                    }
                }
                catch (Exception ex)
                {
                    _log.LogWarning("Texture replacement failed for " + texture.name + ": " + ex);
                }
            }
            RefreshFullRectSprites();
        }

        private static void RefreshFullRectSprites()
        {
            foreach (var original in Resources.FindObjectsOfTypeAll<Sprite>())
            {
                if (!original || original.name.StartsWith("RTLC full rect ", StringComparison.Ordinal)) continue;
                if (!original.texture || !NeedsFullRect.Contains(original.texture.name)) continue;
                if (!Replacements.ContainsKey(original.texture.name)) continue;
                var id = original.GetInstanceID();
                if (FullRectSprites.ContainsKey(id)) continue;
                try
                {
                    var rect = original.rect;
                    var pivot = new Vector2(original.pivot.x / rect.width, original.pivot.y / rect.height);
                    var result = Sprite.Create(original.texture, rect, pivot,
                        original.pixelsPerUnit, 0, SpriteMeshType.FullRect, original.border);
                    if (!result)
                    {
                        _log.LogWarning("FullRect Sprite.Create returned null for " + original.name);
                        continue;
                    }
                    result.name = "RTLC full rect " + original.name;
                    FullRectSprites[id] = result;
                    _log.LogInfo("Recreated localized full-rectangle sprite: " + original.name);
                }
                catch (Exception ex)
                {
                    _log.LogWarning("Cannot reconstruct sprite " + original.name + ": " + ex);
                }
            }
            if (FullRectSprites.Count == 0) return;
            foreach (var renderer in Resources.FindObjectsOfTypeAll<SpriteRenderer>())
            {
                if (!renderer || !renderer.gameObject.scene.IsValid()) continue;
                var sprite = renderer.sprite;
                if (sprite && FullRectSprites.TryGetValue(sprite.GetInstanceID(), out var localized))
                    renderer.sprite = localized;
            }
            foreach (var image in Resources.FindObjectsOfTypeAll<Image>())
            {
                if (!image || !image.gameObject.scene.IsValid()) continue;
                var sprite = image.sprite;
                if (sprite && FullRectSprites.TryGetValue(sprite.GetInstanceID(), out var localized))
                    image.sprite = localized;
                sprite = image.overrideSprite;
                if (sprite && FullRectSprites.TryGetValue(sprite.GetInstanceID(), out localized))
                    image.overrideSprite = localized;
            }
        }
    }
}
