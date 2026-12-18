"""Offline quality screen of one v1 session. Never sends inputs."""
import argparse
import json
from math import dist, hypot
from statistics import median
from tools.check_observations import iter_validated
from tools.jump_audit import line


def summarize(lines):
    rows = list(iter_validated(lines))
    if not rows or rows[0]["source"] != "server":
        raise ValueError("server stream required")
    t0 = rows[0]["time_s"]
    anchor = rows[0]["position"]
    if rows[-1]["time_s"] - t0 < 25:
        raise ValueError("incomplete batch")
    results = []
    for start in range(2, 24, 3):
        # Use fixed 3 s slots starting at 2,5,...,23.
        part = [r for r in rows if start-.5 <= r["time_s"]-t0 < start+2]
        try:
            result = measure(part, anchor, t0+start)
        except ValueError as exc:
            result = dict(reason=str(exc))
        if start >= 20 and "reason" not in result:
            result = {"reserved": True}
        results.append(result)
    return results


def measure(rows, anchor, target):
    if len(rows) < 3 or rows[0]["time_s"] > target-.45 or rows[-1]["time_s"] < target+1.95:
        raise ValueError("short slot")
    gaps = [b["time_s"]-a["time_s"] for a, b in zip(rows, rows[1:])]
    if min(gaps) < .012 or max(gaps) > .021:
        raise ValueError("cadence")
    if any(r["forward"] != 0 or r["right"] != 0 or r["wall_running"] is not False
           or r["grounded"] is None or r["jump_pressed"] is None
           or dist(r["position"][:2], anchor[:2]) > .2 or hypot(*r["velocity"][:2]) > 1
           for r in rows):
        raise ValueError("input, wall or drift")
    air = [i for i, r in enumerate(rows) if not r["grounded"]]
    if len(air) < 10 or air != list(range(air[0], air[-1]+1)) or air[-1]+1 >= len(rows):
        raise ValueError("missing, multiple or unfinished flight")
    if not target-.001 <= rows[air[0]]["time_s"] <= target+.4:
        raise ValueError("onset")
    if any(dist(r["position"], anchor) > .2 or abs(r["velocity"][2]) > 1
           for r in rows if r["grounded"]):
        raise ValueError("unstable floor")
    callbacks = [i for i, r in enumerate(rows) if r["jump_pressed"]]
    if len(callbacks) != 1 or abs(callbacks[0]-air[0]) > 2:
        raise ValueError("callback")
    t = [rows[i]["time_s"]-target for i in air]
    z = [rows[i]["position"][2]-anchor[2] for i in air]
    v = [rows[i]["velocity"][2] for i in air]
    if not v[0] > 0 > v[-1]:
        raise ValueError("missing ascent or descent")
    return dict(samples=len(t), hz=1/median(gaps), max_gap=max(gaps),
                height=max(z), g_velocity=-line(t, v)[1],
                vz_reversals=sum(b >= a for a, b in zip(v, v[1:])),
                air_min=t[-1]-t[0],
                air_max=rows[air[-1]+1]["time_s"]-rows[air[0]-1]["time_s"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    args = parser.parse_args()
    try:
        with open(args.file, encoding="utf-8-sig") as stream:
            print(json.dumps(summarize(stream), allow_nan=False))
    except (OSError, ValueError, ArithmeticError) as exc:
        parser.exit(2, f"unavailable: {exc if type(exc) is ValueError else type(exc).__name__}\n")
