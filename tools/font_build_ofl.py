"""Rebuild RTLC Pixel Mono from official Departure Mono v1.500 OTF.

No outlines from VCR OSD Mono are used. Target dimensions are numerical
compatibility metrics only. Requires fontTools.
"""
import argparse
import hashlib
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

RUSSIAN = {0x401, 0x451, *range(0x410, 0x450)}
PUNCT = {0xAB, 0xBB, 0x2026, 0x2013, 0x2014, 0x2116, 0x2011}
REQUIRED = RUSSIAN | PUNCT | set(range(32, 127))
SOURCE_SHA256 = '4d53f663155cf8bf7ffc8e688776e719625f7bbb80a8d90073438b249261a2e0'


def build(source, destination):
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    if source_hash != SOURCE_SHA256:
        raise ValueError('Expected the exact official Departure Mono v1.500 OTF; got ' + source_hash)
    f = TTFont(source)
    cmap = f.getBestCmap()
    cmap.setdefault(0x2011, cmap[0x2d])  # non-breaking hyphen uses OFL hyphen outline
    assert not REQUIRED - cmap.keys(), sorted(REQUIRED - cmap.keys())
    assert f['head'].unitsPerEm == 550
    glyphset = f.getGlyphSet()
    glyphs, metrics, outmap = {}, {}, {}
    for cp in [None, *sorted(REQUIRED)]:
        original = '.notdef' if cp is None else cmap[cp]
        name = '.notdef' if cp is None else 'uni%04X' % cp
        bounds = BoundsPen(glyphset)
        glyphset[original].draw(bounds)
        pen = TTGlyphPen(None)
        if bounds.bounds:
            xmin, ymin, xmax, ymax = bounds.bounds
            width = xmax-xmin
            sx = min(4.0, 1000/width) if width else 4.0
            tx = (1200-width*sx)/2-xmin*sx
            # Preserve a readable descender and match the original pixel font's
            # cap height 1500/2048, baseline offset 100, and x-height ~1200.
            glyphset[original].draw(TransformPen(Cu2QuPen(pen, 1.0, reverse_direction=True),
                                               (sx, 0, 0, 3.5, tx, 100)))
            lsb = round((1200-width*sx)/2)
        else:
            lsb = 0
        glyphs[name] = pen.glyph()
        metrics[name] = (1200, lsb)
        if cp is not None:
            outmap[cp] = name
    fb = FontBuilder(2048, isTTF=True)
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap(outmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=1800, descent=-250, lineGap=0)
    fb.setupNameTable({
        'familyName': 'RTLC Pixel Mono', 'styleName': 'Regular',
        'uniqueFontIdentifier': 'RTLC Pixel Mono 1.000',
        'fullName': 'RTLC Pixel Mono Regular', 'psName': 'RTLCPixelMono-Regular',
        'version': 'Version 1.000',
        'copyright': 'Copyright 2022–2024 Helena Zhang (helenazhang.com). Modifications 2026 RTLC TEAM.',
        'licenseDescription': 'Licensed under the SIL Open Font License, Version 1.1.',
        'licenseInfoURL': 'https://openfontlicense.org',
        'manufacturer': 'RTLC TEAM',
        'designer': 'Helena Zhang; metric adaptation by RTLC TEAM',
        'description': 'Derived from Departure Mono v1.500. Subset, quadratic outlines and metric adaptation.',
    })
    fb.setupOS2(sTypoAscender=1800, sTypoDescender=-250, sTypoLineGap=0,
                usWinAscent=1950, usWinDescent=450, sCapHeight=1500, sxHeight=1150,
                fsSelection=0x40)
    fb.setupPost(isFixedPitch=1)
    fb.font['head'].created = fb.font['head'].modified = 3786912000
    fb.font.recalcTimestamp = False
    fb.save(destination)
    check = TTFont(destination)
    assert REQUIRED <= check.getBestCmap().keys()
    assert all(check['hmtx'][n][0] == 1200 for n in check.getBestCmap().values())
    print('source sha256', source_hash)
    print('output sha256', hashlib.sha256(destination.read_bytes()).hexdigest())
    print('coverage', len(REQUIRED), 'advance', 1200/2048, 'glyph count', len(glyphs))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('destination', type=Path)
    a = p.parse_args()
    build(a.source, a.destination)
