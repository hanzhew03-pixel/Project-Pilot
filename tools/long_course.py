"""Seeded offline courses. The policy sees the usual egocentric observations only."""
import argparse
from dataclasses import replace
import json
from math import dist
from random import Random

from tools.parkour import Parkour, guide
from tools.ravine import PacedParkour
from tools.pilot_sim import Course
from tools.urban_arena import Trial

# Hold out the switchback topology, not just a different start angle.
LEVELS = {"terrace": 3, "viaduct": 5, "switchback": 6}
SPLITS = {"train": range(8), "dev": range(100, 102), "test": range(200, 204),
          "blind": range(300, 304)}
STARTS = ((0, 0), (-30, 180), (30, 260))


def build(level, seed):
    if level not in LEVELS or type(seed) is not int:
        raise ValueError("invalid level or seed")
    rng = Random(seed)
    side = rng.choice((-1, 1))
    x = y = z = 0
    boxes, targets = [], []
    for i in range(LEVELS[level]):
        if level == "switchback":
            dx, dy = ((1, 0), (0, side), (-1, 0), (0, side))[i % 4]
        else:
            dx, dy = ((1, 0), (0, side), (1, 0), (0, -side))[i % 4]

        def point(t, r, height):
            return (x + dx*t - dy*r, y + dy*t + dx*r, height)

        def slab(start, stop, lo, hi, offset=0):
            a, b = point(start, offset - width, lo), point(stop, offset + width, hi)
            boxes.append((tuple(map(min, a, b)), tuple(map(max, a, b))))

        length = rng.randrange(1160, 1281, 10)
        width = rng.randint(85, 105) if level == "terrace" else rng.randint(58, 84)
        dz = rng.choice((-24, -16, 16, 24, 32))
        gap = rng.randint(100, 125) if level == "terrace" else rng.randint(124, 155)
        first = rng.randint(310, 360)
        second = rng.randint(790, 840)
        gap_first = rng.choice((True, False))
        edge, obstacle = (first, second) if gap_first else (second, first)
        slab(-110, edge, -300, z)
        offset = 0 if level == "terrace" else rng.choice((-42, -26, 26, 42))
        slab(edge + gap, length + 110, -300, z + dz, offset)
        base = z + dz if gap_first else z
        if i % 2 == 0:
            clearance = rng.randint(40, 50)
            slab(obstacle, obstacle + rng.randint(60, 125),
                 base + clearance, base + clearance + 35, offset if gap_first else 0)
        else:
            slab(obstacle, obstacle + rng.randint(30, 65), base, base + rng.randint(32, 52), offset if gap_first else 0)
        targets.append((f"{i+1}-mid", point(620, offset if gap_first else 0, base)))
        x, y, z = point(length, offset, z + dz)
        targets.append((f"{i+1}-end", (x, y, z)))
    return Trial(Course((0, 0, 0), 10000, -260, boxes), tuple(targets),
                 frozenset(k for k, _ in targets))


def start(trial, yaw, speed, *, paced=False):
    sim = (PacedParkour if paced else Parkour)(trial=trial)
    sim.reset(yaw)
    sim.env.state = replace(sim.env.state, vel=(speed, 0., 0.))
    return sim


def attempt(trial, policy, yaw, speed, *, paced=False):
    sim = start(trial, yaw, speed, paced=paced)
    obs = sim.observe()
    while True:
        obs, _, done, info = sim.step(policy(obs))
        if done:
            break
    s = sim.env.state
    return dict(end=s.end, ticks=s.tick, gates=len(s.entries), errors=info.get("errors"),
                next_gate=None if s.end == "finish" else trial.targets[len(s.entries)][0],
                last_pos=tuple(round(v, 2) for v in s.pos))


def benchmark(split, policy, *, paced=False):
    for level in (("switchback",) if split in ("test", "blind") else ("terrace", "viaduct")):
        for seed in SPLITS[split]:
            trial = build(level, seed)
            length = sum(dist(a, b) for a, (_, b) in zip(
                [trial.course.spawn] + [p for _, p in trial.targets], trial.targets))
            for yaw, speed in STARTS:
                yield dict(level=level, seed=seed, yaw=yaw, speed=speed,
                           length=round(length), **attempt(trial, policy, yaw, speed, paced=paced))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=SPLITS)
    parser.add_argument("--checkpoint")
    parser.add_argument("--paced", action="store_true")
    args = parser.parse_args()
    fn = guide
    if args.checkpoint:
        from tools.parkour_bc import load_policy
        fn = load_policy(args.checkpoint)
    for record in benchmark(args.split, fn, paced=args.paced):
        print(json.dumps(record))
