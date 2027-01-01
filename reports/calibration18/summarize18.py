"""Recompute descriptive statistics only. Does not authorize a gate or training."""
import json
import sys
from collections import Counter
from pathlib import Path
from fractions import Fraction

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools import motion_gate as g


def unique(items):
    if len(items) != len(dict(items)):
        raise ValueError("duplicate key")
    return dict(items)


def summarize(data):
    if set(data) != {f"m90v2_s{i:02d}" for i in range(1, g.TRIALS+1)}:
        raise ValueError("session set")
    wins, missing, reasons = Counter(), Counter(), Counter()
    totals = Counter()
    failed = {}
    for sid, row in sorted(data.items()):
        if row.keys() != g.REQUIRED.keys():
            raise ValueError("skill set")
        for skill, item in row.items():
            if item == {"unverified": True}:
                missing[skill] += 1
                failed.setdefault(sid, []).append(skill)
                continue
            if set(item) != {"real", "sim", "direction"} or type(item["direction"]) is not bool:
                raise ValueError("invalid record")
            score, match = g._exact_score(skill, item["real"], item["sim"])
            if not match:
                reasons["event"] += 1
            if not item["direction"]:
                reasons["direction"] += 1
            if match and item["direction"]:
                totals[skill] += score
                if score >= g.MINIMUM:
                    wins[skill] += 1
                    continue
                for key in g.REQUIRED[skill]:
                    a, b = (Fraction(str(item[k][key])) for k in ("real", "sim"))
                    if abs(a-b) > (1-g.MINIMUM)*a:
                        reasons[skill+"."+key] += 1
            failed.setdefault(sid, []).append(skill)
    n = len(data)-len(failed)
    return dict(joint=n, lower95=g.lower95(n, len(data)), failures=failed,
                by_skill={k: [wins[k], missing[k], float(totals[k]/len(data))
                              if not missing[k] else None] for k in g.REQUIRED},
                reasons=dict(reasons))


if __name__ == "__main__":
    source = Path(__file__).with_name("metrics18.json")
    print(json.dumps(summarize(json.loads(source.read_bytes(), object_pairs_hook=unique)),
                     ensure_ascii=False, indent=2))
