import json, sys, struct
from pathlib import Path
from collections import Counter
import UnityPy

env = UnityPy.load(sys.argv[1])
base = Path(__file__).resolve().parents[1]
table = json.loads((base/'Translations/ru.json').read_text(encoding='utf-8'))
actual = []
counts = Counter()
def getstr(raw, pos):
    n = struct.unpack_from('<I', raw, pos)[0]
    end = pos+4+n
    assert end <= len(raw)
    return raw[pos+4:end].decode('utf-8'), (end+3)&~3
for o in env.objects:
    if o.type.name != 'MonoBehaviour' or not o.assets_file.name.startswith('level'):
        continue
    kind = o.read(check_read=False).m_Script.read().m_ClassName
    raw = o.get_raw_data()
    if kind == 'DialogueTrigger':
        counts['triggers'] += 1
        name, pos = getstr(raw,32)
        if name: actual.append(name)
        n = struct.unpack_from('<I',raw,pos)[0]
        pos += 4
        counts['sentences'] += n
        counts['empty triggers'] += n == 0
        for i in range(n):
            s,pos = getstr(raw,pos)
            if s: actual.append(s)
        assert pos == len(raw), (o.path_id,pos,len(raw))
    elif kind == 'TextMeshProUGUI':
        counts['TMP'] += 1
        s,_ = getstr(raw,68)
        if s: actual.append(s)
assert set(actual) == set(table), (set(actual)-set(table),set(table)-set(actual))
assert all(table.values())
print(dict(counts), 'unique:',len(set(actual)), 'occurrences:',len(actual), 'coverage: 100%')
