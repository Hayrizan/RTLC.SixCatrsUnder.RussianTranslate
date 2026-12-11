"""Validate complete public Six Cats Under ZIP, source package and SHA256 manifest.

Run: python tools/release_verify.py dist/RTLC.SixCatsUnder.RussianTranslate-v0.2.1.zip
Standard library only. Does not modify files.
"""

import argparse
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path

PREFIX = "BepInEx/plugins/RTLC.SixCatsUnder.RussianTranslate/"
REQUIRED = {
    "winhttp.dll", "doorstop_config.ini", "BepInEx/core/BepInEx.dll",
    PREFIX + "RTLC.SixCatsUnder.RussianTranslate.dll",
    PREFIX + "ru.tsv", PREFIX + "Fonts/RTLC-PixelMono.ttf",
    PREFIX + "Fonts/OFL.txt", "Source/src/Plugin.cs",
    "Source/src/EmbeddedFontFactory.cs", "Source/src/TextureTranslator.cs",
    "Source/RTLC.SixCatsUnder.RussianTranslate.csproj",
    "Source/Translations/ru.tsv", "Source/Translations/ru.json",
    "Source/Textures/SixCatsUnder.png", "Source/Textures/Play.png",
    "Source/Textures/EXIT.png", "Source/Textures/dragtomove.png",
    "Source/Textures/CONTINUE_.png",
    "Source/Textures/controlsAnimation_291x39.png",
    "Source/Fonts/RTLC-PixelMono.ttf", "Source/Fonts/OFL.txt",
    "Source/docs/FONT_LICENSE.md", "Source/docs/RELEASE_QA.md",
    "Source/docs/LITERARY_AUDIT.md", "Source/tools/extract_translate.py",
    "Source/tools/release_verify.py", "Source/tools/build.ps1",
    "LICENSES/BepInEx-MIT.txt", "LICENSES/UnityDoorstop-LGPL-2.1.txt",
    "LICENSES/HarmonyX-MIT.txt", "LICENSES/THIRD_PARTY_NOTICES.md",
    "SHA256SUMS.txt", "README.md",
}
FORBIDDEN = re.compile(r"(?:^|/)(?:vcr\.ttf|Assembly-CSharp\.dll|QAInspector\.dll|font_departure_source\.zip|research)(?:/|$)", re.I)


def verify(archive: Path):
    with zipfile.ZipFile(archive) as z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        all_names = set(names)
        if len(all_names) != len(names):
            raise RuntimeError("Archive contains duplicate filenames")
        missing = REQUIRED - all_names
        if missing:
            raise RuntimeError("Archive missing required content: " + ", ".join(sorted(missing)))
        bad = [n for n in names if FORBIDDEN.search(n)]
        if bad:
            raise RuntimeError("Proprietary game/legacy font/QA DLL inside public ZIP: " + ", ".join(bad))
        corrupt = z.testzip()
        if corrupt:
            raise RuntimeError("ZIP CRC failure: " + corrupt)

        hash_lines = z.read("SHA256SUMS.txt").decode("utf-8").splitlines()
        seen = set()
        for line in hash_lines:
            match = re.fullmatch(r"([0-9a-f]{64})  (\S.*)", line)
            if not match:
                raise RuntimeError("Bad manifest line: " + repr(line))
            sha, filename = match.groups()
            if filename in seen or filename == "SHA256SUMS.txt":
                raise RuntimeError("Manifest duplicate/recursive SHA record " + filename)
            if filename not in all_names:
                raise RuntimeError("Missing manifest file: " + filename)
            actual = hashlib.sha256(z.read(filename)).hexdigest()
            if actual != sha:
                raise RuntimeError("Manifest SHA mismatch: " + filename)
            seen.add(filename)
        if seen != all_names - {"SHA256SUMS.txt"}:
            raise RuntimeError("Manifest does not cover every ZIP member")

        for asset in ("ru.tsv", "Fonts/RTLC-PixelMono.ttf", "Fonts/OFL.txt"):
            a, b = PREFIX + asset, "Source/" + ("Translations/" if asset == "ru.tsv" else "") + asset
            if z.read(a) != z.read(b):
                raise RuntimeError("Installed asset differs from source asset: " + asset)
        rows = [line for line in z.read(PREFIX + "ru.tsv").decode("utf-8-sig").splitlines() if line and not line.startswith("#")]
        if len(rows) != 62 or any("\t" not in line for line in rows):
            raise RuntimeError("Unexpected text-corpus size or malformed TSV: " + str(len(rows)))
        fontsha = hashlib.sha256(z.read(PREFIX + "Fonts/RTLC-PixelMono.ttf")).hexdigest()
        if fontsha != "78c4b52255bbfb3db362c511fe9e616f47ef007bdd2e40caa0b624d503e023dc":
            raise RuntimeError("Unrecognized nonlicensed font binary")
        if "OFL" not in z.read(PREFIX + "Fonts/OFL.txt").decode("utf-8", "replace"):
            raise RuntimeError("No valid SIL OFL license was bundled")
        print("PASS: ZIP CRC, SHA256 manifest, source reproducibility, 62 translations, OFL font,")
        print(f"      {len(all_names)} files, public asset policy; archive size {archive.stat().st_size} bytes")
        print("ZIP_SHA256", hashlib.sha256(archive.read_bytes()).hexdigest().upper())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        verify(args.archive)
    except Exception as exc:
        print("FAIL:", exc, file=sys.stderr)
        sys.exit(1)
