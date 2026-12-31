"""Local-only numeric inventory. No physics writes or mode merging."""
import json
from pathlib import Path
import re
import sys


def scan(root):
    out = {}
    for name in ("pilot_base.set", "pilot_mp.set", "mp_ability_grapple.txt"):
        path, = [p for folder in ("scripts","scripts_common") for p in (root/folder).rglob(name)]
        fields = {}
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.split("//",1)[0].replace('"','').strip()
            if name.endswith(".txt") and line == "Mods":
                break
            m = re.fullmatch(r"(grapple_[A-Za-z0-9_]+)\s+(-?\d+(?:\.\d+)?)",line)
            if m:
                if m[1] in fields:
                    raise ValueError("duplicate parameter")
                fields[m[1]] = float(m[2])
        if not fields:
            raise ValueError(name)
        out[name] = fields
    return out


if __name__ == "__main__":
    print(json.dumps(scan(Path(sys.argv[1])),indent=2))
