"""Offline throughput & scripted-baseline sanity benchmark for training/.

Runs strictly offline on synthetic verification courses (zero game launch,
zero model training). Reports single-env, SyncVecEnv, and SubprocVecEnv
steps/s, simulated_s/s, and baseline episode completion metrics.
"""
import argparse
import json
import time
import numpy as np

from .baselines import scripted_pilot_policy
from .env import PilotArenaEnv
from .vec_env import SubprocVecEnv, SyncVecEnv


def run_course_baselines(courses=("flat_sprint", "slide_hurdle", "wall_corridor", "mixed_five_point"),
                         *, decision_ticks=3):
    results = {}
    for name in courses:
        env = PilotArenaEnv(name, decision_ticks=decision_ticks, enable_sensors=True)
        obs, _ = env.reset(seed=0)
        total_reward = 0.0
        while True:
            act = scripted_pilot_policy(obs)
            obs, rew, term, trunc, info = env.step(act)
            total_reward += rew
            if term or trunc:
                m = info["metrics"]
                results[name] = {
                    "completed": m.completed,
                    "waypoints": f"{m.waypoints_reached}/{m.total_waypoints}",
                    "elapsed_s": round(m.elapsed_s, 3),
                    "mean_speed_xy": round(m.mean_speed_xy, 2),
                    "peak_speed_xy": round(m.peak_speed_xy, 2),
                    "high_speed_ratio": round(m.high_speed_ratio, 3),
                    "wallrun_count": m.wallrun_count,
                    "slide_count": m.slide_count,
                    "speed_bonus": round(m.speed_bonus_settled, 4),
                    "total_reward": round(total_reward, 4),
                    "reason": m.termination_reason,
                }
                break
    return results


def run_throughput(*, course="flat_sprint", decision_ticks=3, decision_steps=300,
                   workers=4, enable_sensors=True):
    # 1. Single env
    env = PilotArenaEnv(course, decision_ticks=decision_ticks, enable_sensors=enable_sensors)
    obs, _ = env.reset(seed=0)
    t0 = time.perf_counter()
    for _ in range(decision_steps):
        obs, _, term, trunc, _ = env.step(scripted_pilot_policy(obs))
        if term or trunc:
            obs, _ = env.reset()
    dt_single = time.perf_counter() - t0
    single_phys = decision_steps * decision_ticks

    # 2. SyncVecEnv
    vec = SyncVecEnv([
        lambda: PilotArenaEnv(course, decision_ticks=decision_ticks, enable_sensors=enable_sensors)
        for _ in range(workers)
    ])
    obs_b, _ = vec.reset(seed=0)
    t0 = time.perf_counter()
    for _ in range(decision_steps):
        acts = [scripted_pilot_policy(obs_b[i]) for i in range(workers)]
        obs_b, _, _, _, _ = vec.step(acts)
    dt_sync = time.perf_counter() - t0
    vec_phys = decision_steps * decision_ticks * workers

    # 3. SubprocVecEnv
    specs = [
        {"course": course, "decision_ticks": decision_ticks, "enable_sensors": enable_sensors}
        for _ in range(workers)
    ]
    with SubprocVecEnv(specs) as pvec:
        obs_p, _ = pvec.reset(seed=0)
        t0 = time.perf_counter()
        for _ in range(decision_steps):
            acts = [scripted_pilot_policy(obs_p[i]) for i in range(workers)]
            obs_p, _, _, _, _ = pvec.step(acts)
        dt_sub = time.perf_counter() - t0

    return {
        "course": course,
        "decision_ticks": decision_ticks,
        "enable_sensors": enable_sensors,
        "workers": workers,
        "single_phys_steps_per_s": round(single_phys / dt_single, 1),
        "single_sim_s_per_s": round((single_phys / 60.0) / dt_single, 2),
        "sync_phys_steps_per_s": round(vec_phys / dt_sync, 1),
        "subproc_phys_steps_per_s": round(vec_phys / dt_sub, 1),
        "subproc_sim_s_per_s": round((vec_phys / 60.0) / dt_sub, 2),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--steps", type=int, default=200)
    args = parser.parse_args(argv)
    out = {
        "baselines": run_course_baselines(),
        "throughput_with_sensors": run_throughput(workers=args.workers, decision_steps=args.steps, enable_sensors=True),
        "throughput_no_sensors": run_throughput(workers=args.workers, decision_steps=args.steps, enable_sensors=False),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
