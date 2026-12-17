"""无渲染脚本对照与只读归档误差检查。"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import math
import multiprocessing
from struct import Struct
import sys
from time import perf_counter

from tools.check_observations import iter_validated
from tools.pilot_sim import Action, HZ, Lane, RUN_SPEED, free_flight

PROFILES = ("run", "jump", "jump_duck")
FRAME = Struct("<7d3?I")


def rollout(profile):
    """轨迹摘要含每一步状态。脚本只用于内置试验场。"""
    lane = Lane()
    state = lane.state
    digest = sha256()
    speeds = 0.
    high_ticks = 0.
    while not state.end:
        x = state.pos[0]
        old = state.speed
        state = lane.step(Action(1, jump=profile != "run" and 120 <= x < 140,
                                 crouch=profile == "jump_duck" and 470 <= x < 700))
        new = state.speed
        speeds += (old + new) / 2
        low, high = sorted((old, new))
        if low >= RUN_SPEED:
            high_ticks += 1
        elif high > RUN_SPEED:
            high_ticks += (high - RUN_SPEED) / (high - low)
        digest.update(FRAME.pack(*state.pos, *state.vel, state.progress,
                                 state.grounded, state.crouched, state.jump_held, state.tick))
    return dict(profile=profile, end=state.end, ticks=state.tick, seconds=state.tick / HZ,
                progress=state.progress, mean_speed=speeds / state.tick,
                high_fraction=high_ticks / state.tick, digest=digest.hexdigest())


def benchmark(repeats, workers):
    if not (1 <= repeats <= 200 and 1 <= workers <= 4):
        raise ValueError("参数超出范围")
    jobs = PROFILES * repeats
    start = perf_counter()
    if workers == 1:
        results = list(map(rollout, jobs))
    else:
        with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            results = list(pool.map(rollout, jobs))
    elapsed = perf_counter() - start
    examples = results[:len(PROFILES)]
    if results != examples * repeats:
        raise RuntimeError("同一脚本重复执行结果不一致")
    ticks = sum(r["ticks"] for r in results)
    return dict(workers=workers, episodes=len(jobs), ticks=ticks, wall_s=elapsed,
                ticks_per_s=ticks / elapsed, simulated_s_per_s=ticks / HZ / elapsed,
                profiles=examples)


def flight_exclusion(a, row):
    """返回相邻样本首个排除原因。jump_pressed 表示上次采样之后的事件。"""
    if row["time_s"] - a["time_s"] > 0.125:
        return "gap"
    if any(r[k] is not False for r in (a, row) for k in ("grounded", "wall_running")):
        return "ground_wall_unknown"
    if row["jump_pressed"] is not False:
        return "jump_or_unknown"
    return None


def flight_errors(lines):
    """相邻采样间的局部预测。保留可能的漏报跳跃和外力影响。"""
    previous = None
    skips = dict(gap=0, ground_wall_unknown=0, jump_or_unknown=0)
    totals = dict(z=0., vz=0., constant_z=0., constant_vz=0., speed=0.)
    count = 0
    for row in iter_validated(lines):
        a, previous = previous, row
        if a is None:
            continue
        reason = flight_exclusion(a, row)
        if reason:
            skips[reason] += 1
            continue
        dt = row["time_s"] - a["time_s"]
        z0, z1 = a["position"][2], row["position"][2]
        u, v = a["velocity"], row["velocity"]
        z, vz = free_flight(z0, u[2], dt)
        totals["z"] += abs(z - z1)
        totals["vz"] += abs(vz - v[2])
        totals["constant_z"] += abs(z0 + u[2] * dt - z1)
        totals["constant_vz"] += abs(u[2] - v[2])
        totals["speed"] += abs(math.hypot(*u[:2]) - math.hypot(*v[:2]))
        count += 1
    if count + sum(skips.values()) == 0 or not all(map(math.isfinite, totals.values())):
        raise ValueError("数据不足或数值溢出")
    return {"pairs": count + sum(skips.values()), "eligible": count, "skipped": skips,
            "mae": {k: v / count if count else None for k, v in totals.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int)
    parser.add_argument("--repeats", type=int)
    parser.add_argument("--trace", help="仅诊断一个本机 v1 归档")
    args = parser.parse_args()
    try:
        if args.trace is not None:
            if args.workers is not None or args.repeats is not None:
                parser.error("--trace 须单独使用")
            with open(args.trace, encoding="utf-8-sig") as stream:
                result = flight_errors(stream)
        else:
            result = benchmark(10 if args.repeats is None else args.repeats,
                               1 if args.workers is None else args.workers)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, RuntimeError, OverflowError) as exc:
        print("检查失败，请核对参数、文件格式和执行环境", type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
