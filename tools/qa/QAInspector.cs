// Temporary quality-assurance plugin. Never include the DLL in the public mod archive.
// Press F11 while the gameplay scene is active to check all installed translations
// against the real dialogue TMP component, its dimensions, wrapping and fallback font.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using BepInEx;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;

[BepInPlugin("rtlc.sixcatsunder.qa-inspector", "RTLC QA Inspector (temporary)", "0.1.0")]
public sealed class QAInspector : BaseUnityPlugin
{

    private static string Decode(string encoded)
    {
        return encoded.Replace("\\n", "\n").Replace("\\r", "\r").Replace("\\t", "\t").Replace("\\\\", "\\");
    }

    private void Update()
    {
        if (Input.GetKeyDown(KeyCode.F11)) Check();
        // QA-only route for an end-screen rendering smoke test. Never include
        // this loader in the public plugin directory or claim a natural clear.
        if (Input.GetKeyDown(KeyCode.F7))
        {
            Logger.LogMessage("QA: Loading original scene index 2 to inspect end-screen assets (not gameplay completion).");
            SceneManager.LoadScene(2);
        }
        if (Input.GetKeyDown(KeyCode.F9))
        {
            var manager = UnityEngine.Object.FindObjectOfType<DialogueManager>();
            if (manager && manager.dialogueText)
            {
                manager.StopAllCoroutines();
                var testLine = File.ReadAllLines(Path.Combine(Paths.PluginPath, "RTLC.SixCatsUnder.RussianTranslate", "ru.tsv"))[6];
                var label = manager.dialogueText;
                label.rectTransform.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, 60f);
                label.overflowMode = TextOverflowModes.Truncate;
                label.text = Decode(testLine.Substring(testLine.IndexOf('\t') + 1));
                label.ForceMeshUpdate(true);
                Logger.LogMessage("F9 expanded rect test: height=" + label.rectTransform.rect.height +
                    " pivot=" + label.rectTransform.pivot + " anchors=" + label.rectTransform.anchorMin +
                    ".." + label.rectTransform.anchorMax + " overflowMode=" + label.overflowMode +
                    " lines=" + label.textInfo.lineCount + " isOverflow=" + label.isTextOverflowing);
            }
        }
        if (Input.GetKeyDown(KeyCode.F10))
        {
            var manager = UnityEngine.Object.FindObjectOfType<DialogueManager>();
            if (manager && manager.dialogueText)
            {
                manager.StopAllCoroutines();
                var testLine = File.ReadAllLines(Path.Combine(Paths.PluginPath, "RTLC.SixCatsUnder.RussianTranslate", "ru.tsv"))[6];
                manager.dialogueText.overflowMode = TextOverflowModes.Overflow;
                manager.dialogueText.text = Decode(testLine.Substring(testLine.IndexOf('\t') + 1));
                manager.dialogueText.ForceMeshUpdate(true);
                Logger.LogMessage("F10 overflow test: " + manager.dialogueText.overflowMode +
                    " lines=" + manager.dialogueText.textInfo.lineCount +
                    " isOverflow=" + manager.dialogueText.isTextOverflowing);
            }
        }
    }

    private void Check()
    {
        var manager = UnityEngine.Object.FindObjectOfType<DialogueManager>();
        if (!manager || !manager.dialogueText)
        {
            Logger.LogWarning("QA: no active DialogueManager, use this in scene 1.");
            return;
        }
        var translation = Path.Combine(Paths.PluginPath, "RTLC.SixCatsUnder.RussianTranslate", "ru.tsv");
        if (!File.Exists(translation))
        {
            Logger.LogError("QA: translation file missing " + translation);
            return;
        }
        var label = manager.dialogueText;
        var sourceText = label.text;
        var width = label.rectTransform.rect.width;
        var height = label.rectTransform.rect.height;
        var margin = label.margin;
        var allowedWidth = Math.Max(1f, width - margin.x - margin.z);
        var allowedHeight = Math.Max(1f, height - margin.y - margin.w);
        var font = label.font;

        var records = new List<string>();
        records.Add("QA Inspector Six Cats Under " + DateTime.Now.ToString("o"));
        records.Add("TMP font=" + (font ? font.name : "null") + " fontSize=" + label.fontSize +
            " rect=" + width + "x" + height + " usable=" + allowedWidth + "x" + allowedHeight +
            " margins=" + margin + " wrapping=" + label.enableWordWrapping +
            " overflowMode=" + label.overflowMode + " lineSpacing=" + label.lineSpacing +
            " alignment=" + label.alignment);
        if (font)
        {
            foreach (char c in "ЁёЙйЩщЪъ«»…")
            {
                records.Add("GLYPH U+" + ((int)c).ToString("X4") + " " + c + " " + font.HasCharacter(c, true));
            }
        }
        var errors = 0;
        var maxHeight = 0f;
        var maxLineCount = 0;
        var row = 0;
        try
        {
            foreach (var line in File.ReadAllLines(translation, System.Text.Encoding.UTF8))
            {
                if (line.Length == 0 || line[0] == '#') continue;
                var separator = line.IndexOf('\t');
                if (separator <= 0) continue;
                row++;
                var translated = Decode(line.Substring(separator + 1));
                var preferred = label.GetPreferredValues(translated, allowedWidth, 100000f);
                maxHeight = Math.Max(maxHeight, preferred.y);
                label.text = translated;
                label.ForceMeshUpdate(true);
                var lineCount = label.textInfo == null ? 0 : label.textInfo.lineCount;
                maxLineCount = Math.Max(maxLineCount, lineCount);
                var overflow = label.isTextOverflowing;
                var bad = preferred.y > allowedHeight + 0.1f || overflow || lineCount > 3;
                if (bad) errors++;
                records.Add((bad ? "FAIL " : "PASS ") + row.ToString("D2") +
                    " height=" + preferred.y.ToString("0.00") +
                    " lines=" + lineCount + " overflow=" + overflow +
                    " value=" + translated.Replace("\n", " | "));
            }
        }
        catch (Exception ex)
        {
            records.Add("CRITICAL: " + ex);
            errors++;
        }
        finally
        {
            label.text = sourceText;
            label.ForceMeshUpdate(true);
        }
        records.Add("TOTAL " + row + " FAILED " + errors + " MaxPreferredHeight=" + maxHeight.ToString("0.00") +
            " MaxLines=" + maxLineCount);
        var output = Path.Combine(Paths.BepInExRootPath, "QAInspector-result.txt");
        File.WriteAllLines(output, records.ToArray());
        Logger.LogMessage("QA: " + row + " rows, failed " + errors + ", maxHeight " + maxHeight +
            ", maxLines " + maxLineCount + "; report " + output);
    }
}
