"""Diagnostic for the four report 052 v1 short tests. No parameter updates."""
import argparse
import json
from math import sqrt
from statistics import mean

from tools.check_observations import iter_validated
from tools.pilot_sim import TAKEOFF
from tools.urban_arena import PUBLIC


def line(x, y):
    dx = [v - mean(x) for v in x]
    slope = sum(a*b for a, b in zip(dx, y)) / sum(a*a for a in dx)
    return mean(y) - slope*mean(x), slope


def audit(lines):
    rows = list(iter_validated(lines))
    if len(rows) not in (56, 57) or rows[0]["source"] != "server":
        raise ValueError("unexpected short test")
    window = rows[28:39]
    ground, *air, land = window
    if any(r["grounded"] is not (i in (0, 10)) or r["wall_running"] is not False
           or r["jump_pressed"] is None for i, r in enumerate(window)):
        raise ValueError("unexpected contact")
    if sum(r["jump_pressed"] for r in window) != 1:
        raise ValueError("unexpected jump callback")
    callback = next(r["seq"] for r in window if r["jump_pressed"])
    base = ground["position"][2]
    if abs(land["position"][2]-base) > .1 or any(abs(v) > 1 for v in ground["velocity"]):
        raise ValueError("incompatible ground")
    gaps = [b["time_s"]-a["time_s"] for a, b in zip(window, window[1:])]
    if min(gaps) < .08 or max(gaps) > .125:
        raise ValueError("unexpected sample spacing")
    t = [r["time_s"] - air[0]["time_s"] for r in air]
    z = [r["position"][2] - base for r in air]
    v = [r["velocity"][2] for r in air]
    if min(z) <= 0 or not v[0] > 0 > v[-1] or any(b >= a for a, b in zip(v, v[1:])):
        raise ValueError("not a single descending velocity trace")

    # A quadratic's secant velocity equals its velocity at the interval midpoint.
    mid = [(a+b)/2 for a, b in zip(t, t[1:])]
    sec = [(b-a)/dt for a, b, dt in zip(z, z[1:], gaps[1:-1])]
    u, slope = line(t, v)
    w, curvature = line(mid, sec)
    if curvature >= 0 or not 0 < -w/curvature < t[-1]:
        raise ValueError("no interior apex")
    z0 = mean(h-w*x-curvature*x*x/2 for x, h in zip(t, z))
    apex = z0 - w*w/(2*curvature)
    launch = sqrt(-2*curvature*apex)
    start = (launch-w)/curvature
    end = (-launch-w)/curvature
    g = PUBLIC.gravity
    bound = TAKEOFF**2/(2*g) - g*max(gaps[1:-1])**2/8
    return dict(callback_seq=callback, g_velocity=-slope, g_position=-curvature,
                g_rise=-line(t[:4], v[:4])[1], g_fall=-line(t[-4:], v[-4:])[1],
                max_v_residual=max(abs(y-u-slope*x) for x, y in zip(t, v)),
                max_z_residual=max(abs(h-z0-w*x-curvature*x*x/2) for x, h in zip(t, z)),
                max_v_disagreement=max(abs(y-w-curvature*x) for x, y in zip(t, v)),
                sampled=max(z), estimated_apex=apex, equivalent_launch=launch,
                roots_in_windows=(-gaps[0] <= start <= 0 and t[-1] <= end <= t[-1]+gaps[-1]),
                public_sample_floor=bound, conditional_gap=bound-max(z))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    args = parser.parse_args()
    try:
        with open(args.file, encoding="utf-8-sig") as stream:
            print(json.dumps(audit(stream), allow_nan=False))
    except (ArithmeticError, ValueError, OSError) as error:
        parser.exit(2, f"unavailable: {error if type(error) is ValueError else type(error).__name__}\n")
