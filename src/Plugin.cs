using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using BepInEx;
using BepInEx.Configuration;
using BepInEx.Logging;
using HarmonyLib;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using UnityEngine.TextCore.LowLevel;

namespace RTLC.SixCatsUnder
{
    [BepInPlugin(Id, "RTLC | Six Cats Under: Русский перевод", "0.2.1")]
    public sealed class Plugin : BaseUnityPlugin
    {
        public const string Id = "rtlc.sixcatsunder.russiantranslate";
        private Harmony _harmony;
        private ConfigEntry<bool> _enabled;
        private ConfigEntry<bool> _reportUntranslated;
        private static readonly Dictionary<string, string> Translation = new Dictionary<string, string>(StringComparer.Ordinal);
        private static readonly HashSet<string> Unknown = new HashSet<string>(StringComparer.Ordinal);
        private static ManualLogSource Log;
        private static bool IsEnabled;
        private static bool ReportUntranslated;
        private static TMP_FontAsset CyrillicFont;
        private static Font LegacyFont;
        private static string _registeredFontFile;
        private float _nextScan;

        private void Awake()
        {
            Log = Logger;
            _enabled = Config.Bind("General", "Enabled", true, "Enable Russian localization.");
            _reportUntranslated = Config.Bind("Diagnostics", "LogUnknownEnglish", true, "Record still-visible English UI strings to the BepInEx log for audit.");
            IsEnabled = _enabled.Value;
            ReportUntranslated = _reportUntranslated.Value;
            if (!IsEnabled) return;

            var folder = Path.Combine(Paths.PluginPath, "RTLC.SixCatsUnder.RussianTranslate");
            var loaded = LoadTranslations(Path.Combine(folder, "ru.tsv"));
            TextureTranslator.Initialize(Path.Combine(folder, "Textures"), Logger);
            if (loaded == 0)
            {
                Logger.LogWarning("No translations loaded. Expected: " + Path.Combine(folder, "ru.tsv"));
            }
            else
            {
                Logger.LogInfo("Russian translation loaded: " + loaded + " keys.");
            }

            try
            {
                _harmony = new Harmony(Id);
                _harmony.PatchAll(typeof(Plugin).Assembly);
                Logger.LogInfo("Dialogue hooks installed.");
            }
            catch (Exception ex)
            {
                Logger.LogError("Could not patch dialogue manager: " + ex);
            }
            SceneManager.sceneLoaded += OnSceneLoaded;
            StartCoroutine(ScanAfterSceneLoaded());
        }

        private static int LoadTranslations(string file)
        {
            Translation.Clear();
            if (!File.Exists(file)) return 0;
            var row = 0;
            foreach (var raw in File.ReadAllLines(file, System.Text.Encoding.UTF8))
            {
                row++;
                if (string.IsNullOrWhiteSpace(raw) || raw.StartsWith("#", StringComparison.Ordinal)) continue;
                var separator = raw.IndexOf('\t');
                if (separator <= 0)
                {
                    Log.LogWarning("Translation row " + row + " has no tab delimiter.");
                    continue;
                }
                var source = Decode(raw.Substring(0, separator));
                var target = Decode(raw.Substring(separator + 1));
                if (source.Length == 0 || target.Length == 0) continue;
                if (Translation.ContainsKey(source) && Translation[source] != target)
                {
                    Log.LogWarning("Duplicate translation key: " + source);
                }
                Translation[source] = target;
            }
            return Translation.Count;
        }

        // The text file is UTF-8 TSV; backslash escapes keep embedded newlines reversible.
        private static string Decode(string encoded)
        {
            var builder = new System.Text.StringBuilder(encoded.Length);
            for (var i = 0; i < encoded.Length; i++)
            {
                if (encoded[i] != '\\' || i + 1 >= encoded.Length)
                {
                    builder.Append(encoded[i]);
                    continue;
                }
                var next = encoded[++i];
                switch (next)
                {
                    case 'n': builder.Append('\n'); break;
                    case 'r': builder.Append('\r'); break;
                    case 't': builder.Append('\t'); break;
                    case '\\': builder.Append('\\'); break;
                    default: builder.Append('\\').Append(next); break;
                }
            }
            return builder.ToString();
        }

        private static string Translate(string value)
        {
            if (!IsEnabled || string.IsNullOrEmpty(value)) return value;
            if (Translation.TryGetValue(value, out var translated)) return translated;
            // Some UI labels carry layout whitespace not present in the serialized text.
            var trimmed = value.Trim();
            if (trimmed.Length != value.Length && Translation.TryGetValue(trimmed, out translated))
            {
                var begin = value.IndexOf(trimmed, StringComparison.Ordinal);
                return value.Substring(0, begin) + translated + value.Substring(begin + trimmed.Length);
            }
            return value;
        }

        internal static Dialogue TranslateDialogue(Dialogue original)
        {
            if (original == null || !IsEnabled) return original;
            var result = new Dialogue
            {
                name = Translate(original.name),
                sentences = original.sentences == null ? new string[0] : original.sentences.Select(Translate).ToArray()
            };
            if (ReportUntranslated)
            {
                WarnIfEnglish(original.name, result.name);
                for (var i = 0; i < result.sentences.Length; i++)
                {
                    WarnIfEnglish(original.sentences[i], result.sentences[i]);
                }
            }
            return result;
        }

