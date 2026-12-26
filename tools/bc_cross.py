"""Frozen cross-factor diagnostics. Each command tests one predeclared stratum."""
import argparse
from itertools import product
import json
from pathlib import Path

import numpy as np
from tools.bc_paired import canyon, clean, long, roof
from tools.urban_arena import Physics


def cases(root, skill, block):
    path = root / (skill + ".npz")
    if skill == "bc1":
        fn = roof.load_policy(path)
        for hz, g, a, side, yaw in product((12, 15), (742, 758), (485, 515),
                                           (-1, 1), (-33, 33)):
            sim = roof.Parkour(side, physics=Physics(g, a, 12))
            obs = sim.reset(yaw)
            while not sim.env.state.end:
                obs, _, _, _ = sim.step(fn(obs), 60 // hz)
            state = sim.env.state
            yield dict(hz=hz, g=g, a=a, side=side, yaw=yaw), dict(
                end=state.end, gates=len(state.entries), ticks=state.tick)
    elif skill == "bc2":
        fn = roof.load_policy(path)
        start = 8210 + 5 * block
        for seed in range(start, start + 5):
            for yaw, speed in ((-24, 150), (8, 80), (24, 230)):
                yield dict(seed=seed, yaw=yaw, speed=speed), long.attempt(
                    long.build("switchback", seed), fn, yaw, speed, paced=True)
    else:
        with np.load(path, allow_pickle=False) as data:
            weights = [data[f"arr_{i}"] for i in range(6)]
        if not all(np.isfinite(w).all() for w in weights):
            raise ValueError("Nonfinite checkpoint")
        fn = canyon.student(weights)
        for ext, side, g, a in product((-22, 9, 54), (-1, 1), (740, 760), (480, 520)):
            end, chain, ticks, errors = canyon.episode(fn, side, g, a, extension=ext)
            yield dict(extension=ext, side=side, g=g, a=a), dict(
                end=end, chain=chain, ticks=ticks, errors=errors)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("skill", choices=("bc1", "bc2", "bc3"))
    p.add_argument("--block", type=int, choices=(0, 1), default=0)
    args = p.parse_args()
    if args.block and args.skill != "bc2":
        p.error("Only bc2 has two blocks")
    count = passed = 0
    for case, result in cases(args.root, args.skill, args.block):
        ok = clean(args.skill, result)
        print(json.dumps(dict(case=case, result=result, ok=ok), allow_nan=False), flush=True)
        count += 1
        passed += int(ok)
    if count != {"bc1": 32, "bc2": 15, "bc3": 24}[args.skill]:
        raise RuntimeError("incomplete block")
    if passed != count:
        raise SystemExit(2)
