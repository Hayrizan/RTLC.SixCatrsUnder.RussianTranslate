# Font redistribution decision

Public package: **Fonts/RTLC-PixelMono.ttf** and **Fonts/OFL.txt**. Do not bundle the earlier VCR Cyrillic binary.

## Original and Cyrillic VCR provenance

- Riciery Santos Leal (mrmanet), [author's DaFont listing](https://www.dafont.com/vcr-osd-mono.font), identifies VCR OSD Mono, 2014/2015; the [author's own comment of February 24, 2017](https://www.dafont.com/font-comment.php?file=vcr_osd_mono) confirms free commercial use. This does not explicitly authorize modifying and redistributing derivatives.
- A separately catalogued [Daymarius Cyrillic version](https://old.fonts-online.ru/font/VCR-OSD-Mono-%5BRUS-by-Daymarius%5D) has family name VCR OSD Mono [RUS by Daymarius], version August 17, 2018, and a description identifying Daymarius's Cyrillic work. This is a secondary catalog, not a license grant by Daymarius.
- [mrtcnbykl's Unity Asset Store compilation](https://assetstore.unity.com/packages/2d/fonts/vcr-osd-mono-turkic-cyrillic-408490) independently identifies Daymarius as the Cyrillic designer, but the uploader explicitly refers users to both earlier designers for their licensing terms. The Unity Asset Store EULA is not an OFL license for the original or the Cyrillic derivative.
- Local QA binary SHA-256 `933231c2e40df24ff5296445c9980c15560aafcce4ccbb2ff1323c606822c562` reports family VCR OSD Mono, version 1.001 March 31, 2015, designer MrManet; no copyright or license metadata, and no Daymarius name. It contains Russian Cyrillic, unlike the game's static atlas. These metadata do not establish that the exact file is Daymarius's version; the original source/permission for this precise modified binary remains unverified. A primary archive download was blocked by the local network proxy. No claim is made that the binary is unlawful; its redistribution permission is simply unproven.

## Open replacement

Original: Departure Mono v1.500 by Helena Zhang. Official [website](https://departuremono.com/), [source repository](https://github.com/rektdeckard/departure-mono), [release and changelog](https://github.com/rektdeckard/departure-mono/releases/tag/v1.500), [release archive](https://github.com/rektdeckard/departure-mono/releases/download/v1.500/DepartureMono-1.500.zip).

Official release OTF SHA-256: `4d53f663155cf8bf7ffc8e688776e719625f7bbb80a8d90073438b249261a2e0`. The archive contains LICENSE with Copyright 2022–2024 Helena Zhang (helenazhang.com), SIL Open Font License 1.1. No Reserved Font Name is specified following the copyright statement. The modified font nonetheless uses a completely new family, full name, unique identifier and PostScript name: RTLC Pixel Mono / RTLC Pixel Mono Regular / RTLC Pixel Mono 1.000 / RTLCPixelMono-Regular. The original author is credited, not presented as endorsing the derivative. See the [official SIL OFL FAQ](https://openfontlicense.org/ofl-faq/) for permitted modification and bundling.

The derivative is generated only from Departure Mono outlines with new TrueType tables (CFF-to-quadratic conversion, subset, centering, scaling and fixed advance). No outlines from VCR OSD Mono are copied. Source geometry and target metric constants are separated in `tools/font_build_ofl.py`. The derivative remains OFL 1.1; the license applies to the font, not the mod's independent code.

## Reproducibility

Download and unpack the official release archive into a working directory (an unchanged copy of the release archive is also retained in `tools/font_departure_source.zip`), then run:

```powershell
python tools/font_build_ofl.py path/to/DepartureMono-Regular.otf Fonts/RTLC-PixelMono.ttf
```

Output SHA-256: `78c4b52255bbfb3db362c511fe9e616f47ef007bdd2e40caa0b624d503e023dc`. A separate rebuild reproduced this binary byte-for-byte; all 167 non-space mapped code points have nonempty TrueType contours and FreeType raster pixels. Keep the full license and copyright notices with the public font. Do not include VCR's local QA binary in public archives or source control. The original Departure Mono OTF is available through the official release; no third-party mirror is needed.
