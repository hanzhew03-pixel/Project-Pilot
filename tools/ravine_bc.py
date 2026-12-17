"""BC3, separate straight-canyon skill. Optional NumPy. No game input."""
import argparse
from dataclasses import astuple
from pathlib import Path
from time import monotonic

import numpy as np

from tools.parkour import Keys
from tools.parkour_bc import optimize, forward
from tools.ravine import Ravine, coach
from tools.urban_arena import Physics

SHAPE = (12, 48, 48, 8)


def features(o):
    y, vy = o["lateral"], o["sideways"]
    return (float(o["grounded"]), float(o["wall"]), o["side"],
            float(o["remaining"] > 0), np.clip(o["edge"]/80, -1, 1),
            np.clip(o["release"]/80, -1, 1), y/40, vy/175,
            (y+.09*vy)/40, (y+.19*vy)/40, o["wall_ticks"]/54, o["speed"]/320)


def student(weights):
    def predict(o):
        scores = forward(np.asarray(features(o)), weights)[2]
        return Keys(*(bool(v > 0) for v in scores[:6]))
    return predict


def episode(fn, side, g, a, samples=None, *, extension=0):
    sim = Ravine(side, physics=Physics(g, a, 12), extension=extension)
    o = sim.reset()
    while not sim.env.state.end:
        k = fn(o)
        if samples is not None:
            samples.append((features(o), astuple(k)))
        o, _, _, info = sim.step(k)
    return info["end"], info["transfers"], sim.env.state.tick, info["errors"]


def train(path):
    if path.exists():
        raise FileExistsError(path)
    deadline = monotonic()+60
    data = []
    for side in (-1, 1):
        for g in (735, 750, 765):
            for a in (475, 500, 525):
                if episode(coach, side, g, a, data)[0] != "finish":
                    raise RuntimeError("incomplete demonstration")
    x, y = (np.array(t, dtype=float) for t in zip(*data))
    rng = np.random.default_rng(78)
    p = []
    for i, j in zip(SHAPE, SHAPE[1:]):
        p.extend([rng.normal(size=(i, j))/np.sqrt(i), np.zeros(j)])
    print("samples", len(x), flush=True)
    optimize(x, y, p, rng, deadline)
    if not all(np.isfinite(w).all() for w in p):
        raise FloatingPointError
    with path.open("xb") as stream:
        np.savez(stream, *p)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--train", action="store_true")
    args = parser.parse_args()
    if args.train:
        train(args.path)
    with np.load(args.path, allow_pickle=False) as data:
        policy = student([data[f"arr_{i}"] for i in range(6)])
    for side in (-1, 1):
        print(side, episode(policy, side, 750, 500))
    for extension in (-30, 0, 60):
        cases = [episode(policy, side, g, a, extension=extension)
                 for side in (-1, 1) for g in (740, 760) for a in (480, 520)]
        passed = sum(end == "finish" and chain == (2, 3, 4) and errors == 0
                     for end, chain, _, errors in cases)
        print("extension", extension, "clean", passed, "/", len(cases))
