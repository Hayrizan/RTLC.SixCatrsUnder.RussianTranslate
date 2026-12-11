"""Independent coverage, optional IL inventory, and offline typography checks.

Run against your own installed game. The text inventory is generated locally;
original game assets and decompiled IL must not be committed to this repository.
"""
import collections, json, re, subprocess, sys, unicodedata
from pathlib import Path
import UnityPy
from fontTools.ttLib import TTFont

base = Path(__file__).resolve().parents[1]
game_data = Path(sys.argv[1])
if game_data.is_dir():
    originals = [p for p in game_data.iterdir() if p.suffix == '.assets' or
                 (p.name.startswith('level') and p.name[5:].isdigit())]
    assert originals, 'Unity data directory contains no scene or asset files'
    env = UnityPy.load(*map(str, originals))
else:
    env = UnityPy.load(str(game_data))
table = json.loads((base/'Translations/ru.json').read_text(encoding='utf-8'))
def unescape(s):
    return re.sub(r'\\([nrt\\])', lambda m: {'n':'\n','r':'\r','t':'\t','\\':'\\'}[m[1]],s)
raw = (base/'Translations/ru.tsv').read_bytes()
assert not raw.startswith(b'\xef\xbb\xbf')
rows = [tuple(map(unescape,l.split('\t'))) for l in raw.decode('utf-8').splitlines()]
assert len(rows)==len(dict(rows))==len(table)==62 and dict(rows)==table
inventory_file = base / 'Textures/_audit/scene_strings.json'
if not inventory_file.exists():
    if not game_data.is_dir():
        raise SystemExit('Pass the installed Six Cats Under_Data directory to generate the scene inventory')
    subprocess.run([sys.executable, str(base/'tools/texture_scene_strings.py'),
                    str(game_data), '--output', str(inventory_file)], check=True)
independent = json.loads(inventory_file.read_text(encoding='utf-8-sig'))
actual = [s['text'] for r in independent['records'] if r['script'] in ('DialogueTrigger','TextMeshProUGUI') for s in r['strings']]
assert set(actual)==set(table) and len(actual)==77
types = collections.Counter(o.type.name for o in env.objects)
components = collections.Counter()
events = collections.Counter()
args = []
assets = []
for o in env.objects:
    if o.type.name=='MonoBehaviour':
        c=o.read(check_read=False).m_Script.read().m_ClassName
        components[c]+=1
    elif o.type.name=='AnimationClip':
        tree=o.read_typetree()
        for event in tree.get('m_Events',[]):
            events[event.get('functionName','')]+=1
            for k,v in event.items():
                if isinstance(v,str) and v and k!='functionName': args.append((tree['m_Name'],k,v))
    elif o.type.name=='TextAsset':
        assets.append(o.read().m_Name)
assert not any(k in types for k in ('TextMesh','GUIText'))
assert not any(k in components for k in ('Text','TextMeshPro','GUIText','InputField','TMP_InputField'))
assert components['TextMeshProUGUI']==3
il_file = base / 'tools/text_runtime_il.txt'
il_audited = il_file.exists()
literals = []
if il_audited:
    # Optional decompilation is local-only, never part of a public source release.
    il = il_file.read_text(encoding='utf-8-sig')
    literals = re.findall(r'\bldstr\s+"([^"\n]*)"', il)
    assert il.count('TMPro.TMP_Text::set_text(string)') == 3
    assert not re.search(r'\bOnGUI\b|UnityEngine\.GUI::|UnityEngine\.GUILayout::|GUIContent::|::SetText\(|System\.String::Format\(|Tween', il)
font=TTFont(base/'Fonts/RTLC-PixelMono.ttf')
cmap=font.getBestCmap(); units=font['head'].unitsPerEm
required=set(''.join(table.values()))-{'\n'}
assert all(ord(c) in cmap for c in required|set('ЁёЙйЩщЪъ«»…'))
assert all(unicodedata.is_normalized('NFC',v) for v in table.values())
assert all(not re.search('[a-zA-Z]|\\.\\.\\.|[\\u2013\\u2014]',v) for v in table.values())
assert all(v.count('«')==v.count('»') for v in table.values())
widths=[sum(font['hmtx'][cmap[ord(c)]][0] for c in line)*14/units for v in table.values() for line in v.splitlines()]
lines=collections.Counter(len(v.splitlines()) for v in table.values())
assert max(lines)<=3 and max(widths)<=278.82
height=3*(font['hhea'].ascent-font['hhea'].descent+font['hhea'].lineGap)*14/units
assert height<=53  # Actual TMP usable content height after fix: 60 - 7 margin
print(json.dumps({'text_assets':assets,'mono_components':dict(components),'animation_clips':types['AnimationClip'],'animation_event_functions':dict(events),'animation_string_arguments':args,'il_audited':il_audited,'il_ldstr':literals,'tsv_json_equivalent':True,'exact_occurrences':len(actual),'exact_unique':len(table),'line_counts':dict(lines),'max_estimated_width':max(widths),'max_estimated_three_line_height':height,'glyph_coverage':'all target glyphs plus ЁёЙйЩщЪъ«»…'},ensure_ascii=False,indent=2))
