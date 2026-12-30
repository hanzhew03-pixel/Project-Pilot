"""Excluded, single-attempt real comparisons. No client integration or actual map data."""
import csv
from pathlib import Path
from statistics import mean
from math import isfinite, ceil
import sys
from diagnose17 import HERE, arena, state, decay
from trial17 import enable

GROUPS = ("control17 late17 late17 control17 waitboost17 waitplain17 waitplain17 waitboost17 "
          "midplain17 midboost17 midboost17 midplain17").split()


def read(path=HERE/"live17.csv"):
    with Path(path).open(encoding="utf-8-sig") as f:
        table = list(csv.DictReader(f))
    if [x["group"] for x in table] != GROUPS:
        raise ValueError("incomplete order")
    out = []
    for i, record in enumerate(table, 1):
        case, group = record.pop("case"), record.pop("group")
        r = {k: float(v) for k, v in record.items()}
        boost = group in ("late17", "waitboost17", "midboost17")
        if not (case == f"E{i}" and all(isfinite(v) for v in r.values()) and
                0 < r["ground_s"] < .4 and 0 < r["air_s"] < .4 and
                0 < r["exit"] <= r["peak"] < 600 and 0 < r["land"] <= r["peak"] and
                0 < r["air"] <= r["peak"] and 0 < r["callback"] <= r["peak"] and
                r["edge_vz"] > 0 and r["air_vz"] > 0 and r["release_s"] > 0 and
                ((0 < r["activation_s"] <= r["release_s"]) if boost else r["activation_s"] == 0)):
            raise ValueError("bad observation "+case)
        out.append(dict(r, case=case, boost=boost, group=group))
    return out


def replay(e, r, clock):
    dt = r["ground_s"]
    hz = e.cfg["hz"]
    ticks = ceil(dt*hz) if clock == "ceil" else round(dt*hz)
    residual = dt-ticks/hz if clock == "fraction" else None
    state(e, r["land"])
    for j in range(ticks):
        e.step(crouch=True, tactical=r["boost"] and j == 0)
    pre = float(e.vel[1])
    e.step(crouch=True, jump=True, jump_offset=residual)
    if "jump" not in e.events or e.vel[2] <= 0:
        raise ValueError("no launch")
    air = float(e.vel[1])
    return pre, air, float(e.vel[2])+e.cfg["gravity"]/hz


def summarize(e, data, clock):
    errors = []
    misses = []
    for r in data:
        pre, air, vz = replay(e, r, clock)
        loss = pre-air
        real = r["callback"]-r["air"]
        if abs(loss-real) > .01:
            misses.append(r["case"])
        errors.append((abs(pre-r["callback"]), abs(air-r["air"]), abs(loss-real),
                       abs(vz-e.cfg["gravity"]/144-r["edge_vz"])))
    print(clock, "pre air loss edge_proxy MAE", *(round(mean(col), 4) for col in zip(*errors)),
          "loss fails", ",".join(misses) or "none")


def main():
    e = arena()
    data = read()
    if "--trial" in sys.argv:
        enable(e)
    for clock in ("nearest", "ceil", "fraction"):
        summarize(e, data, clock)
    for selected in (False, True):
        rr = [r for r in data if r["boost"] == selected]
        print("late" if selected else "plain", "callback-time MAE full, minus one",
              *(round(mean(abs(decay(e.cfg, r["land"], max(0, r["ground_s"]-n/144), selected)
                        - r["callback"]) for r in rr), 4) for n in (0, 1)))
    for r in data:
        print(r["case"], round(1000*r["ground_s"], 3), round(r["callback"]-r["air"], 4),
              round(r["edge_vz"], 3), round(r["land"]-r["air"], 3))


if __name__ == "__main__":
    main()
