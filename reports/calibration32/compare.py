"""Event-conditioned checks for a straight wall, no production configuration writes."""
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[1] / "tools/headless_arena/config_motion_90_v1_frozen.json"


def compare(rows, cfg):
    groups = {"ordinary": [], "simultaneous": []}
    for key, row in rows.items():
        # The pre-contact jump and duck-first detachment are distinct transitions.
        if row["condition"] in ("held", "early", "lead"):
            continue
        if not row["wall_frames"] or not row["jump_down"]:
            raise ValueError(key)
        same = row["duck_minus_jump_ms"] == 0
        expected = cfg["kick_out"] + (cfg["wall_detach"]["outward"] if same else 0.)
        normal, along, _ = row["jump_down"]
        tangent = row["wall_end"][1] + cfg["kick_along"]
        groups["simultaneous" if same else "ordinary"].append(
            (normal, abs(normal-expected), abs(along-tangent)))
    for name, items in groups.items():
        print(name, len(items), "mean observed outward, outward MAE, along MAE",
              *(round(mean(x), 4) for x in zip(*items)))
    return groups


if __name__ == "__main__":
    compare(json.loads((HERE/"wall.json").read_text()), json.loads(CONFIG.read_text()))
