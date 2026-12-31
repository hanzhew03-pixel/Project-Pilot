"""Offline environment check with scripted inputs only. No model or optimizer."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import numpy as np

from .env import MOTION_CONFIG, PilotArenaEnv
from .baselines import scripted_pilot_policy
from .curriculum import AngelCityRouteFactory
from .routes import Geometry
from .spaces import PilotAction
from .spawn import ground_marker

COURSES = ("flat_sprint", "slide_hurdle", "wall_corridor", "double_wall",
           "mixed_five_point", "stim_combo_lane")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def probe(course, *, tactical=False, steps=600):
    env = PilotArenaEnv(course, allow_tactical=tactical)
    obs, info = env.reset(seed=28)
    check(env.arena.cfg["wall_substep"]["rate"] == env.arena.cfg["air_substep"]["rate"] == 144,
          "candidate clock mismatch")
    events = Counter()
    actions = []
    snapshots = []
    for _ in range(steps):
        act = scripted_pilot_policy(obs, use_stim=tactical)
        obs, reward, end, timeout, data = env.step(act)
        check(np.isfinite(obs).all() and math.isfinite(reward), "nonfinite output")
        events.update(data["events"])
        actions.append(act)
        snapshots.append((obs.copy(), env.arena.feet.copy(), env.arena.vel.copy(),
                          reward, end, timeout, data["events"]))
        if end or timeout:
            break
    one = PilotArenaEnv(env.bundle, allow_tactical=tactical, decision_ticks=1)
    one.reset(seed=28)
    env.reset(seed=28)
    for act, (obs, pos, vel, reward, end, timeout, expected) in zip(actions, snapshots):
        replay, r, e, t, meta = env.step(act)
        check(np.array_equal(replay, obs) and (r,e,t,meta["events"]) == (reward,end,timeout,expected)
              and np.array_equal(env.arena.feet, pos) and np.array_equal(env.arena.vel, vel),
              "reset replay drift")
        # Terminal decisions can cross the finish on the first or second tick.
        if end or timeout:
            break
        seen = []
        for tick in range(env.decision_ticks):
            sub = PilotAction(forward=act.forward, right=act.right, sprint=act.sprint,
                              crouch=act.crouch, wall_intent=act.wall_intent,
                              yaw_delta_deg=act.yaw_delta_deg/env.decision_ticks,
                              jump=act.jump and tick==0, tactical=act.tactical and tick==0)
            _, _, early, limit, detail = one.step(sub)
            check(not (early or limit), "different terminal boundary")
            seen.extend(detail["events"])
        check(tuple(seen)==expected and np.array_equal(one.arena.feet,pos)
              and np.array_equal(one.arena.vel,vel), "physics grouping drift")
    if isinstance(course, str):
        check((end or timeout) and data["metrics"].completed, "scripted course incomplete")
    return dict(course=info["route_name"], layer=info["clip_mode"], decisions=len(actions),
                events=dict(events), completed=bool((end or timeout) and data["metrics"].completed))


def city(root):
    geo = Geometry(Path(root))
    factory = AngelCityRouteFactory(geo)
    bundles = factory.build_split("train") + factory.build_split("eval")
    check(len(bundles)==12 and len(geo.spawns)==478, "unexpected city data")
    env = PilotArenaEnv(bundles[0], enable_sensors=False)
    a = env.arena
    check(a.mode=="calibrated", "wrong city clip layer")
    h = a.half(False)
    blocked = 0
    max_drift = 0.
    for sp in geo.spawns:
        p = np.array(sp["origin_hu"], dtype=float)
        blocked += int(bool(a.overlap(p,h)))
        q = ground_marker(a,p)
        a.reset(q)
        check(env._query_grounded(), "unsupported spawn")
        for _ in range(6):
            a.step()
            check(env._query_grounded() and not a.overlap(a.feet,h), "unstable spawn")
            max_drift = max(max_drift,float(np.linalg.norm(a.feet-q)))
    check(max_drift<=a.cfg["skin"], "idle spawn drift")
    return dict(markers=len(geo.spawns), raw_overlaps=blocked, max_drift_hu=max_drift,
                routes=[probe(b,steps=12) for b in bundles])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city",type=Path)
    args=parser.parse_args()
    result=dict(physics_sha256=hashlib.sha256(MOTION_CONFIG.read_bytes()).hexdigest(),
                scripted=[probe(c,tactical=c=="stim_combo_lane") for c in COURSES])
    if args.city:
        result["city"]=city(args.city)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
