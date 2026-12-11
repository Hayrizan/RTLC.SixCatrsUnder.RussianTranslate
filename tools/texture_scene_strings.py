"""Inventory embedded scene strings independent of what UI paths can reach.

Unity 2019 Mono custom scripts in this game do not deserialize reliably with
stock UnityPy typetrees. This reads their raw length-prefixed UTF-8 fields,
including inactive GameObjects and rarely visited dialogue branches.
"""

from __future__ import annotations

import argparse
import json
import struct
from collections import defaultdict
from pathlib import Path

import UnityPy


def strings_in_blob(raw: bytes) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    offset = 0
    while offset + 8 < len(raw):
        length = struct.unpack_from("<I", raw, offset)[0]
        if 3 <= length <= 2048 and offset + 4 + length <= len(raw):
            data = raw[offset + 4 : offset + 4 + length]
            try:
                candidate = data.decode("utf-8")
            except UnicodeDecodeError:
                candidate = ""
            # Screen dialogue frequently includes preformatted line breaks.
            if candidate and all(c.isprintable() or c in "\r\n\t" for c in candidate) and sum(c.isalpha() for c in candidate) >= 3:
                out.append((offset, candidate))
                offset += 4 + length
                offset = (offset + 3) & ~3
                continue
        offset += 4
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("game_data", type=Path)
    ap.add_argument("--output", type=Path, default=Path("Textures/_audit/scene_strings.json"))
    args = ap.parse_args()
    scripts_env = UnityPy.load(str(args.game_data / "globalgamemanagers.assets"))
    scripts = {obj.path_id: obj.peek_name() for obj in scripts_env.objects if obj.type.name == "MonoScript"}
    records: list[dict] = []
    by_phrase: dict[str, set[str]] = defaultdict(set)
    for level in ("level0", "level1", "level2"):
        env = UnityPy.load(str(args.game_data / level))
        objects = {o.path_id: o.peek_name() for o in env.objects if o.type.name == "GameObject"}
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            data = obj.get_raw_data()
            found = strings_in_blob(data)
            if not found:
                continue
            gameobject_id = struct.unpack_from("<Q", data, 4)[0]
            script_id = struct.unpack_from("<Q", data, 20)[0]
            label = objects.get(gameobject_id, f"GameObject#{gameobject_id}")
            script = scripts.get(script_id, f"MonoScript#{script_id}")
            record = {
                "scene": level,
                "component_path_id": obj.path_id,
                "gameobject_id": gameobject_id,
                "gameobject": label,
                "script_path_id": script_id,
                "script": script,
                "strings": [{"byte_offset": offset, "text": phrase} for offset, phrase in found],
            }
            records.append(record)
            for _, phrase in found:
                by_phrase[phrase].add(f"{level}:{obj.path_id}:{label}")
    result = {
        "notes": "Strings found in Unity serialized MonoBehaviours, including inactive or rarely reached ones; not a runtime reachability proof",
        "components_with_strings": len(records),
        "unique_strings": len(by_phrase),
        "records": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(records)} components with text; {len(by_phrase)} unique strings")
    for record in records[:10]:
        print(record["scene"], record["component_path_id"], record["gameobject"], record["script"],
              [s["text"][:60] for s in record["strings"]])
    print(args.output)


if __name__ == "__main__":
    main()