        private static void WarnIfEnglish(string source, string result)
        {
            if (!ReportUntranslated || source != result || string.IsNullOrWhiteSpace(source)) return;
            if (!source.Any(c => (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'))) return;
            if (source.Trim().Length < 2 || Unknown.Count >= 500) return;
            if (Unknown.Add(source)) Log.LogWarning("Untranslated English text: " + source.Replace("\n", "\\n"));
        }

        private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            _nextScan = 0f;
            StartCoroutine(ScanAfterSceneLoaded());
        }

        private IEnumerator ScanAfterSceneLoaded()
        {
            yield return null;
            yield return null;
            ScanUiText();
        }

        private void Update()
        {
            if (!IsEnabled || Time.unscaledTime < _nextScan) return;
            _nextScan = Time.unscaledTime + 0.6f;
            ScanUiText();
        }

        private static bool IsSceneObject(Component component)
        {
            return component && component.gameObject && component.gameObject.scene.IsValid();
        }

        private static void ScanUiText()
        {
            try
            {
                TextureTranslator.Scan();
                EnsureCyrillicFonts();
                // The original 50-unit dialogue text rectangle has a 7-unit top margin.
                // With three lines of the licensed Cyrillic font, TMP requires 51.78
                // content units. Extending the text rectangle to 60 keeps the original
                // font size, letter spacing, and dialogue-box image unchanged while
                // allowing all translated lines to render without truncation.
                var dialogueManager = UnityEngine.Object.FindObjectOfType<DialogueManager>();
                if (dialogueManager && dialogueManager.dialogueText)
                {
                    var rect = dialogueManager.dialogueText.rectTransform;
                    if (rect.rect.height < 60f)
                        rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, 60f);
                }
                foreach (var label in Resources.FindObjectsOfTypeAll<TMP_Text>())
                {
                    if (!IsSceneObject(label)) continue;
                    var source = label.text;
                    var target = Translate(source);
                    if (target != source) label.text = target;
                    else if (label.gameObject.activeInHierarchy && source.Length > 0) WarnIfEnglish(source, target);
                    AttachFallback(label);
                }
                foreach (var label in Resources.FindObjectsOfTypeAll<Text>())
                {
                    if (!IsSceneObject(label)) continue;
                    var source = label.text;
                    var target = Translate(source);
                    if (target != source) label.text = target;
                    else if (label.gameObject.activeInHierarchy && source.Length > 0) WarnIfEnglish(source, target);
                    if (LegacyFont && ContainsCyrillic(label.text) && label.font && !label.font.HasCharacter('Ж')) label.font = LegacyFont;
                }
                foreach (var label in Resources.FindObjectsOfTypeAll<TextMesh>())
                {
                    if (!IsSceneObject(label)) continue;
                    var source = label.text;
                    var target = Translate(source);
                    if (target != source) label.text = target;
                    else if (label.gameObject.activeInHierarchy && source.Length > 0) WarnIfEnglish(source, target);
                    if (LegacyFont && ContainsCyrillic(label.text) && label.font && !label.font.HasCharacter('Ж')) label.font = LegacyFont;
                }
            }
            catch (Exception ex)
            {
                Log.LogWarning("UI scan failed: " + ex);
            }
        }

        private static bool ContainsCyrillic(string text)
        {
            if (string.IsNullOrEmpty(text)) return false;
            foreach (var c in text) if (c >= '\u0400' && c <= '\u052f') return true;
            return false;
        }

        private static void AttachFallback(TMP_Text label)
        {
            if (!CyrillicFont || !ContainsCyrillic(label.text) || !label.font) return;
            try
            {
                if (label.font.HasCharacter('Ж', false)) return;
                if (label.font.fallbackFontAssetTable == null) label.font.fallbackFontAssetTable = new List<TMP_FontAsset>();
                if (!label.font.fallbackFontAssetTable.Contains(CyrillicFont)) label.font.fallbackFontAssetTable.Add(CyrillicFont);
            }
            catch (Exception ex)
            {
                Log.LogWarning("Could not attach Cyrillic font to " + label.name + ": " + ex.Message);
            }
        }

        private static bool _fontInit;
        [DllImport("gdi32.dll", EntryPoint = "AddFontResourceExW", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern int AddFontResourceEx(string filename, uint flags, IntPtr reserved);

        [DllImport("gdi32.dll", EntryPoint = "RemoveFontResourceExW", CharSet = CharSet.Unicode, SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool RemoveFontResourceEx(string filename, uint flags, IntPtr reserved);

        private static void EnsureCyrillicFonts()
        {
            if (_fontInit) return;
            try
            {
                var candidateFile = Path.Combine(Paths.PluginPath, "RTLC.SixCatsUnder.RussianTranslate", "Fonts", "RTLC-PixelMono.ttf");
                // Render a static SDF atlas straight from the supplied TTF. In Unity 2019.2,
                // a Font object created from an OS face can have no embedded data for TextCore.
                if (File.Exists(candidateFile))
                {
                    var exact = EmbeddedFontFactory.Create(candidateFile, Log);
                    if (exact && exact.HasCharacter('Ж', false) && exact.HasCharacter('ё', false))
                    {
                        CyrillicFont = exact;
                        if (TMP_Settings.fallbackFontAssets != null && !TMP_Settings.fallbackFontAssets.Contains(CyrillicFont))
                            TMP_Settings.fallbackFontAssets.Insert(0, CyrillicFont);
                        _fontInit = true;
                        Log.LogInfo("OFL-licensed RTLC Pixel Mono Cyrillic atlas is ready.");
                        return;
                    }
                }

                // Graceful fallback if the font rasterizer is unsupported: private process
                // registration avoids permanent changes to the user's system font library.
                if (_registeredFontFile == null && Application.platform == RuntimePlatform.WindowsPlayer && File.Exists(candidateFile))
                {
                    if (AddFontResourceEx(candidateFile, 0x10, IntPtr.Zero) > 0)
                    {
                        _registeredFontFile = candidateFile;
                        Log.LogInfo("Private RTLC Pixel Mono font registered.");
                    }
                    else
                    {
                        Log.LogWarning("Private Cyrillic font registration failed (Windows error " + Marshal.GetLastWin32Error() + ").");
                    }
                }
                string[] familyNames = { "RTLC Pixel Mono", "Consolas", "Arial", "Liberation Sans" };
                foreach (var name in familyNames)
                {
                    if (name.StartsWith("RTLC", StringComparison.Ordinal) && _registeredFontFile == null) continue;
                    var font = Font.CreateDynamicFontFromOSFont(name, 64);
                    if (!font || !font.HasCharacter('Ж') || !font.HasCharacter('ё')) continue;
                    LegacyFont = font;
                    break;
                }
                if (!LegacyFont)
                {
                    Log.LogError("No Cyrillic system font found; subtitles might display missing glyphs.");
                    return;
                }
                CyrillicFont = TMP_FontAsset.CreateFontAsset(LegacyFont, 104, 8, GlyphRenderMode.SDFAA, 2048, 2048);
                CyrillicFont.name = "RTLC Cyrillic fallback";
                const string alphabet = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя«»№—–…ёЁ";
                if (!CyrillicFont.TryAddCharacters(alphabet, out var missing) && !string.IsNullOrEmpty(missing))
                {
                    Log.LogWarning("Font missing characters: " + missing);
                }
                if (!CyrillicFont.HasCharacter('Ж', false) || !CyrillicFont.HasCharacter('ё', false))
                {
                    // This Unity version can create OS Font wrappers without embedding the
                    // TrueType face data needed by TextCore, yielding an empty TMP atlas.
                    var builtIn = Resources.FindObjectsOfTypeAll<TMP_FontAsset>()
                        .FirstOrDefault(f => f && f.name.IndexOf("LiberationSans SDF - Fallback", StringComparison.OrdinalIgnoreCase) >= 0);
                    if (builtIn)
                    {
                        builtIn.TryAddCharacters(alphabet, out var stillMissing);
                        if (builtIn.HasCharacter('Ж', false) && builtIn.HasCharacter('ё', false))
                        {
                            CyrillicFont = builtIn;
                            Log.LogWarning("Used built-in LiberationSans fallback until exact VCR atlas becomes available.");
                        }
                        else
                        {
                            Log.LogWarning("Built-in fallback does not contain required Cyrillic glyphs: " + stillMissing);
                        }
                    }
                }
                if (!CyrillicFont.HasCharacter('Ж', false) || !CyrillicFont.HasCharacter('ё', false))
                {
                    Log.LogError("No valid Cyrillic TMP font generated. Original UI font remains unchanged.");
                    CyrillicFont = null;
                    _fontInit = true;
                    return;
                }
                if (TMP_Settings.fallbackFontAssets != null && !TMP_Settings.fallbackFontAssets.Contains(CyrillicFont))
                {
                    TMP_Settings.fallbackFontAssets.Add(CyrillicFont);
                }
                _fontInit = true;
                Log.LogInfo("Cyrillic font created: " + LegacyFont.name);
            }
            catch (Exception ex)
            {
                Log.LogError("Could not construct Cyrillic fallback font: " + ex);
            }
        }

        private void OnDestroy()
        {
            SceneManager.sceneLoaded -= OnSceneLoaded;
            if (_harmony != null) _harmony.UnpatchSelf();
            if (_registeredFontFile != null)
            {
                try { RemoveFontResourceEx(_registeredFontFile, 0x10, IntPtr.Zero); }
                catch { /* The process exits shortly after this MonoBehaviour is destroyed. */ }
                _registeredFontFile = null;
            }
        }

        [HarmonyPatch(typeof(DialogueManager), "StartDialogue")]
        internal static class DialoguePatch
        {
            private static void Prefix(ref Dialogue dialogue)
            {
                dialogue = TranslateDialogue(dialogue);
            }
        }
    }
}
