# Font audit: Six Cats Under (Windows Mono build)

**Public release update:** use `Fonts/RTLC-PixelMono.ttf` and `Fonts/OFL.txt`. The previous VCR Cyrillic TTF was a local QA candidate and its duplicate has been removed from this project; the source copy in the separate MessageFromDeepSpace project remains intact. See [FONT_LICENSE.md](FONT_LICENSE.md) for primary sources and the distribution decision.

Original assets read without modifying the game. The build strips MonoBehaviour type trees; UnityPy header reads and the validated TMP 1.1.0 character-table layout were used. Reproduce from the project root:

```powershell
python tools/font_audit.py --game-data "$env:USERPROFILE\Desktop\Six Catrs Under\Six Cats Under_Data" --font Fonts/RTLC-PixelMono.ttf
```

## Inventory

| Resource | Path ID | Role |
|---|---:|---|
| resources.assets: LiberationSans | 29 | Embedded source font, 350200 bytes; Russian 66/66, SIL OFL 1.1 |
| resources.assets: LiberationSans SDF - Fallback | 31 | TMP fallback with source font 29, dynamic |
| resources.assets: LiberationSans SDF | 32 | TMP standard atlas, not the dialogue style |
| resources.assets: VCR_OSD_MONO_1 | 33 | Actual pixel dialogue font, static, 191 characters, Russian 0/66; source TTF reference absent |

All three serialized TextMeshProUGUI objects are in level1: path 890 `Text (TMP)`, 891 `Dialogue`, 892 `Name`. Their font pointer is external file index 5 (`resources.assets`), path 33. No legacy UI Text or additional TMP text component was found. Other visible text rendered as textures must be addressed separately. Original VCR face point size 104; cap height 76; line height approximately 101.56; fixed glyph advance 61.

## Historical local test font (not for distribution)

The former `Fonts/vcr.ttf` was a byte-for-byte copy of the user's existing `RTLC.MessageFromDeepSpace.RussianTranstale/data/fonts/vcr.ttf` (80600 bytes). SHA256: `933231C2E40DF24FF5296445C9980C15560AAFCCE4CCBB2FF1323C606822C562`.

Font family `VCR OSD Mono`, style `Regular`, name version `1.001 March 31, 2015`; designer field `MrManet`. Russian coverage 66/66 including Ё/ё. All Russian advances equal 1200 units, matching Latin A, with 2048 UPM: 60.9375 at 104 pt, effectively identical to the original TMP atlas advance 61. The file contains «», …, and ASCII hyphen, but lacks U+2011, U+2013, U+2014 and U+2116. Avoid those missing characters or use the existing LiberationSans fallback.

## Runtime integration

The following FR_PRIVATE approach is historical and failed in the player. The production integration uses the direct-byte static factory and the licensed RTLC Pixel Mono replacement described below.

Preserve `VCR_OSD_MONO_1` and its material, append a dynamic VCR asset to its fallback list, so original Latin glyphs remain unchanged. On Windows, register the local test TTF with `AddFontResourceExW(path, FR_PRIVATE, IntPtr.Zero)` and obtain `Font.CreateDynamicFontFromOSFont("VCR OSD Mono", 104)`. Use TMP dynamic SDF at 104 sampling size and approximately 8-10 pixel padding, 1024x1024 atlas; validate `TryAddCharacters` for Russian. Keep existing LiberationSans fallback after the VCR fallback for punctuation. Confirm actual face family, per-glyph coverage, and baseline visually at runtime; font registration success alone does not establish that Unity selected the file.

## Licensing and limits

## Runtime follow-up: Unity 2019.2.6f1

The game log showed successful private Windows registration, but every requested character was reported missing, including characters present in the TTF. The exact game assemblies explain why: `TMP_FontAsset.CreateFontAsset(Font,...)` ignores the return code of `FontEngine.LoadFontFace(Font,int)`. `TryAddCharacters(string,out string)` reloads the same Unity Font and returns the entire input as missing if loading fails. A successful GDI registration and `Font.HasCharacter` therefore do not establish that TextCore can read the source face. The native error itself was not logged in the initial run.

