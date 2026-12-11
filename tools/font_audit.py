"""Read-only font inventory for the original Six Cats Under Windows build.

Usage: python tools/font_audit.py --game-data PATH --font Fonts/vcr.ttf
Requires UnityPy and fontTools. Does not write game assets.
"""
import argparse
import hashlib
import io
import struct
from pathlib import Path

import UnityPy
from fontTools.ttLib import TTFont

RUSSIAN = {0x401, 0x451, *range(0x410, 0x450)}


def report_ttf(data):
    font = TTFont(io.BytesIO(data))
    cmap = font.getBestCmap()
    missing = RUSSIAN - cmap.keys()
    advances = sorted({font['hmtx'][cmap[c]][0] for c in RUSSIAN & cmap.keys()})
    print('  family:', font['name'].getDebugName(1), 'style:', font['name'].getDebugName(2))
    print('  SHA256:', hashlib.sha256(data).hexdigest())
    print('  Russian:', 66-len(missing), '/66; missing:', sorted(missing))
    print('  units/em:', font['head'].unitsPerEm, 'Russian advances:', advances)
    print('  license:', font['name'].getDebugName(13))
    return not missing


def audit(game_data, local_font):
    paths = sorted(p for p in game_data.iterdir() if p.suffix == '.assets' or p.name.startswith('level'))
    env = UnityPy.load(*map(str, paths))
    vcr_found = False
    for obj in env.objects:
        if obj.type.name == 'Font':
            tree = obj.read_typetree()
            print(obj.assets_file.name, obj.path_id, tree['m_Name'])
            report_ttf(bytes(tree['m_FontData']))
        elif obj.type.name == 'MonoBehaviour':
            # Player-build typetrees are stripped; deserialize MonoBehaviour header only.
            mono = obj.read(check_read=False)
            if not mono.m_Script.path_id:
                continue
            script = mono.m_Script.read()
            if script.m_ClassName == 'TMP_FontAsset':
                print(obj.assets_file.name, obj.path_id, mono.m_Name)
                if mono.m_Name == 'VCR_OSD_MONO_1':
                    # Build-specific TMP 1.1.0 character table. Validate record count and layout.
                    raw = obj.get_raw_data()
                    count, = struct.unpack_from('<I', raw, 9304)
                    assert count == 191, 'Unexpected atlas layout; update audit for new build'
                    records = [struct.unpack_from('<4I', raw, 9308+i*16) for i in range(count)]
                    assert all(r[0] == 1 and r[3] == 0x3f800000 for r in records)
                    assert records[0][1] == 32 and records[-1][1] == 0x2122
                    codes = {r[1] for r in records}
                    print('  atlas characters:', len(codes), 'Russian:', len(codes & RUSSIAN))
                    vcr_found = True
            elif script.m_ClassName in ('TextMeshPro', 'TextMeshProUGUI', 'Text'):
                go = mono.m_GameObject.read()
                print(obj.assets_file.name, obj.path_id, script.m_ClassName, go.m_Name)
    assert vcr_found, 'VCR font asset missing'
    if local_font:
        print(local_font)
        assert report_ttf(local_font.read_bytes()), 'Russian characters missing from candidate font'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-data', type=Path, required=True)
    parser.add_argument('--font', type=Path)
    args = parser.parse_args()
    audit(args.game_data, args.font)
