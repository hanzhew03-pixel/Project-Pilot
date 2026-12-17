"""BC2 offline curriculum. Frozen BC1 is never overwritten."""
import argparse
from dataclasses import astuple
from pathlib import Path
from time import monotonic

import numpy as np

from tools.long_course import SPLITS, STARTS, build, start
from tools.parkour import guide
from tools.parkour_bc import demos, features, load_policy, optimize


def curriculum():
    x, y = demos()
    xs, ys = [], []
    for level in ("terrace", "viaduct"):
        for seed in SPLITS["train"]:
            trial = build(level, seed)
            for yaw, speed in STARTS:
                sim = start(trial, yaw, speed)
                obs = sim.observe()
                while not sim.env.state.end:
                    keys = guide(obs)
                    xs.append(features(obs))
                    ys.append(astuple(keys))
                    obs, _, _, _ = sim.step(keys)
                if sim.env.state.end != "finish":
                    raise RuntimeError((level, seed, yaw, speed))
    return np.vstack((x, xs)), np.vstack((y, ys))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    deadline = monotonic() + 60
    load_policy(args.base)
    with np.load(args.base, allow_pickle=False) as data:
        weights = [data[f"arr_{i}"] for i in range(6)]
    x, y = curriculum()
    print("samples", len(x), flush=True)
    optimize(x, y, weights, np.random.default_rng(77), deadline)
    if not all(np.isfinite(w).all() for w in weights):
        raise FloatingPointError
    with args.output.open("xb") as stream:
        np.savez(stream, *weights)


if __name__ == "__main__":
    main()
