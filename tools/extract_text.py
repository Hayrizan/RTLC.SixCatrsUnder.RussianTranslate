import json, sys, re
from pathlib import Path
import UnityPy

root = Path(sys.argv[1])
env = UnityPy.load(str(root))
rows = []
for obj in env.objects:
    if obj.type.name not in ('MonoBehaviour', 'TextAsset'):
        continue
    source = f'{obj.assets_file.name}:{obj.path_id}'
    try:
        tree = obj.read_typetree()
    except Exception:
        # Unity serializes strings as aligned length-prefixed UTF-8.
        raw = obj.get_raw_data()
        for offset in range(0, len(raw)-4, 4):
            n = int.from_bytes(raw[offset:offset+4], 'little')
            if not 2 <= n <= min(16000, len(raw)-offset-4):
                continue
            try: s = raw[offset+4:offset+4+n].decode('utf-8')
            except UnicodeDecodeError: continue
            if all(c.isprintable() or c in '\n\r\t' for c in s) and re.search('[A-Za-z]',s):
                rows.append([source, f'raw@{offset}', s])
        continue
    def walk(v, p):
        if isinstance(v, str) and v: rows.append([source,p,v])
        elif isinstance(v, dict):
            for k, x in v.items(): walk(x, p+'.'+k)
        elif isinstance(v, list):
            for i, x in enumerate(v): walk(x, f'{p}[{i}]')
    walk(tree,'')
print(json.dumps(rows, ensure_ascii=True, indent=2))
