"""D-031 cross-map blind transfer and forgetting evaluator.

Defines strictly held-out unseen synthetic courses disjoint from DEFAULT_CURRICULUM,
evaluates policies with D-024/D-026/D-029 movement diagnostics, and computes
forgetting deltas on seen courses to prevent catastrophic forgetting.
"""
import numpy as np

from .env import PilotArenaEnv
from .movement_metrics import StepRecord, analyze_movement_episode
from .routes import CourseBundle, RouteSpec, Waypoint, _build_synthetic_geometry, make_course, sample_ordered_routes


def make_unseen_course(name, *, seed=0):
    """Build strictly held-out synthetic geometry families for D-031 blind evaluation."""
    if name == "unseen_rooftop_zigzag":
        # Two L-shaped rooftop segments with a 90-degree turn and a low AC vent soffit
        geo = _build_synthetic_geometry([
            ([-120, -160, -32], [520, 160, 0]),
            ([240, 160, -32], [560, 860, 0]),
            ([140, -160, 54], [260, 160, 110]),  # low vent soffit on first leg
            ([240, 480, 0], [560, 516, 26]),     # knee hurdle on second leg
        ])
        route = RouteSpec(
            name="unseen_rooftop_zigzag",
            spawn=(0.0, 0.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("corner", (400.0, 0.0, 0.0), radius_xy=56.0, radius_z=64.0),
                Waypoint("north_end", (400.0, 740.0, 0.0), radius_xy=60.0, radius_z=64.0),
            ),
            time_limit=18.0,
        )
        return CourseBundle(geo, route)

    if name == "unseen_wall_slalom":
        # Right-side runnable wall across 480 HU gap (mirror of wall_corridor) + offset landing
        geo = _build_synthetic_geometry([
            ([-120, -160, -32], [220, 160, 0]),
            ([700, -160, -32], [1260, 280, 0]),
            ([120, -112, 0], [800, -80, 260]),  # right-side wall at y = -80
        ])
        route = RouteSpec(
            name="unseen_wall_slalom",
            spawn=(0.0, -56.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("right_wall_mid", (460.0, -56.0, 48.0), radius_xy=64.0, radius_z=96.0),
                Waypoint("north_landing", (940.0, 90.0, 0.0), radius_xy=80.0, radius_z=80.0, require_ground=True),
            ),
            time_limit=16.0,
            min_wallruns=1,
        )
        return CourseBundle(geo, route)

    if name == "unseen_gauntlet_four_point":
        # Blind 4-point courtyard with central pillar and wall perimeter (disjoint from mixed_five_point)
        geo = _build_synthetic_geometry([
            ([-700, -700, -32], [700, 700, 0]),
            ([-700, 668, 0], [700, 700, 260]),
            ([668, -700, 0], [700, 700, 260]),
            ([-90, -90, 0], [90, 90, 180]),  # central pillar forcing curved routing
        ])
        pool = {
            "w_edge": Waypoint("w_edge", (-520.0, 120.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "nw_corner": Waypoint("nw_corner", (-440.0, 480.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "se_corner": Waypoint("se_corner", (500.0, -500.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "ne_corner": Waypoint("ne_corner", (480.0, 460.0, 0.0), radius_xy=56.0, radius_z=72.0),
        }
        route = sample_ordered_routes(
            pool, spawn=(-220.0, -480.0, 0.0), spawn_yaw=45.0, map_span=1400.0,
            count=4, seed=seed, num_orders=1, time_limit=40.0,
        )[0]
        return CourseBundle(geo, route)

    raise ValueError(f"unknown unseen course: {name!r}")


UNSEEN_BLIND_SUITE = (
    ("unseen_rooftop_zigzag", 0),
    ("unseen_wall_slalom", 0),
    ("unseen_gauntlet_four_point", 7),
)


def _run_suite_with_diagnostics(policy_fn, suite, *, loader, decision_ticks=3,
                                enable_sensors=True, allow_tactical=False,
                                config_path=None):
    episodes = []
    for cname, seed in suite:
        bundle = loader(cname, seed=seed)
        env_kwargs = dict(
            decision_ticks=decision_ticks,
            enable_sensors=enable_sensors,
            allow_tactical=allow_tactical,
        )
        if config_path is not None:
            env_kwargs["config_path"] = config_path
        env = PilotArenaEnv(bundle, **env_kwargs)
        obs, _ = env.reset(seed=seed)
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
        t_cur = 0.0
        while True:
            act = policy_fn(obs)
            obs, _, term, trunc, info = env.step(act)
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
                diag = analyze_movement_episode(records)
                penalized_time = m.elapsed_s if m.completed else env.route.time_limit
                episodes.append({
                    "course": cname,
                    "seed": seed,
                    "completed": m.completed,
                    "elapsed_s": round(m.elapsed_s, 3),
                    "penalized_time_s": round(penalized_time, 3),
                    "mean_speed_xy": round(m.mean_speed_xy, 2),
                    "peak_speed_xy": diag["peak_speed_xy"],
                    "best_1s_mean_speed_xy": diag["best_1s_mean_speed_xy"],
                    "longest_high_speed_streak_s": diag["longest_high_speed_streak_s"],
                    "slide_hop_count": diag["slide_hop_count"],
                    "max_plain_bhop_chain": diag["max_plain_bhop_chain"],
                    "max_slide_bhop_chain": diag["max_slide_bhop_chain"],
                    "reason": m.termination_reason,
                })
                break

    n = len(episodes)
    comp = [e for e in episodes if e["completed"]]
    success_times = [e["elapsed_s"] for e in comp]
    return {
        "episodes_total": n,
        "episodes_completed": len(comp),
        "completion_rate": round(len(comp) / n, 4) if n else 0.0,
        "median_success_time_s": round(float(np.median(success_times)), 3) if success_times else None,
        "best_success_time_s": round(float(min(success_times)), 3) if success_times else None,
        "mean_penalized_time_s": round(float(np.mean([e["penalized_time_s"] for e in episodes])), 3) if n else 0.0,
        "mean_speed_xy": round(float(np.mean([e["mean_speed_xy"] for e in episodes])), 2) if n else 0.0,
        "episodes": episodes,
    }


def evaluate_transfer_and_forgetting(policy_fn, *, label, is_scripted_baseline,
                                     seen_suite=(("flat_sprint", 0), ("slide_hurdle", 0), ("wall_corridor", 0)),
                                     unseen_suite=UNSEEN_BLIND_SUITE,
                                     prior_seen_summary=None,
                                     decision_ticks=3, enable_sensors=True, allow_tactical=False,
                                     config_path=None):
    """Run D-031 paired seen vs blind-unseen evaluation and compute forgetting delta."""
    if type(is_scripted_baseline) is not bool:
        raise ValueError("is_scripted_baseline must be a strict bool")
    seen_res = _run_suite_with_diagnostics(
        policy_fn, seen_suite, loader=make_course,
        decision_ticks=decision_ticks, enable_sensors=enable_sensors,
        allow_tactical=allow_tactical, config_path=config_path,
    )
    unseen_res = _run_suite_with_diagnostics(
        policy_fn, unseen_suite, loader=make_unseen_course,
        decision_ticks=decision_ticks, enable_sensors=enable_sensors,
        allow_tactical=allow_tactical, config_path=config_path,
    )
    forgetting = None
    if prior_seen_summary is not None:
        forgetting = {
            "completion_rate_delta": round(
                seen_res["completion_rate"] - float(prior_seen_summary["completion_rate"]), 4
            ),
            "mean_speed_xy_delta": round(
                seen_res["mean_speed_xy"] - float(prior_seen_summary["mean_speed_xy"]), 2
            ),
            "mean_penalized_time_s_delta": round(
                seen_res["mean_penalized_time_s"] - float(prior_seen_summary["mean_penalized_time_s"]), 3
            ),
        }
    return {
        "label": str(label),
        "is_scripted_baseline": is_scripted_baseline,
        "seen": seen_res,
        "unseen_blind": unseen_res,
        "forgetting_vs_prior": forgetting,
    }
