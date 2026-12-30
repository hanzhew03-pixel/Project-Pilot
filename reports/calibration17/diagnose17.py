"""State-conditioned diagnostics. Never use observed events for open-loop scoring."""
import csv
import math
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "tools/headless_arena"
sys.path.insert(0, str(SRC))
import dynamics4
from test_geometry import Arena, CONFIG, world


def rows():
    with (HERE / "coast17.csv").open(encoding="utf-8-sig") as f:
        for case, group, *values in list(csv.reader(f))[1:]:
            v, pre, post, dt, gap = map(float, values)
            if not (v > pre > post > 0 and 0 < dt < .1 and 0 < gap < .16):
                raise ValueError(case)
            yield case, group, v, pre, post, dt, gap


def arena():
    return Arena(world(), CONFIG.with_name("config_motion_90_v1_frozen.json"), mode="off")


def state(e, speed, landed=True):
    e.reset([0, 0, .01], crouch=True)
    e.vel[:] = [0, speed, 0]
    e.after_kick = True
    e.land_slide = landed
    e.air_age = 1.


def simulate(e, speed, ticks, boost):
    state(e, speed)
    for j in range(ticks):
        e.step(crouch=True, tactical=boost and j == 0)
    pre = float(e.vel[1])
    e.step(crouch=True, jump=True)
    if "jump" not in e.events or not e.vel[2] > 0:
        raise ValueError("no launch")
    return pre, float(e.vel[1])


def decay(c, speed, dt, skill=False):
    if not (math.isfinite(dt) and dt >= 0 and math.isfinite(speed) and speed > 0):
        raise ValueError("invalid coast")
    if skill:
        return speed * math.exp(-c["combat_tactical"]["slide_decay"] * dt)
    return dynamics4.slide_step(speed, False, dt, c)[1]


def main():
    e = arena()
    c = e.cfg
    print("case ticks nearest_pre nearest_air ceil_pre ceil_air full minus1 minus2 stim_minus1 impulse")
    for group in ("base", "late", "unsafe"):
        residuals = []
        for k, g, v, pre, post, dt, gap in rows():
            if g != group:
                continue
            if g == "unsafe":
                print(k, "excluded over cap", round(pre-post, 5))
                continue
            errors = []
            for n in (round(dt*c["hz"]), math.ceil(dt*c["hz"])):
                p, a = simulate(e, v, n, g == "late")
                errors.extend([p-pre, a-post])
            times = [max(0., dt-i/c["brake_hz"]) for i in range(3)]
            errors.extend(decay(c, v, t)-pre for t in times)
            if g == "late":
                errors.append(decay(c, v, times[1], True)-pre)
            errors.append(pre-post-c["kick_coast"][2])
            print(k, round(dt*c["brake_hz"], 3), *(round(x, 5) for x in errors))
            residuals.append(errors)
        if residuals:
            print(group, "MAE", *(round(mean(map(abs, col)), 5) for col in zip(*residuals)))


if __name__ == "__main__":
    main()
