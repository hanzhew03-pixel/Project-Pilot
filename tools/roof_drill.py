"""Seeded, original rooftop drills. Simulation only, not a captured map."""
from collections import Counter
from dataclasses import replace
from random import Random
import json

from tools.pilot_sim import Action, Course, HZ
from tools.urban_arena import Arena, Trial, PUBLIC, LEGACY, ROOFS, WALL, UNDERPASS, BOULEVARD
from tools.urban_probe import control

# Report 056 supports a single-jump hypothesis only. Never replace the defaults.
CANDIDATE = replace(PUBLIC, gravity=600., ground_takeoff=298.)
PROFILES = {"public": PUBLIC, "legacy": LEGACY, "single_jump_candidate": CANDIDATE}


def rooftops(seed, reverse=False, gap=None):
    """Five roofs over a real fall volume; four ordered landing targets."""
    if type(seed) is not int or type(reverse) is not bool:
        raise ValueError("invalid scenario")
    if gap is not None and (type(gap) is not int or not 25 <= gap <= 400):
        raise ValueError("invalid gap")
    rng = Random(seed)
    platforms = [(-200, 240, 64)]
    for _ in range(4):
        left = platforms[-1][1] + (rng.randint(55, 100) if gap is None else gap)
        top = (min(128, max(32, platforms[-1][2] + rng.randint(-22, 22)))
               if gap is None else 64)
        platforms.append((left, left + rng.randint(360, 456), top))
    boxes = tuple(((l, -90, -80), (r, 90, z)) for l, r, z in platforms)
    centers = [((l+r)/2, 0, z) for l, r, z in platforms]
    if reverse:
        centers.reverse()
    labels = tuple((f"roof-{i}", p) for i, p in enumerate(centers[1:], 1))
    course = Course(centers[0], platforms[-1][1] + 1, -160, boxes)
    return Trial(course, labels, frozenset(name for name, _ in labels))


class RoofDrill:
    """One decision per fixed physics tick. No hidden reset or reward tuning."""
    def __init__(self, seed=0, reverse=False, profile="public", gap=None):
        self.reverse = reverse
        self.env = Arena(rooftops(seed, reverse, gap), physics=PROFILES[profile])

    def observe(self):
        s = self.env.state
        direction = -1 if self.reverse else 1
        x, y, z = s.pos
        vx, vy, vz = s.vel
        tx, ty, tz = self.env.target or s.pos
        index = len(s.entries)
        if self.reverse:
            index = -1-index
        lo, hi = self.env.course.boxes[index]
        edge = lo[0] if self.reverse else hi[0]
        return (direction*(tx-x), ty-y, tz-z, direction*(edge-x), direction*vx,
                vy, vz, float(s.grounded), float(s.air_jump), float(s.jump_held))

    def reset(self):
        self.env.reset()
        return self.observe()

    def step(self, action):
        before = self.env.state
        if self.reverse:
            action = replace(action, forward=-action.forward, yaw_deg=-action.yaw_deg)
        s = self.env.step(action)
        # One credit per new landing. A fall or timeout cannot award a finish.
        reward = len(s.entries) - len(before.entries) - int(s.end in ("fall", "timeout"))
        return self.observe(), reward, bool(s.end), {"end": s.end, "tick": s.tick,
                                                     "events": s.events}


def attempt(seed, reverse=False, profile="public", lead=45, gap=None):
    """Fixed reference controller, not a learned policy."""
    drill = RoofDrill(seed, reverse, profile, gap)
    obs = drill.reset()
    while True:
        jump = bool(obs[7] and 0 <= obs[3] <= lead)
        obs, _, done, info = drill.step(Action(1, jump=jump))
        if done:
            return info["end"], info["tick"], len(drill.env.state.entries)


def jump_check(physics):
    env = Arena(BOULEVARD, physics=physics)
    z0 = env.state.pos[2]
    peak = err = 0.
    for tick in range(1, 3*HZ+1):
        state = env.step(Action(jump=tick == 1))
        if state.grounded:
            return dict(land_tick=tick, apex=round(peak, 6), max_error=round(err, 9))
        t = tick/HZ
        height = state.pos[2]-z0
        err = max(err, abs(height - (physics.ground_takeoff*t-physics.gravity*t*t/2)))
        peak = max(peak, height)
    raise AssertionError("no landing")


def benchmark():
    result = {}
    for name, physics in PROFILES.items():
        outcomes = Counter(attempt(seed, reverse, name)[0]
                           for seed in range(12) for reverse in (False, True))
        sweep = {gap: attempt(0, False, name, gap=gap)[0]
                 for gap in range(160, 261, 10)}
        result[name] = {"jump": jump_check(physics), "roofs": dict(outcomes),
                        "level_gaps": sweep}
    drills = {}
    for mode, trial in (("straight", BOULEVARD), ("underpass", UNDERPASS),
                        ("wall", WALL), ("roofs", ROOFS)):
        env = Arena(trial, physics=PUBLIC)
        events = Counter()
        while not env.state.end:
            events.update(env.step(control(mode, env)).events)
        drills[mode] = dict(end=env.state.end, ticks=env.state.tick, events=dict(events))
    return dict(simulation_only=True, hz=HZ, profiles=result, reference=drills)


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True))
