"""Synthetic open-loop route sensitivity. No live client or held-out sessions."""
import copy
import json
import math
import sys
from statistics import mean
from diagnose17 import SRC
from trial17 import enable
import live_gate_runner11 as r


def speed(e):
    return math.hypot(*e.vel[:2])


def approach(e, p, boost, lag):
    k = math.ceil((p["wall_pre_kick_s"]+.06)*e.cfg["hz"])+lag
    e.reset(p["origin"])
    e.vel[:] = p["launch_vel"]
    yaw = view = p["yaw"]
    peak = 0.
    kick = activated = False
    for j in range(k+95):
        old = view
        if e.wall_normal is not None:
            view = e.passive_wall_yaw(yaw)
        fwd = j < k+4
        e.step((int(fwd), 0), sprint=fwd, crouch=j >= k+12, jump=j == k,
               wall_side=(1, 0, 0), tactical=boost and j == k+1, view_pitch=0.,
               view_yaw=view, view_yaw_start=old)
        peak = max(peak, speed(e))
        if e.tactical.triggered:
            if not kick:
                raise ValueError("skill before kick")
            activated = True
        kick |= "kick" in e.events
        if j > k+4 and r.gx._arena_grounded(e) and e.wall_normal is None:
            if not kick or activated != boost:
                raise ValueError("bad prefix")
            return view, peak
    raise ValueError("missing floor")


def branches(e, view, peak):
    for delay in range(1, 8):
        fork = copy.deepcopy(e, {id(e.geo): e.geo})
        args = dict(crouch=True, wall_side=(1, 0, 0), view_pitch=0.,
                    view_yaw=view, view_yaw_start=view)
        pre = speed(fork)
        fork.step(jump=True, **args)
        launch = "jump" in fork.events
        extrapolated = getattr(fork, "coast_extrapolated", False)
        high = max(peak, speed(fork))
        fork.step(**args)
        complete = launch and fork.vel[2] > 0 and not r.gx._arena_grounded(fork)
        yield delay, complete, max(high, speed(fork)), pre, speed(fork), extrapolated
        e.step(**args)
        peak = max(peak, speed(e))


def main():
    plans = json.loads((SRC/"stim_motion_v1_manifest.json").read_bytes())["sessions"]
    e = r.Arena(r.Geometry(r.DEFAULT_ANGEL_CITY_ROOT), r.DEFAULT_CANDIDATE_CONFIG)
    e.reset(plans[0]["origin"])
    if "--trial" in sys.argv:
        enable(e)
    for boost in (False, True):
        groups = [[] for _ in range(7)]
        for p in plans:
            for lag in (-1, 0, 1):
                for delay, *data in branches(e, *approach(e, p, boost, lag)):
                    groups[delay-1].append(data)
        print("late" if boost else "base", "delay n complete over loss12 mean_air min_pre max_pre extrapolated loss0")
        for i, group in enumerate(groups):
            ok, peaks, pre, post, extra = zip(*group)
            print(i+1, len(group), sum(ok), sum(x > r.sg.ROUTE_SAFETY_CAP_HU_S for x in peaks),
                  sum(valid and abs(x-y-12) < .001 for valid, x, y in zip(ok, pre, post)),
                  round(mean(post), 3), round(min(pre), 3), round(max(pre), 3), sum(extra),
                  sum(valid and abs(x-y) < .001 for valid, x, y in zip(ok, pre, post)))


if __name__ == "__main__":
    main()
