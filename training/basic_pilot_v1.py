"""Milestone 1 standalone basic-movement model trainer & closed-loop verifier.

Locks the 5ac1019 frozen headless environment (config_motion_90_v1_frozen.json,
60 Hz outer / 144 Hz air+wall substeps, 20 Hz decisions, allow_tactical=False,
47-dim obs, 7 discrete action heads).

Key guarantees:
- Strictly separate from GatedExperimentRunner and formal motion-90-v1 gate
  (never alters 43/46 formal evidence or fabricates TrainingSignoff).
- Generates genuinely diverse spawns, initial yaws, and corridor/wall layouts
  so training cannot memorize the 4 fixed canonical trajectories (calibration30).
- Enforces strict D-016 bounded budgets (wall-clock, sample cap, finite checks)
  and reports standalone neural-policy metrics separately from scripted baselines,
  including continuous on-wall contact duration and along-wall displacement.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

from .baselines import scripted_pilot_policy
from .bc_core import BCConfig, BCUpdater
from .curriculum import AngelCityRouteFactory
from .env import MOTION_CONFIG, PilotArenaEnv
from .policy import FactorizedMLPPolicy
from .physics_instrumentation import PhysicsStepInstrumentation
from .routes import (
    CourseBundle,
    Geometry,
    RouteSpec,
    Waypoint,
    _build_synthetic_geometry,
    make_course,
)
from .spaces import ActionCodec
from .transfer_eval import UNSEEN_BLIND_SUITE, make_unseen_course


CANONICAL_BASIC_COURSES = (
    ("flat_sprint", 0),
    ("slide_hurdle", 0),
    ("wall_corridor", 0),
    ("double_wall", 0),
)

DIVERSE_FAMILIES = (
    "sprint_turn",
    "slide_hurdle_var",
    "wall_run_left",
    "wall_run_right",
    "double_wall_var",
    "courtyard_nav",
)

TRAIN_SEEDS = tuple(range(100, 112))   # 12 diverse seeds per family
VAL_SEEDS = (500, 501, 502, 503)       # 4 strictly held-out variant seeds per family


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_basic_variant(family: str, *, seed: int = 0) -> CourseBundle:
    """Build deterministic randomized-spawn/yaw/layout basic movement courses.

    Every distinct seed produces distinct spawn coordinates, initial yaw, and
    geometry/waypoint placement (addressing calibration30's duplicate-seed note).
    """
    rng = np.random.default_rng(int(seed) * 1009 + sum(ord(c) for c in family))

    if family == "sprint_turn":
        sx = float(rng.uniform(-40.0, 40.0))
        sy = float(rng.uniform(-60.0, 60.0))
        syaw = float(rng.uniform(-40.0, 40.0))
        leg1 = float(rng.uniform(360.0, 560.0))
        ang1 = math.radians(float(rng.uniform(-25.0, 25.0)))
        wx1 = sx + leg1 * math.cos(ang1)
        wy1 = sy + leg1 * math.sin(ang1)
        leg2 = float(rng.uniform(360.0, 560.0))
        ang2 = ang1 + math.radians(float(rng.uniform(-55.0, 55.0)))
        wx2 = wx1 + leg2 * math.cos(ang2)
        wy2 = wy1 + leg2 * math.sin(ang2)
        min_x = min(sx, wx1, wx2) - 240.0
        max_x = max(sx, wx1, wx2) + 240.0
        min_y = min(sy, wy1, wy2) - 240.0
        max_y = max(sy, wy1, wy2) + 240.0
        geo = _build_synthetic_geometry([([min_x, min_y, -32.0], [max_x, max_y, 0.0])])
        route = RouteSpec(
            name=f"sprint_turn_s{seed}",
            spawn=(sx, sy, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("mid", (wx1, wy1, 0.0), radius_xy=52.0, radius_z=64.0),
                Waypoint("end", (wx2, wy2, 0.0), radius_xy=56.0, radius_z=64.0),
            ),
            time_limit=14.0,
        )
        return CourseBundle(geo, route)

    if family == "slide_hurdle_var":
        sx = float(rng.uniform(-35.0, 35.0))
        sy = float(rng.uniform(-55.0, 55.0))
        syaw = float(rng.uniform(-18.0, 18.0))
        soffit_x0 = float(rng.uniform(220.0, 310.0))
        soffit_len = float(rng.uniform(130.0, 200.0))
        hurdle_x0 = soffit_x0 + soffit_len + float(rng.uniform(160.0, 250.0))
        hurdle_h = float(rng.uniform(24.0, 30.0))
        end_x = hurdle_x0 + float(rng.uniform(240.0, 340.0))
        end_y = float(rng.uniform(-45.0, 45.0))
        geo = _build_synthetic_geometry([
            ([-160.0, -200.0, -32.0], [end_x + 220.0, 200.0, 0.0]),
            ([soffit_x0, -200.0, 54.0], [soffit_x0 + soffit_len, 200.0, 120.0]),
            ([hurdle_x0, -200.0, 0.0], [hurdle_x0 + 36.0, 200.0, hurdle_h]),
        ])
        route = RouteSpec(
            name=f"slide_hurdle_var_s{seed}",
            spawn=(sx, sy, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("post_slide", (soffit_x0 + soffit_len + 60.0, sy * 0.4, 0.0), radius_xy=56.0, radius_z=64.0),
                Waypoint("finish", (end_x, end_y, 0.0), radius_xy=56.0, radius_z=64.0),
            ),
            time_limit=16.0,
        )
        return CourseBundle(geo, route)

    if family in ("wall_run_left", "wall_run_right"):
        side = 1.0 if family == "wall_run_left" else -1.0  # +1 = left (+y), -1 = right (-y)
        wall_y = side * float(rng.uniform(76.0, 92.0))
        sx = float(rng.uniform(-30.0, 30.0))
        sy = wall_y - side * float(rng.uniform(22.0, 30.0))
        syaw = float(rng.uniform(-8.0, 8.0))
        takeoff_end = float(rng.uniform(210.0, 260.0))
        chasm_len = float(rng.uniform(430.0, 520.0))
        land_start = takeoff_end + chasm_len
        land_x = land_start + float(rng.uniform(170.0, 240.0))
        land_y = -side * float(rng.uniform(0.0, 45.0))
        w_min_y = wall_y if side > 0 else wall_y - 32.0
        w_max_y = wall_y + 32.0 if side > 0 else wall_y
        geo = _build_synthetic_geometry([
            ([-140.0, -180.0, -32.0], [takeoff_end, 180.0, 0.0]),
            ([land_start, -180.0, -32.0], [land_x + 260.0, 180.0, 0.0]),
            ([takeoff_end - 120.0, w_min_y, 0.0], [land_start + 80.0, w_max_y, 260.0]),
        ])
        mid_x = takeoff_end + chasm_len * 0.50
        mid_y = wall_y - side * 24.0
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(sx, sy, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("wall_mid", (mid_x, mid_y, 44.0), radius_xy=66.0, radius_z=96.0),
                Waypoint("landing", (land_x, land_y, 0.0), radius_xy=76.0, radius_z=80.0, require_ground=True),
            ),
            time_limit=16.0,
            min_wallruns=1,
        )
        return CourseBundle(geo, route)

    if family == "double_wall_var":
        flip = 1.0 if (int(seed) % 2 == 0) else -1.0  # alternate left->right and right->left!
        sx = float(rng.uniform(-25.0, 25.0))
        w1_y = flip * 80.0
        w2_y = -flip * 80.0
        sy = w1_y - flip * float(rng.uniform(22.0, 28.0))
        syaw = float(rng.uniform(-6.0, 6.0))
        takeoff_end = float(rng.uniform(210.0, 235.0))
        gap_len = float(rng.uniform(610.0, 675.0))
        land_start = takeoff_end + gap_len
        w1_min, w1_max = (w1_y, w1_y + 32.0) if flip > 0 else (w1_y - 32.0, w1_y)
        w2_min, w2_max = (w2_y, w2_y + 32.0) if flip < 0 else (w2_y - 32.0, w2_y)
        geo = _build_synthetic_geometry([
            ([-140.0, -180.0, -32.0], [takeoff_end, 180.0, 0.0]),
            ([land_start, -180.0, -32.0], [land_start + 520.0, 180.0, 0.0]),
            ([takeoff_end - 110.0, w1_min, 0.0], [takeoff_end + gap_len * 0.56, w1_max, 260.0]),
            ([takeoff_end + gap_len * 0.34, w2_min, 0.0], [land_start + 100.0, w2_max, 260.0]),
        ])
        route = RouteSpec(
            name=f"double_wall_var_s{seed}",
            spawn=(sx, sy, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("w1_mid", (takeoff_end + gap_len * 0.32, w1_y - flip * 24.0, 48.0), radius_xy=68.0, radius_z=96.0),
                Waypoint("w2_mid", (takeoff_end + gap_len * 0.72, w2_y + flip * 24.0, 56.0), radius_xy=68.0, radius_z=104.0),
                Waypoint("landing", (land_start + 210.0, 0.0, 0.0), radius_xy=80.0, radius_z=80.0, require_ground=True),
            ),
            time_limit=20.0,
            min_wallruns=2,
        )
        return CourseBundle(geo, route)

    if family == "courtyard_nav":
        return make_course("mixed_five_point", seed=int(seed))

    raise ValueError(f"unknown basic movement family: {family!r}")


def _build_training_bundles() -> list[tuple[str, CourseBundle, int]]:
    items: list[tuple[str, CourseBundle, int]] = []
    for cname, sd in CANONICAL_BASIC_COURSES:
        items.append((f"canonical/{cname}", make_course(cname, seed=sd), sd))
    for fam in DIVERSE_FAMILIES:
        for sd in TRAIN_SEEDS:
            items.append((fam, make_basic_variant(fam, seed=sd), sd))
    return items


def _build_val_bundles() -> list[tuple[str, CourseBundle, int]]:
    items: list[tuple[str, CourseBundle, int]] = []
    for fam in DIVERSE_FAMILIES:
        for sd in VAL_SEEDS:
            items.append((fam, make_basic_variant(fam, seed=sd), sd))
    return items


def _build_unseen_bundles() -> list[tuple[str, CourseBundle, int]]:
    return [
        (f"unseen/{cname}", make_unseen_course(cname, seed=sd), sd)
        for cname, sd in UNSEEN_BLIND_SUITE
    ]


def rollout_episode(bundle: CourseBundle, policy_fn, *, seed: int = 0,
                    decision_ticks: int = 3, max_decisions: int = 600,
                    record_expert_for_dagger: bool = False,
                    enable_physics_instrumentation: bool = False):
    """Run one closed-loop episode and measure completion + continuous wall-run metrics.

    Continuous wall-run metrics strictly require consecutive decisions with
    active wall contact (`arena.wall_normal is not None`), computing continuous
    on-wall duration and along-wall horizontal displacement (never counting
    single-frame wall taps as sustained wall-runs).

    When ``enable_physics_instrumentation=True``, attaches a read-only 60 Hz
    per-physics-step observer (``ep["physics_60hz"]``) without altering arena
    state, observations, rewards, or any legacy metric field.
    """
    env = PilotArenaEnv(
        bundle,
        config_path=MOTION_CONFIG,
        decision_ticks=decision_ticks,
        enable_sensors=True,
        allow_tactical=False,
    )
    codec = ActionCodec(allow_tactical=False)
    obs, _ = env.reset(seed=seed)
    phys_inst = None
    if enable_physics_instrumentation:
        phys_inst = PhysicsStepInstrumentation(env)
        env.tick_observer = phys_inst.on_tick

    infer_ms = []
    dagger_obs = []
    dagger_acts = []
    step_speeds = []
    total_xy_travel = 0.0

    wall_active = False
    wall_seg_normal = None
    wall_seg_dist = 0.0
    prev_xy = env.arena.feet[:2].copy()
    wall_segments = []  # list of (duration_s, along_wall_disp_hu, steps)
    wall_seg_steps = 0
    kick_count = 0
    ground_walk_s = 0.0
    t_cur = 0.0

    completed = False
    term_reason = "max_decisions"
    info = {}

    for _ in range(max_decisions):
        if not np.isfinite(obs).all():
            raise ValueError("non-finite observation during rollout_episode")
        if record_expert_for_dagger:
            exp_act = codec.encode(scripted_pilot_policy(obs, use_stim=False))
            dagger_obs.append(obs.copy())
            dagger_acts.append(exp_act)

        t0 = time.perf_counter()
        act = policy_fn(obs)
        infer_ms.append((time.perf_counter() - t0) * 1000.0)

        obs, _, term, trunc, info = env.step(act)
        t_cur += env.dt_decision
        cur_xy = env.arena.feet[:2].copy()
        delta_xy = cur_xy - prev_xy
        total_xy_travel += float(np.linalg.norm(delta_xy))
        step_speeds.append(float(info.get("speed_xy", 0.0)))
        if "kick" in info.get("events", ()):
            kick_count += 1

        wn = env.arena.wall_normal
        if t_cur > 0.40 and env._grounded and not env.arena.in_slide and wn is None:
            ground_walk_s += env.dt_decision
        if wn is not None:
            wn_xy = np.array([float(wn[0]), float(wn[1])], dtype=float)
            wn_norm = float(np.linalg.norm(wn_xy))
            wn_unit = wn_xy / wn_norm if wn_norm > 1e-9 else None
            same_wall = (
                wall_active
                and wall_seg_normal is not None
                and wn_unit is not None
                and float(np.dot(wall_seg_normal, wn_unit)) >= 0.95
            )
            if not same_wall:
                if wall_active and wall_seg_steps >= 2:
                    dur = max(0.0, (wall_seg_steps - 1) * env.dt_decision)
                    wall_segments.append((dur, wall_seg_dist, wall_seg_steps))
                wall_active = True
                wall_seg_normal = wn_unit
                wall_seg_dist = 0.0
                wall_seg_steps = 1
            else:
                # Project horizontal displacement strictly onto the wall tangent.
                tang = np.array([-wn_unit[1], wn_unit[0]], dtype=float)
                wall_seg_dist += abs(float(np.dot(delta_xy, tang)))
                wall_seg_steps += 1
        elif wall_active:
            if wall_seg_steps >= 2:
                dur = max(0.0, (wall_seg_steps - 1) * env.dt_decision)
                wall_segments.append((dur, wall_seg_dist, wall_seg_steps))
            wall_active = False
            wall_seg_normal = None
            wall_seg_steps = 0

        prev_xy = cur_xy
        if term or trunc:
            m = info["metrics"]
            completed = bool(m.completed)
            term_reason = str(m.termination_reason)
            break

    if wall_active and wall_seg_steps >= 2:
        dur = max(0.0, (wall_seg_steps - 1) * env.dt_decision)
        wall_segments.append((dur, wall_seg_dist, wall_seg_steps))

    m = info.get("metrics")
    max_wall_dur = max((s[0] for s in wall_segments), default=0.0)
    tot_wall_dur = sum(s[0] for s in wall_segments)
    max_wall_disp = max((s[1] for s in wall_segments), default=0.0)
    tot_wall_disp = sum(s[1] for s in wall_segments)
    sustained_wall_segments = sum(1 for d, disp, st in wall_segments if st >= 3 and disp >= 40.0)
    sustained_wall_disps = [round(float(disp), 2) for _, disp, st in wall_segments if st >= 3 and disp >= 40.0]

    mean_spd = float(m.mean_speed_xy) if m is not None else (float(np.mean(step_speeds)) if step_speeds else 0.0)
    peak_spd = float(m.peak_speed_xy) if m is not None else (float(max(step_speeds)) if step_speeds else 0.0)
    elapsed_val = float(m.elapsed_s) if m is not None else float(t_cur)
    ground_walk_ratio = min(1.0, ground_walk_s / max(elapsed_val, 1e-6))
    ep = {
        "course": bundle.route.name,
        "seed": int(seed),
        "completed": completed,
        "reason": term_reason,
        "fell": term_reason == "fell",
        "waypoints": f"{m.waypoints_reached}/{m.total_waypoints}" if m is not None else f"{env.referee.wp_index}/{len(env.route.waypoints)}",
        "elapsed_s": round(elapsed_val, 3),
        "mean_speed_xy": round(mean_spd, 2),
        "peak_speed_xy": round(peak_spd, 2),
        "total_xy_travel_hu": round(total_xy_travel, 2),
        "ground_walk_time_s": round(ground_walk_s, 3),
        "ground_walk_ratio": round(ground_walk_ratio, 4),
        "wall_segments_sustained": sustained_wall_segments,
        "wall_segments_hu": sustained_wall_disps,
        "wall_max_duration_s": round(max_wall_dur, 3),
        "wall_total_duration_s": round(tot_wall_dur, 3),
        "wall_max_disp_hu": round(max_wall_disp, 2),
        "wall_total_disp_hu": round(tot_wall_disp, 2),
        "kick_count": kick_count,
        "decisions": len(infer_ms),
    }
    if phys_inst is not None:
        ep["physics_60hz"] = phys_inst.finalize()
    return ep, infer_ms, dagger_obs, dagger_acts


def _summarize_group(episodes: list[dict], infer_ms: list[float]) -> dict:
    n = len(episodes)
    comp = sum(1 for e in episodes if e["completed"])
    falls = sum(1 for e in episodes if e["fell"])
    fails = [
        {"course": e["course"], "seed": e["seed"], "reason": e["reason"], "waypoints": e["waypoints"]}
        for e in episodes if not e["completed"]
    ]
    lat = np.asarray(infer_ms, dtype=np.float64)
    return {
        "episodes_total": n,
        "episodes_completed": comp,
        "completion_rate": round(comp / n, 4) if n else 0.0,
        "fall_count": falls,
        "failure_count": n - comp,
        "mean_speed_xy": round(float(np.mean([e["mean_speed_xy"] for e in episodes])), 2) if n else 0.0,
        "wall_max_duration_s": round(max((e["wall_max_duration_s"] for e in episodes), default=0.0), 3),
        "wall_max_disp_hu": round(max((e["wall_max_disp_hu"] for e in episodes), default=0.0), 2),
        "sustained_wall_episodes": sum(1 for e in episodes if e["wall_segments_sustained"] > 0),
        "inference_p95_ms": round(float(np.percentile(lat, 95)), 4) if len(lat) else 0.0,
        "failures": fails,
    }


def evaluate_suite_paired(policy: FactorizedMLPPolicy | None, bundles: list[tuple[str, CourseBundle, int]], *,
                          include_scripted: bool = True) -> dict:
    """Evaluate standalone neural policy (no scripted fallback) and optional scripted baseline."""
    out = {}
    if policy is not None:
        all_eps, all_ms = [], []
        by_family = {}
        for fam, bundle, sd in bundles:
            ep, ms, _, _ = rollout_episode(
                bundle, lambda o, p=policy: p.act(o, deterministic=True)[0], seed=sd
            )
            all_eps.append(ep)
            all_ms.extend(ms)
            by_family.setdefault(fam, ([], []))[0].append(ep)
            by_family[fam][1].extend(ms)
        out["policy"] = {
            "is_scripted_baseline": False,
            "overall": _summarize_group(all_eps, all_ms),
            "by_family": {k: _summarize_group(v[0], v[1]) for k, v in by_family.items()},
        }
    if include_scripted:
        s_eps, s_ms = [], []
        s_by_fam = {}
        for fam, bundle, sd in bundles:
            ep, ms, _, _ = rollout_episode(
                bundle, lambda o: scripted_pilot_policy(o, use_stim=False), seed=sd
            )
            s_eps.append(ep)
            s_ms.extend(ms)
            s_by_fam.setdefault(fam, ([], []))[0].append(ep)
            s_by_fam[fam][1].extend(ms)
        out["scripted_baseline"] = {
            "is_scripted_baseline": True,
            "overall": _summarize_group(s_eps, s_ms),
            "by_family": {k: _summarize_group(v[0], v[1]) for k, v in s_by_fam.items()},
        }
    return out


def evaluate_real_angel_city_smoke(policy: FactorizedMLPPolicy, city_root: Path, *,
                                   max_decisions: int = 120) -> dict:
    """Run standalone loaded policy on real unpacked mp_angel_city geometry (calibrated layer)."""
    geo = Geometry(Path(city_root))
    factory = AngelCityRouteFactory(geo, clip_mode=None, count=4, train_seeds=(1000, 1001), eval_seeds=(9000, 9001))
    bundles = factory.build_split("eval", num_orders=1)
    eps, all_ms = [], []
    for idx, bundle in enumerate(bundles):
        ep, ms, _, _ = rollout_episode(
            bundle,
            lambda o, p=policy: p.act(o, deterministic=True)[0],
            seed=9000 + idx,
            max_decisions=max_decisions,
        )
        eps.append(ep)
        all_ms.extend(ms)
    return {
        "city_root": str(city_root),
        "layer": bundles[0].clip_mode if bundles else None,
        "max_decisions": max_decisions,
        "summary": _summarize_group(eps, all_ms),
        "episodes": eps,
    }


@dataclass(frozen=True)
class BasicTrainBudget:
    """D-016 bounded budget for Milestone 1 small-scale basic movement training."""

    hidden_sizes: tuple = (128, 128)
    seed: int = 20270101
    initial_epochs: int = 28
    dagger_rounds: int = 3
    dagger_epochs: int = 14
    batch_size: int = 64
    learning_rate: float = 2.5e-3
    max_samples: int = 30000
    max_wall_seconds: float = 240.0

    def __post_init__(self):
        if not math.isfinite(self.max_wall_seconds) or self.max_wall_seconds <= 0:
            raise ValueError("max_wall_seconds must be positive finite")
        if not math.isfinite(self.learning_rate) or self.learning_rate <= 0:
            raise ValueError("learning_rate must be positive finite")
        if self.max_samples < 1 or self.batch_size < 1:
            raise ValueError("max_samples and batch_size must be >= 1")


def _policy_is_finite(policy: FactorizedMLPPolicy) -> bool:
    for arr in (*policy.weights, *policy.biases, *policy.ln_gammas, *policy.ln_betas,
                policy.actor_w, policy.actor_b, policy.value_w, policy.value_b):
        if not np.isfinite(arr).all():
            return False
    return True


def train_basic_pilot_v1(out_checkpoint: Path, *, budget: BasicTrainBudget = BasicTrainBudget()) -> dict:
    """Train Milestone 1 basic movement model via diverse-layout BC + bounded DAgger."""
    t_start = time.perf_counter()
    train_bundles = _build_training_bundles()
    val_bundles = _build_val_bundles()
    codec = ActionCodec(allow_tactical=False)

    # 1. Collect strictly completed expert demonstrations across diverse spawns/yaws/layouts
    obs_list = []
    act_list = []
    expert_completed = 0

    def _append_rebalanced(d_obs, d_acts):
        for o, a in zip(d_obs, d_acts):
            # Oversample rare 1-frame jump/wall-kick (head 3) & crouch/slide (head 4) transitions
            # so uniform cross-entropy does not drown out critical takeoff/kick-off decisions.
            reps = 4 if int(a[3]) == 1 else (2 if int(a[4]) == 1 else 1)
            for _ in range(reps):
                obs_list.append(o)
                act_list.append(a)

    for _, bundle, sd in train_bundles:
        ep, _, d_obs, d_acts = rollout_episode(
            bundle,
            lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd,
            record_expert_for_dagger=True,
        )
        if ep["completed"]:
            expert_completed += 1
            _append_rebalanced(d_obs, d_acts)

    if not obs_list:
        raise RuntimeError("No completed expert demonstrations collected")

    obs_arr = np.asarray(obs_list[:budget.max_samples], dtype=np.float32)
    act_arr = np.asarray(act_list[:budget.max_samples], dtype=np.int64)

    policy = FactorizedMLPPolicy(
        int(obs_arr.shape[1]),
        codec.space.nvec,
        hidden_sizes=budget.hidden_sizes,
        seed=budget.seed,
    )
    out_checkpoint = Path(out_checkpoint)
    out_checkpoint.parent.mkdir(parents=True, exist_ok=True)

    best_key = None
    best_round = -1
    history = []

    def _run_epochs(n_epochs: int, lr: float, round_idx: int):
        updater = BCUpdater(
            policy,
            BCConfig(learning_rate=lr, batch_size=budget.batch_size, max_grad_norm=1.0),
            seed=budget.seed + round_idx * 97,
        )
        last_m = None
        for ep_i in range(n_epochs):
            if time.perf_counter() - t_start > budget.max_wall_seconds:
                return last_m, "max_wall_seconds"
            # Cosine LR decay within round for crisp convergence
            frac = ep_i / max(1, n_epochs - 1)
            updater.optimizer.lr = lr * (0.15 + 0.85 * 0.5 * (1.0 + math.cos(math.pi * frac)))
            last_m = updater.train_epoch(obs_arr, act_arr)
            if not math.isfinite(last_m["bc_loss"]) or not _policy_is_finite(policy):
                raise RuntimeError("D-016 stop: non-finite loss or weights during basic BC training")
        return last_m, "ok"

    # Round 0: pure BC on diverse expert demonstrations
    m0, status = _run_epochs(budget.initial_epochs, budget.learning_rate, 0)
    val0 = evaluate_suite_paired(policy, val_bundles, include_scripted=False)["policy"]["overall"]
    best_key = (val0["completion_rate"], -val0["fall_count"], val0["mean_speed_xy"])
    best_round = 0
    policy.save_npz(out_checkpoint)
    history.append({
        "round": 0,
        "dataset_size": int(obs_arr.shape[0]),
        "bc_loss": round(float(m0["bc_loss"]), 5),
        "joint_exact_acc": round(float(m0["joint_exact_acc"]), 4),
        "val_completion_rate": val0["completion_rate"],
        "val_fall_count": val0["fall_count"],
        "status": status,
    })

    # Rounds 1..K: bounded DAgger on-policy state aggregation (strictly on training variants!)
    for r in range(1, budget.dagger_rounds + 1):
        if time.perf_counter() - t_start > budget.max_wall_seconds:
            break
        new_obs, new_acts = [], []
        for _, bundle, sd in train_bundles:
            ep, _, d_obs, d_acts = rollout_episode(
                bundle,
                lambda o, p=policy: p.act(o, deterministic=True)[0],
                seed=sd + r * 17,
                record_expert_for_dagger=True,
            )
            # Prioritize failed / near-miss trajectories + oversample rare jump/kick transitions
            if not ep["completed"]:
                for o, a in zip(d_obs, d_acts):
                    reps = 3 if int(a[3]) == 1 else 1
                    for _ in range(reps):
                        new_obs.append(o)
                        new_acts.append(a)
            else:
                for idx_s, (o, a) in enumerate(zip(d_obs, d_acts)):
                    if int(a[3]) == 1 or idx_s % 3 == 0:
                        new_obs.append(o)
                        new_acts.append(a)
        if new_obs and obs_arr.shape[0] < budget.max_samples:
            room = budget.max_samples - obs_arr.shape[0]
            obs_arr = np.concatenate([obs_arr, np.asarray(new_obs[:room], dtype=np.float32)], axis=0)
            act_arr = np.concatenate([act_arr, np.asarray(new_acts[:room], dtype=np.int64)], axis=0)

        lr_r = budget.learning_rate * (0.65 ** r)
        mr, status = _run_epochs(budget.dagger_epochs, lr_r, r)
        val_r = evaluate_suite_paired(policy, val_bundles, include_scripted=False)["policy"]["overall"]
        key_r = (val_r["completion_rate"], -val_r["fall_count"], val_r["mean_speed_xy"])
        if key_r >= best_key and _policy_is_finite(policy):
            best_key = key_r
            best_round = r
            policy.save_npz(out_checkpoint)
        history.append({
            "round": r,
            "dataset_size": int(obs_arr.shape[0]),
            "bc_loss": round(float(mr["bc_loss"]), 5) if mr else None,
            "joint_exact_acc": round(float(mr["joint_exact_acc"]), 4) if mr else None,
            "val_completion_rate": val_r["completion_rate"],
            "val_fall_count": val_r["fall_count"],
            "status": status,
        })

    return {
        "checkpoint": str(out_checkpoint),
        "checkpoint_sha256": _file_sha256(out_checkpoint),
        "physics_sha256": _file_sha256(MOTION_CONFIG),
        "expert_train_completed": f"{expert_completed}/{len(train_bundles)}",
        "parameter_count": policy.parameter_count(),
        "best_round": best_round,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "history": history,
    }


def evaluate_basic_checkpoint(checkpoint_path: Path, *, city_root: Path | None = None) -> dict:
    """Load saved .npz weights fresh from disk and run full standalone closed-loop verification."""
    ckpt = Path(checkpoint_path)
    policy = FactorizedMLPPolicy.load_npz(ckpt)
    if not _policy_is_finite(policy):
        raise ValueError("loaded checkpoint contains non-finite weights")
    canonical = [
        (cname, make_course(cname, seed=sd), sd) for cname, sd in CANONICAL_BASIC_COURSES
    ]
    report = {
        "checkpoint": str(ckpt),
        "checkpoint_sha256": _file_sha256(ckpt),
        "physics_sha256": _file_sha256(MOTION_CONFIG),
        "model_summary": {
            "obs_dim": policy.obs_dim,
            "action_nvec": list(policy.action_nvec),
            "hidden_sizes": list(policy.hidden_sizes),
            "parameter_count": policy.parameter_count(),
            "allow_tactical": False,
        },
        "canonical_4_courses": evaluate_suite_paired(policy, canonical, include_scripted=True),
        "heldout_diverse_variants": evaluate_suite_paired(policy, _build_val_bundles(), include_scripted=True),
        "unseen_blind_layouts": evaluate_suite_paired(policy, _build_unseen_bundles(), include_scripted=True),
    }
    if city_root is not None:
        report["real_angel_city_smoke"] = evaluate_real_angel_city_smoke(policy, Path(city_root))
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Milestone 1 basic-movement model trainer & standalone verifier")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_tr = sub.add_parser("train", help="Train bounded Milestone 1 BC+DAgger checkpoint")
    p_tr.add_argument("--out", type=Path, default=Path("models/pilot_basic_v1.npz"))
    p_tr.add_argument("--seed", type=int, default=20270101)
    p_tr.add_argument("--dagger-rounds", type=int, default=3)
    p_tr.add_argument("--max-wall-seconds", type=float, default=240.0)

    p_ev = sub.add_parser("eval", help="Standalone closed-loop evaluation of a saved checkpoint")
    p_ev.add_argument("--checkpoint", type=Path, required=True)
    p_ev.add_argument("--city", type=Path, default=None, help="Optional local unpacked mp_angel_city extracted dir")
    p_ev.add_argument("--out-json", type=Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "train":
        budget = BasicTrainBudget(
            seed=args.seed,
            dagger_rounds=args.dagger_rounds,
            max_wall_seconds=args.max_wall_seconds,
        )
        res = train_basic_pilot_v1(args.out, budget=budget)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    rep = evaluate_basic_checkpoint(args.checkpoint, city_root=args.city)
    text = json.dumps(rep, indent=2, ensure_ascii=False)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
