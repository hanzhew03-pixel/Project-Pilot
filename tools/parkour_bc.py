"""BC1: offline imitation experiment, no game, no live input. Optional NumPy."""
import argparse
from dataclasses import astuple
import json
from math import atan2, degrees, hypot
from pathlib import Path
from time import monotonic

import numpy as np

from tools.parkour import Keys, Parkour, guide, run

SEED = 76
TRAIN = (-90, -60, -30, 0, 30, 60, 90)
DEV = (-45, 45)
TEST = (-82, -71, -53, -37, -21, -7, 7, 21, 37, 53, 71, 82)
SHAPE = (8, 48, 48, 8)


def features(o):
    f, r, z = o["goal"]
    return (degrees(atan2(r, f))/60, (degrees(atan2(z, hypot(f, r))) - o["pitch"])/30,
            o["low"]/256, o["high"]/256, min(o["floor"]/64, 1),
            float(o["can_stand"]), float(o["grounded"]), o["speed"]/300)


def demos():
    xs, ys = [], []
    for side in (-1, 1):
        for yaw in TRAIN:
            sim = Parkour(side)
            obs = sim.reset(yaw)
            while True:
                keys = guide(obs)
                xs.append(features(obs))
                ys.append(astuple(keys))
                obs, _, done, _ = sim.step(keys)
                if done:
                    if sim.env.state.end != "finish":
                        raise RuntimeError("demo failed")
                    break
    return np.array(xs), np.array(ys, dtype=float)


def forward(x, p):
    a, b, c, d, e, f = p
    h = np.tanh(x @ a + b)
    j = np.tanh(h @ c + d)
    return h, j, j @ e + f


def policy(p):
    def predict(o):
        out = forward(np.asarray(features(o)), p)[2]
        return Keys(*(bool(x > 0) for x in out[:6]), *map(float, out[6:].clip(-1, 1)))
    return predict


def optimize(x, y, p, rng, deadline):
    m, v = ([np.zeros_like(w) for w in p] for _ in range(2))
    # Oversample rare key transitions. No rollout state is used at inference.
    prob = 1 + 9*y[:, 4] + 4*(y[:, 1] + y[:, 3]) + 2*y[:, 5]
    prob /= prob.sum()
    for step in range(1, 1201):
        if monotonic() > deadline:
            raise TimeoutError
        idx = rng.choice(len(x), 128, p=prob)
        u, t = x[idx], y[idx]
        h, j, out = forward(u, p)
        logits = out[:, :6]
        err = out[:, 6:] - t[:, 6:]
        loss = (np.logaddexp(0, logits) - t[:, :6]*logits).sum() + 5*(err**2).sum()
        if not np.isfinite(loss):
            raise FloatingPointError
        g = np.concatenate((1/(1+np.exp(-logits))-t[:, :6], 10*err), axis=1)/len(t)
        gj = (g @ p[4].T)*(1-j*j)
        gh = (gj @ p[2].T)*(1-h*h)
        grads = (u.T @ gh, gh.sum(0), h.T @ gj, gj.sum(0), j.T @ g, g.sum(0))
        for w, mom, var, grad in zip(p, m, v, grads):
            mom[:] = .9*mom + .1*grad
            var[:] = .999*var + .001*grad**2
            w -= .004*(mom/(1-.9**step))/(np.sqrt(var/(1-.999**step))+1e-8)
        if step % 400 == 0:
            print(json.dumps(dict(step=step, batch_loss=loss/len(t))), flush=True)


def evaluate(fn, angles):
    rows = [run(side, yaw, fn) for side in (-1, 1) for yaw in angles]
    finished = [r["ticks"] for r in rows if r["end"] == "finish"]
    return dict(finished=len(finished), total=len(rows), gates=sum(r["gates"] for r in rows),
                ticks=finished, failed=[(r["side"], r["yaw"], r["end"], r["gates"])
                                        for r in rows if r["end"] != "finish"])


def load_policy(path):
    with np.load(path, allow_pickle=False) as data:
        p = [data[f"arr_{i}"] for i in range(6)]
    for i, (a, b) in enumerate(zip(SHAPE, SHAPE[1:])):
        if p[2*i].shape != (a, b) or p[2*i+1].shape != (b,):
            raise ValueError("invalid layer shape")
    if not all(np.isfinite(w).all() for w in p):
        raise ValueError("invalid weights")
    return policy(p)


def stress(fn):
    from tools.urban_arena import Physics
    for hz in (20, 10):
        for gravity in (735, 750, 765):
            results = []
            for accel in (475, 500, 525):
                for side in (-1, 1):
                    sim = Parkour(side, physics=Physics(gravity, accel, 12))
                    for yaw in (-45, 0, 45):
                        obs = sim.reset(yaw)
                        while not sim.env.state.end:
                            obs, _, _, _ = sim.step(fn(obs), 60//hz)
                        results.append(sim.env.state.end)
            yield dict(hz=hz, gravity=gravity, finished=results.count("finish"),
                       total=len(results))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    if args.evaluate:
        student = load_policy(args.checkpoint)
        for name, fn in (("guide", guide), ("student", student)):
            print(name, json.dumps(evaluate(fn, TEST)))
        print("stress", json.dumps(list(stress(student))))
        return
    if args.checkpoint.exists():
        raise FileExistsError(args.checkpoint)
    deadline = monotonic()+60
    rng = np.random.default_rng(SEED)
    x, y = demos()
    p = []
    for i, j in zip(SHAPE, SHAPE[1:]):
        p.extend([rng.normal(size=(i, j))/np.sqrt(i), np.zeros(j)])
    print("samples", len(x), "parameters", sum(w.size for w in p), flush=True)
    optimize(x, y, p, rng, deadline)
    with args.checkpoint.open("xb") as stream:
        np.savez(stream, *p)
    print("dev", json.dumps(evaluate(policy(p), DEV)))


if __name__ == "__main__":
    main()