`src/EmbeddedFontFactory.cs` bypasses GDI and the dynamic Unity Font. It calls public `FontEngine.LoadFontFace(byte[],int)` at 104 pt, checks each of 69 code points with `TryGetGlyphIndex`, builds an Alpha8 SDF atlas using the exact game version's internal `TryAddGlyphsToTexture` via reflection, then constructs a static TMP 1.1.0 asset and verifies all lookup entries. It returns null on failure so the caller can fall back to the embedded dynamic LiberationSans asset. The Release build passed with zero warnings/errors; actual native rasterization and visual fidelity must be confirmed in the player log and screenshots.

The local Unity Hub Editors folder contains 2020.3.35f1, 2021.2.14f1, 2021.3.0f1, 2022.3.22f1, 2022.3.62f2 and 2022.3.9f1; a separate 2021.1.4f1 installation is present. No 2019.2 editor was found in the checked installation directories, so a version-matched offline AssetBundle was not generated. `Font.GetOSInstalledFontNames()` and `GetPathsToOSFonts()` exist in the game's TextRenderingModule, but cannot resolve the native TextCore load issue on their own.

## Public release replacement: RTLC Pixel Mono

The new font is derived exclusively from the official Departure Mono v1.500 OFL release. It is not a derivative of the unverified VCR binary. The original source archive is retained as `tools/font_departure_source.zip`; the build script is `tools/font_build_ofl.py`. The runtime factory now checks 73 code points (66 Russian letters plus «», ellipsis, en/em dash, numero sign and non-breaking hyphen). The font contains 168 mapped characters, including all printable ASCII.

| Metric | VCR QA binary | RTLC Pixel Mono |
|---|---:|---:|
| Units per em | 2048 | 2048 |
| Fixed advance | 1200 | 1200 |
| Cap line | 1500 | 1500 |
| x-height | 1200 | 1150 |
| A/А bounds | 100,100–1100,1500 | 100,100–1100,1500 |
| Ж bounds | 100,100–1100,1500 | 100,100–1100,1500 |
| Ё top | 1700 | 1850 |
| ё top | 1500 | 1500 |
| Ц/Щ bottom | -100 | -250 |
| hhea ascender | 1800 | 1800 |
| hhea descent / gap | 0 / 200 | -250 / 0 |
| 33-letter alphabet at 58px (Pillow/FreeType advance) | 1122 px | 1122 px |
| Russian coverage | 66/66 | 66/66 |
| Additional punctuation | missing – — № ‑ | all four |

Visual comparison was rendered and inspected in `tools/font_comparison.png`: both have monospaced square-pixel geometry, comparable body width and cap size. Individual shapes and vertical metrics are deliberately not identical: Departure Mono has taller accents, lower descenders, and slightly shorter lowercase letters. The screenshot confirms readable Ё/ё and all Russian letters. The original Latin glyphs remain in the game's VCR atlas; this replacement supplies only missing characters. Native in-player verification of the new font is assigned to the integration agent.

The original author Riciery Leal confirms commercial use on [DaFont](https://www.dafont.com/font-comment.php?file=vcr_osd_mono), and the [original listing](https://www.dafont.com/vcr-osd-mono.font) labels it 100% free. The local Cyrillic variant has no embedded license statement and its Cyrillic contributor is unidentified. This is a local QA candidate only; permission to redistribute that modified binary publicly is not established by the original author's commercial-use statement. Do not publish it without clearing derivative provenance and redistribution terms. The already-installed LiberationSans source is a legally workable runtime fallback without redistributing any file, but has a different visual style; the original game's Latin glyphs still remain unchanged. Runtime screenshot verification belongs to the integration test.
