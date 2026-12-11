using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using BepInEx.Logging;
using TMPro;
using UnityEngine;
using UnityEngine.TextCore;
using UnityEngine.TextCore.LowLevel;

namespace RTLC.SixCatsUnder
{
    internal static class EmbeddedFontFactory
    {
        private const int Size = 104, Padding = 8, AtlasSize = 2048;
        private const string Russian = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя";
        private const BindingFlags Fields = BindingFlags.Instance | BindingFlags.NonPublic;

        private static void Set(TMP_FontAsset asset, string field, object value)
        {
            var info = typeof(TMP_FontAsset).GetField(field, Fields);
            if (info == null) throw new MissingFieldException(typeof(TMP_FontAsset).FullName, field);
            info.SetValue(asset, value);
        }

        // Unity 2019.2 TMP only supports dynamic glyph insertion from imported Font
        // objects. Generate once directly from TTF and expose a static TMP asset.
        internal static TMP_FontAsset Create(string fontFile, ManualLogSource log)
        {
            if (!File.Exists(fontFile)) return null;
            TMP_FontAsset asset = null;
            Texture2D texture = null;
            Material material = null;
            try
            {
                FontEngine.InitializeFontEngine();
                var error = FontEngine.LoadFontFace(File.ReadAllBytes(fontFile), Size);
                log.LogInfo("Direct pixel TTF LoadFontFace: " + error);
                if (error != FontEngineError.Success) return null;
                var face = FontEngine.GetFaceInfo();
                log.LogInfo("Direct pixel face: " + face.familyName + " " + face.styleName + " size " + face.pointSize);
                var mapping = new Dictionary<uint, uint>();
                foreach (char ch in Russian + "«»…–—№‑")
                {
                    if (!FontEngine.TryGetGlyphIndex(ch, out uint index) || index == 0)
                        throw new InvalidDataException("Pixel glyph absent: U+" + ((int)ch).ToString("X4"));
                    mapping.Add(ch, index);
                }
                var indices = mapping.Values.Distinct().ToList();
                var free = new List<GlyphRect> { new GlyphRect(0, 0, AtlasSize - 1, AtlasSize - 1) };
                var used = new List<GlyphRect>();
                texture = new Texture2D(AtlasSize, AtlasSize, TextureFormat.Alpha8, false);
                texture.name = "RTLC Pixel Mono Cyrillic atlas";
                texture.LoadRawTextureData(new byte[AtlasSize * AtlasSize]);
                texture.Apply(false, false);
                texture.filterMode = FilterMode.Bilinear;
                texture.wrapMode = TextureWrapMode.Clamp;
                var method = typeof(FontEngine).GetMethod("TryAddGlyphsToTexture",
                    BindingFlags.Static | BindingFlags.NonPublic, null,
                    new[] { typeof(List<uint>), typeof(int), typeof(GlyphPackingMode),
                        typeof(List<GlyphRect>), typeof(List<GlyphRect>), typeof(GlyphRenderMode),
                        typeof(Texture2D), typeof(Glyph[]).MakeByRefType() }, null);
                if (method == null) throw new MissingMethodException("FontEngine.TryAddGlyphsToTexture");
                object[] args = { indices, Padding, GlyphPackingMode.BestShortSideFit, free, used,
                    GlyphRenderMode.SDFAA, texture, null };
                if (!(bool)method.Invoke(null, args))
                    throw new InvalidOperationException("Pixel glyph packing failed");
                var packed = ((Glyph[])args[7]).TakeWhile(g => g != null).ToDictionary(g => g.index);
                if (packed.Count != indices.Count || indices.Any(i => !packed.ContainsKey(i)))
                    throw new InvalidDataException("Pixel atlas incomplete: " + packed.Count + "/" + indices.Count);
                texture.Apply(false, false);
                asset = ScriptableObject.CreateInstance<TMP_FontAsset>();
                asset.name = "RTLC Pixel Mono Cyrillic static";
                Set(asset, "m_Version", "1.1.0");
                Set(asset, "m_FaceInfo", face);
                Set(asset, "m_AtlasWidth", AtlasSize);
                Set(asset, "m_AtlasHeight", AtlasSize);
                Set(asset, "m_AtlasPadding", Padding);
                Set(asset, "m_AtlasRenderMode", GlyphRenderMode.SDFAA);
                asset.atlasPopulationMode = AtlasPopulationMode.Static;
                asset.atlasTextures = new[] { texture };
                var shader = Shader.Find("TextMeshPro/Mobile/Distance Field");
                if (!shader) throw new InvalidOperationException("TMP mobile SDF shader unavailable");
                material = new Material(shader);
                material.name = "RTLC Pixel Mono Cyrillic material";
                material.SetTexture("_MainTex", texture);
                material.SetFloat("_TextureWidth", AtlasSize);
                material.SetFloat("_TextureHeight", AtlasSize);
                material.SetFloat("_GradientScale", Padding + 1);
                material.SetFloat("_WeightNormal", asset.normalStyle);
                material.SetFloat("_WeightBold", asset.boldStyle);
                asset.material = material;
                asset.glyphTable.AddRange(packed.Values.OrderBy(g => g.index));
                foreach (var pair in mapping.OrderBy(p => p.Key))
                    asset.characterTable.Add(new TMP_Character(pair.Key, packed[pair.Value]));
                asset.ReadFontAssetDefinition();
                if (mapping.Keys.Any(c => !asset.characterLookupTable.ContainsKey(c)))
                    throw new InvalidDataException("Pixel TMP lookup incomplete");
                log.LogInfo("Static pixel atlas verified: " + mapping.Count + "/73 characters, " + packed.Count + " glyphs.");
                return asset;
            }
            catch (Exception ex)
            {
                log.LogWarning("Direct pixel atlas failed: " + ex);
                if (asset) UnityEngine.Object.Destroy(asset);
                if (material) UnityEngine.Object.Destroy(material);
                if (texture) UnityEngine.Object.Destroy(texture);
                return null;
            }
        }
    }
}
