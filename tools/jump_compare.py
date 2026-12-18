"""Fixed-parameter diagnostics on report 055 slots 1–6 only."""
import argparse
import json
from statistics import mean

from tools.check_observations import iter_validated
from tools.pilot_sim import TAKEOFF, free_flight
from tools.urban_arena import PUBLIC

# Last grounded sample before launch, as reported in 055.
STARTS = (19, 47, 74, 102, 130, 157)


def score(window, gravity, launch):
    ground, *air, land = window
    first = air[0]
    base = ground["position"][2]
    t0 = first["time_s"]
    z0 = first["position"][2] - base
    v0 = first["velocity"][2]
    dz, dv, energy = [], [], []
    for r in air:
        z = r["position"][2] - base
        v = r["velocity"][2]
        energy.append(z + (v*v-launch*launch)/(2*gravity))
        if r is first:
            continue
        zp, vp = free_flight(z0, v0, r["time_s"]-t0, gravity=gravity)
        dz.append(zp-z)
        dv.append(vp-v)
    # Continuous same-height crossing, with phase inferred once from first vz.
    start = t0 - (launch-v0)/gravity
    end = start + 2*launch/gravity
    return dict(z_mae=mean(map(abs, dz)), vz_mae=mean(map(abs, dv)),
                final_z_bias=dz[-1], final_vz_bias=dv[-1],
                apex_equivalent_mae=mean(map(abs, energy)),
                launch_in_window=ground["time_s"] <= start <= t0,
                landing_in_window=air[-1]["time_s"] <= end <= land["time_s"])


def compare(lines):
    rows = []
    for row in iter_validated(lines):
        if row["source"] != "server":
            raise ValueError("server only")
        if not rows:
            start = row["time_s"]
        if row["time_s"]-start >= 19.5:
            raise ValueError("unexpected slot timing")
        rows.append(row)
        if row["seq"] == STARTS[-1]+10:
            break
    if len(rows) != 168:
        raise ValueError("incomplete diagnostic prefix")
    results = []
    for i, seq in enumerate(STARTS):
        w = rows[seq:seq+11]
        if not -.001 <= w[0]["time_s"]-start-(2+3*i) <= .15:
            raise ValueError("slot mismatch")
        if any(r["grounded"] is not (j in (0, 10)) or r["wall_running"] is not False
               or r["forward"] != 0 or r["right"] != 0 or r["jump_pressed"] is None
               or r["position"][:2] != w[0]["position"][:2]
               for j, r in enumerate(w)):
            raise ValueError("contact or input mismatch")
        if (sum(r["jump_pressed"] for r in w) != 1
                or w[0]["position"][2] != w[-1]["position"][2]
                or any(not .099 <= b["time_s"]-a["time_s"] <= .118
                       for a, b in zip(w, w[1:]))):
            raise ValueError("jump or timing mismatch")
        results.append(dict(slot=i+1, public=score(w, PUBLIC.gravity, TAKEOFF),
                            candidate=score(w, 600., 298.)))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    args = parser.parse_args()
    try:
        with open(args.file, encoding="utf-8-sig") as stream:
            print(json.dumps(compare(stream), allow_nan=False))
    except (ValueError, OSError, ArithmeticError) as exc:
        parser.exit(2, f"unavailable: {exc if type(exc) is ValueError else type(exc).__name__}\n")
