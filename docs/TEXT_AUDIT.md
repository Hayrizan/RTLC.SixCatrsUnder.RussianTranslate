# Six Cats Under: text audit

Source: installed Windows Unity Mono game `Six Cats Under_Data` (original files read only). UnityPy 1.25.0 and ilspycmd 11.1.0.9782 were used.

## Coverage

- 265 MonoBehaviour objects across all assets; all three scenes inspected (19, 222, 16 components respectively).
- 55 DialogueTrigger components in level1, one empty; 76 sentence occurrences, 61 distinct nonempty sentences. All speaker names empty. No dialogue in level0 or level2.
- Three TextMeshProUGUI objects (level1 path IDs 890, 891, 892): two empty and one `Nyaaa~`.
- Two TextAssets in resources.assets contain TMP line-breaking character sets; not localizable narrative.
- Menu and ending levels contain Image components, not TMP/legacy Text. Raster lettering is documented independently in `ASSET_AUDIT.md` (six translated textures, original names/branding retained). Button event names `Play`, `Exit`, `Resume`, `QuitGame`, `DisplayNextSentence` are code identifiers, not display labels.
- The independent `Textures/_audit/scene_strings.json` extraction agrees exactly with the 62 dictionary keys and 77 nonempty text occurrences. Both empty TMP labels and the one empty dialogue trigger are intentional. The native Windows window caption comes from `PlayerSettings.productName = Six Cats Under`; this is application metadata, separate from the translated in-game title. `companyName = Team Bean Loop` is unchanged.
- All 80 AnimationClips were inspected for animation events. Event functions are gameplay identifiers (13 distinct names); no nonempty string arguments. No native TextMesh/GUIText objects or legacy Text/InputField components were found. GUISkin is a Unity resource, not a game script displaying text.

## Runtime integration

`DialogueTrigger.TriggerDialogue()` invokes `DialogueManager.StartDialogue(Dialogue)`. The latter assigns `nameText.text` and enqueues complete `dialogue.sentences`; `TypeSentence` reveals them character-by-character. Translate full strings before enqueueing, preferably via a cloned Dialogue passed to the original method. No format arguments or interpolated dialogue strings were found in the decompiled assembly. Do not translate partial typewriter output. Translate the initial TMP `Nyaaa~` separately.

Final audit: the only non-Unity/non-framework managed game assembly is Assembly-CSharp.dll. The full C# and IL disassembly contains 28 `ldstr` occurrences, all empty, debug logs, editor headers (attributes in C#), object names, component names or animator identifiers. Exactly three TMP `set_text` calls (name, clear, append); no other display writes, OnGUI, GUI.Button, GUILayout, GUIContent, SetText, String.Format or tween text. Inspect `tools/text_runtime_decompiled.cs` and `tools/text_runtime_il.txt` for local evidence. These are inspection outputs, not plugin source or release payload.

## Translation and fit

`Translations/ru.tsv` has exact English keys and Russian values, no header or BOM, one entry per line; tabs/newlines/backslashes are escaped. `ru.json` is the equivalent dictionary with native JSON escaping. Final reflow minimizes uneven lines and avoids leaving short prepositions/conjunctions at the end of lines when possible. All strings are NFC, with native Russian «quotes», ё and U+2026 ellipses; no Latin characters or unsupported dashes. Reviewed each line against its source and owning GameObject, including Fishfood dialogue, fishBowl Empty, Handle, Hand, Deco and CatTreeCatBot.

Dialogue box (level1 object 891) originally has RectTransform size 278.82 × 50, horizontal local scale 0.64457, TMP size 14 and top margin 7. The literary revision 0.2.1 contains **7 one-line, 19 two-line and 36 three-line texts**; widest text line by actual hmtx is 254.30 units. The earlier 0.2.0 audit found that 28 then-current three-line entries were truncated in the original UI's 43 usable height units. The production plugin extends the dialogue TMP rect to 60 (usable 53), leaving size 14, line spacing 0 and the speech bubble unchanged. Real Unity TMP preferred height for a three-line text is 51.78. **After the 0.2.1 literary revision, in-game QA: 62 PASS, 0 FAIL, maximum 3 lines, no overflow.** All target glyphs and ЁёЙйЩщЪъ«»… are present. See `docs/LITERARY_AUDIT.md` and `docs/RELEASE_QA.md` for context and acceptance evidence.

Runtime verification used a temporary, separately compiled BepInEx QAInspector on the real game dialogue component, with `GetPreferredValues`, `ForceMeshUpdate`, `textInfo.lineCount`, `isTextOverflowing`, and `TMP_FontAsset.HasCharacter` fallback resolution. It restored the previous text after the check. The temporary diagnostic DLL is not included in the public install. No universal font-size reduction is needed.

## Reproduce

```powershell
$g = Join-Path $env:USERPROFILE 'Desktop\Six Catrs Under\Six Cats Under_Data'
python tools/extract_text.py $g | Set-Content -Encoding utf8 tools/extract_raw.json
python tools/extract_translate.py
python tools/extract_verify.py $g
ilspycmd (Join-Path $g 'Managed\Assembly-CSharp.dll') | Set-Content -Encoding utf8 tools/text_runtime_decompiled.cs
ilspycmd -il (Join-Path $g 'Managed\Assembly-CSharp.dll') | Set-Content -Encoding utf8 tools/text_runtime_il.txt
python tools/text_runtime_audit.py $g
```

Verification parses each serialized DialogueTrigger name and sentence array by actual length and alignment and confirms the complete object is consumed. It checks exact source key equality against the translated table, yielding 62 distinct keys and 77 occurrences (including initial TMP text), 100% coverage of serialized display strings. The independent audit also compares TSV/JSON values, animation events, IL display calls, font cmap and advances. Texture lettering and native window caption are outside this count. The separate runtime QA proved that all 62 strings now fit in the game text rectangle, but did not prove every trigger is naturally reachable in one playthrough.
