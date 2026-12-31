"""Paired offline evaluation scorecard for D-023, D-024, D-026, D-029, D-033.

Separately labels scripted baselines vs neural policies (D-026: scripted demos
never count as learned model scores). Counts failures at full time_limit (D-029)
and measures D-023 per-step CPU inference P95 latency in milliseconds.
"""
import argparse
import json
import time
import numpy as np

from .baselines import scripted_pilot_policy
from .env import PilotArenaEnv
from .movement_metrics import StepRecord, analyze_movement_episode
from .policy import FactorizedMLPPolicy
from .routes import CourseBundle, make_course


DEFAULT_EVAL_SUITE = (
    ("flat_sprint", 0),
    ("slide_hurdle", 0),
    ("wall_corridor", 0),
    ("mixed_five_point", 11),
    ("mixed_five_point", 23),
    ("mixed_five_point", 37),
)


def evaluate_policy(policy_fn, *, label, is_scripted_baseline,
                    suite=DEFAULT_EVAL_SUITE, decision_ticks=3,
                    enable_sensors=True, parameter_count=None,
                    config_path=None, allow_tactical=False,
                    include_movement_diagnostics=False):
    """Evaluate one policy across fixed and D-033 random-order courses."""
    if type(is_scripted_baseline) is not bool:
        raise ValueError("is_scripted_baseline must be a strict bool")

    episodes = []
    infer_ms = []
    for course_item, seed in suite:
        if isinstance(course_item, CourseBundle):
            bundle = course_item
            course_name = bundle.route.name
        else:
            course_name = str(course_item)
            bundle = make_course(course_name, seed=seed)
        env_kwargs = dict(
            decision_ticks=decision_ticks,
            enable_sensors=enable_sensors,
            allow_tactical=allow_tactical,
        )
        if config_path is not None:
            env_kwargs["config_path"] = config_path
        env = PilotArenaEnv(bundle, **env_kwargs)
        obs, _ = env.reset(seed=seed)
        total_reward = 0.0
        records = None
        t_cur = 0.0
        if include_movement_diagnostics:
            records = [
                StepRecord(
                    t=0.0,
                    speed_xy=0.0,
                    grounded=bool(env._grounded),
                    in_slide=bool(env.arena.in_slide),
                    wall_running=(env.arena.wall_normal is not None),
                    events=(),
                )
            ]
        while True:
            t0 = time.perf_counter()
            act = policy_fn(obs)
            infer_ms.append((time.perf_counter() - t0) * 1000.0)
            obs, rew, term, trunc, info = env.step(act)
            total_reward += rew
            if records is not None:
                t_cur += env.dt_decision
                records.append(
                    StepRecord(
                        t=t_cur,
                        speed_xy=float(info["speed_xy"]),
                        grounded=bool(env._grounded),
                        in_slide=bool(env.arena.in_slide),
                        wall_running=(env.arena.wall_normal is not None),
                        events=tuple(info.get("events", ())),
                    )
                )
            if term or trunc:
                m = info["metrics"]
                # D-029: failed attempts count at full time_limit for fair timing comparison.
                penalized_time = m.elapsed_s if m.completed else env.route.time_limit
                ep = {
                    "course": course_name,
                    "seed": seed,
                    "completed": m.completed,
                    "waypoints": f"{m.waypoints_reached}/{m.total_waypoints}",
                    "elapsed_s": round(m.elapsed_s, 3),
                    "penalized_time_s": round(penalized_time, 3),
                    "mean_speed_xy": round(m.mean_speed_xy, 2),
                    "peak_speed_xy": round(m.peak_speed_xy, 2),
                    "high_speed_ratio": round(m.high_speed_ratio, 3),
                    "wallrun_count": m.wallrun_count,
                    "slide_count": m.slide_count,
                    "speed_bonus": round(m.speed_bonus_settled, 4),
                    "loiter_steps": m.loiter_steps,
                    "total_reward": round(total_reward, 4),
                    "reason": m.termination_reason,
                }
                if records is not None:
                    diag = analyze_movement_episode(records)
                    ep["movement_diagnostics"] = {
                        "best_1s_mean_speed_xy": diag["best_1s_mean_speed_xy"],
                        "longest_high_speed_streak_s": diag["longest_high_speed_streak_s"],
                        "slide_hop_count": diag["slide_hop_count"],
                        "max_plain_bhop_chain": diag["max_plain_bhop_chain"],
                        "max_slide_bhop_chain": diag["max_slide_bhop_chain"],
                        "event_retention": diag["event_retention"],
                    }
                episodes.append(ep)
                break

    n = len(episodes)
    lat = np.asarray(infer_ms, dtype=np.float64)
    p95_ms = float(np.percentile(lat, 95)) if len(lat) else 0.0
    mean_ms = float(lat.mean()) if len(lat) else 0.0
    completed_count = sum(1 for e in episodes if e["completed"])
    return {
        "label": str(label),
        "is_scripted_baseline": is_scripted_baseline,
        "parameter_count": parameter_count,
        "episodes_total": n,
        "episodes_completed": completed_count,
        "completion_rate": round(completed_count / n, 4) if n else 0.0,
        "mean_penalized_time_s": round(float(np.mean([e["penalized_time_s"] for e in episodes])), 3) if n else 0.0,
        "mean_speed_xy": round(float(np.mean([e["mean_speed_xy"] for e in episodes])), 2) if n else 0.0,
        "mean_high_speed_ratio": round(float(np.mean([e["high_speed_ratio"] for e in episodes])), 3) if n else 0.0,
        "inference_mean_ms": round(mean_ms, 4),
        "inference_p95_ms": round(p95_ms, 4),
        "episodes": episodes,
    }


def compare_policies(entries, *, suite=DEFAULT_EVAL_SUITE, decision_ticks=3,
                     enable_sensors=True, config_path=None, allow_tactical=False):
    """Run paired evaluation of multiple policies on the exact same suite."""
    return [
        evaluate_policy(
            entry["policy_fn"],
            label=entry["label"],
            is_scripted_baseline=entry["is_scripted_baseline"],
            suite=suite,
            decision_ticks=decision_ticks,
            enable_sensors=enable_sensors,
            parameter_count=entry.get("parameter_count"),
            config_path=config_path,
            allow_tactical=allow_tactical,
        )
        for entry in entries
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    probe_env = PilotArenaEnv("flat_sprint", decision_ticks=3, enable_sensors=True)
    untrained = FactorizedMLPPolicy(
        probe_env.observation_space.shape[0],
        probe_env.action_space.nvec,
        seed=args.seed,
    )
    rng = np.random.default_rng(args.seed)
    scorecard = compare_policies([
        {
            "label": "scripted_baseline",
            "is_scripted_baseline": True,
            "policy_fn": scripted_pilot_policy,
            "parameter_count": 0,
        },
        {
            "label": "untrained_mlp_128x2_deterministic",
            "is_scripted_baseline": False,
            "policy_fn": lambda obs: untrained.act(obs, deterministic=True)[0],
            "parameter_count": untrained.parameter_count(),
        },
        {
            "label": "untrained_mlp_128x2_stochastic",
            "is_scripted_baseline": False,
            "policy_fn": lambda obs: untrained.act(obs, rng=rng, deterministic=False)[0],
            "parameter_count": untrained.parameter_count(),
        },
    ])
    print(json.dumps(scorecard, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
