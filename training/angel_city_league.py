"""Milestone 3: Real Angel City 4-waypoint long-route multi-model competitive league.

Runs a bounded, CPU-only Population-Based Best-of-N Champion League on real
unpacked Titanfall 2 `mp_angel_city` geometry (`calibrated` layer) with strict
spatial 3-sector isolation:
- West Train Sector (X < 600):      4-waypoint long routes + champion trajectory pool
- Mid Val Sector (600 <= X < 1600): tournament ranking, elimination & checkpoint selection
- East Blind Sector (X >= 1600):    strictly held-out final championship evaluation only

Key guarantees:
- Pure NumPy CPU-only, bounded D-016 wall-clock & finite checks, NO large-scale PPO.
- Never modifies GatedExperimentRunner, formal 43/46 gate, or frozen physics.
- Champion distillation ONLY accepts strictly faster, completed, fall-free West-sector
  trajectories, enabling learned policies to surpass the scripted baseline's speed
  while preserving 4/4 canonical anti-forgetting performance.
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

from .angel_city_parkour import (
    BLIND_SECTOR,
    TRAIN_SECTOR,
    VAL_SECTOR,
    mine_reachable_sector_routes,
)
from .baselines import scripted_pilot_policy
from .basic_pilot_v1 import (
    CANONICAL_BASIC_COURSES,
    _build_unseen_bundles,
    _policy_is_finite,
    evaluate_suite_paired,
    rollout_episode,
)
from .bc_core import BCConfig, BCUpdater
from .env import MOTION_CONFIG, PilotArenaEnv
from .policy import FactorizedMLPPolicy
from .points_league import PointsLeagueConfig, score_league_round_points
from .routes import CourseBundle, Geometry, make_course
from .spaces import ActionCodec


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _clone_policy(src: FactorizedMLPPolicy, *, noise_std: float = 0.0, rng=None) -> FactorizedMLPPolicy:
    """Deep-copy a FactorizedMLPPolicy with optional small Gaussian mutation."""
    dst = FactorizedMLPPolicy(src.obs_dim, src.action_nvec, hidden_sizes=src.hidden_sizes, seed=0)
    for i in range(len(src.weights)):
        dst.weights[i] = src.weights[i].copy()
        dst.biases[i] = src.biases[i].copy()
        dst.ln_gammas[i] = src.ln_gammas[i].copy()
        dst.ln_betas[i] = src.ln_betas[i].copy()
    dst.actor_w = src.actor_w.copy()
    dst.actor_b = src.actor_b.copy()
    dst.value_w = src.value_w.copy()
    dst.value_b = src.value_b.copy()
    if noise_std > 0.0:
        r = np.random.default_rng(0) if rng is None else rng
        for i in range(len(dst.weights)):
            dst.weights[i] += r.normal(0.0, noise_std, size=dst.weights[i].shape).astype(np.float32)
        dst.actor_w += r.normal(0.0, noise_std * 0.5, size=dst.actor_w.shape).astype(np.float32)
    return dst


@dataclass(frozen=True)
class WallPriorityTimeConfig:
    """Time-bonus & ground-walk-penalty scoring rewarding long continuous wall-runs.

    Anti-farming guarantees (D-024/D-025/D-040):
    - Time bonuses settle ONLY on completed routes (failed/fallen routes pay full time_limit).
    - Only sustained same-wall tangent segments (>= 3 decisions, >= 40 HU) earn credit;
      continuous runs beyond `long_wall_threshold_hu` earn an extra progressive rate.
    - Total wall time bonus is capped at `max_wall_bonus_frac * elapsed_s`.
    - Ground-walking beyond `ground_grace_ratio` incurs linear time penalty, plus an
      extra flat penalty for pure street-walkers (0 sustained wall-runs & high ground ratio).
    """

    base_bonus_s_per_hu: float = 0.0045
    long_wall_threshold_hu: float = 150.0
    long_wall_extra_s_per_hu: float = 0.0035
    max_wall_bonus_frac: float = 0.40
    ground_grace_ratio: float = 0.30
    ground_penalty_per_s: float = 0.55
    pure_walker_ratio_thresh: float = 0.65
    pure_walker_flat_penalty_s: float = 2.50


def compute_wall_priority_time(
    ep: dict,
    *,
    time_limit: float,
    cfg: WallPriorityTimeConfig = WallPriorityTimeConfig(),
) -> dict:
    """Compute effective league time with progressive long-wall bonus & ground-walk penalty."""
    completed = bool(ep.get("completed", False))
    elapsed = float(ep.get("elapsed_s", time_limit))
    g_time = max(0.0, float(ep.get("ground_walk_time_s", 0.0)))
    g_ratio = max(0.0, min(1.0, float(ep.get("ground_walk_ratio", 0.0))))
    segs = [float(d) for d in ep.get("wall_segments_hu", ()) if float(d) >= 40.0]

    excess_ground_s = max(0.0, g_time - cfg.ground_grace_ratio * max(elapsed, 0.0))
    ground_penalty_s = cfg.ground_penalty_per_s * excess_ground_s
    if not segs and g_ratio > cfg.pure_walker_ratio_thresh:
        ground_penalty_s += cfg.pure_walker_flat_penalty_s

    if not completed:
        eff = float(time_limit) + ground_penalty_s
        return {
            "effective_time_s": round(eff, 3),
            "wall_time_bonus_s": 0.0,
            "ground_walk_penalty_s": round(ground_penalty_s, 3),
        }

    raw_bonus = 0.0
    for d in segs:
        raw_bonus += cfg.base_bonus_s_per_hu * d
        if d > cfg.long_wall_threshold_hu:
            raw_bonus += cfg.long_wall_extra_s_per_hu * (d - cfg.long_wall_threshold_hu)
    wall_bonus_s = min(cfg.max_wall_bonus_frac * elapsed, raw_bonus)
    eff = max(0.50 * elapsed, elapsed - wall_bonus_s + ground_penalty_s)
    return {
        "effective_time_s": round(eff, 3),
        "wall_time_bonus_s": round(wall_bonus_s, 3),
        "ground_walk_penalty_s": round(ground_penalty_s, 3),
    }


def rollout_collect_own_trajectory(
    bundle: CourseBundle,
    policy: FactorizedMLPPolicy,
    *,
    seed: int = 0,
    explore_prob: float = 0.0,
    wall_seek_prob: float = 0.0,
    rng=None,
    max_decisions: int = 620,
    time_cfg: WallPriorityTimeConfig = WallPriorityTimeConfig(),
):
    """Run policy on a route and capture its OWN (obs, action) trajectory + wall-priority score."""
    r = np.random.default_rng(seed) if rng is None else rng
    traj_obs, traj_acts = [], []

    def _policy_with_explore(obs):
        use_stoch = explore_prob > 0.0 and float(r.random()) < explore_prob
        act = np.asarray(policy.act(obs, rng=r, deterministic=not use_stoch)[0], dtype=np.int64).copy()
        # Optional West-sector exploration: when grounded near a runnable building wall,
        # occasionally jump toward it so competitors discover faster wall-running lines!
        if wall_seek_prob > 0.0 and len(obs) >= 47:
            grounded = float(obs[7]) > 0.5
            on_wall = float(obs[10]) > 0.5
            s = obs[-21:]
            r_dist, r_run = float(s[0]), float(s[1])
            l_dist, l_run = float(s[12]), float(s[13])
            if grounded and not on_wall and float(r.random()) < wall_seek_prob:
                if l_run > 0.5 and l_dist < 0.55 and (r_run < 0.5 or l_dist <= r_dist):
                    act[3] = 1  # jump
                    act[6] = 1  # wall_intent = left
                elif r_run > 0.5 and r_dist < 0.55:
                    act[3] = 1  # jump
                    act[6] = 2  # wall_intent = right
            elif on_wall and float(obs[12]) < 0.65 and float(r.random()) < wall_seek_prob:
                # Encourage staying on the wall longer instead of prematurely jumping off
                act[3] = 0
                act[6] = 3  # auto keep wall
        traj_obs.append(obs.copy())
        traj_acts.append(act.copy())
        return act

    ep, _, _, _ = rollout_episode(
        bundle,
        _policy_with_explore,
        seed=seed,
        max_decisions=max_decisions,
    )
    score = compute_wall_priority_time(ep, time_limit=float(bundle.route.time_limit), cfg=time_cfg)
    return (
        bool(ep["completed"]),
        bool(ep["fell"]),
        float(score["effective_time_s"]),
        float(ep["elapsed_s"]),
        float(ep["mean_speed_xy"]),
        traj_obs,
        traj_acts,
    )


def _summarize_penalized_time(
    bundles: list[tuple[str, CourseBundle, int]],
    policy: FactorizedMLPPolicy,
    *,
    time_cfg: WallPriorityTimeConfig = WallPriorityTimeConfig(),
) -> dict:
    """Evaluate policy deterministically and compute raw + wall-priority effective time & wall stats."""
    eps = []
    infer_ms = []
    penalized = []
    eff_times = []
    bonuses = []
    penalties = []
    for _, bundle, sd in bundles:
        ep, ms, _, _ = rollout_episode(
            bundle,
            lambda o, p=policy: p.act(o, deterministic=True)[0],
            seed=sd,
            max_decisions=int(bundle.route.time_limit * 20) + 10,
        )
        eps.append(ep)
        infer_ms.extend(ms)
        penalized.append(float(ep["elapsed_s"]) if ep["completed"] else float(bundle.route.time_limit))
        wt = compute_wall_priority_time(ep, time_limit=float(bundle.route.time_limit), cfg=time_cfg)
        eff_times.append(wt["effective_time_s"])
        bonuses.append(wt["wall_time_bonus_s"])
        penalties.append(wt["ground_walk_penalty_s"])

    n = len(eps)
    comp = sum(1 for e in eps if e["completed"])
    falls = sum(1 for e in eps if e["fell"])
    lat = np.asarray(infer_ms, dtype=np.float64)
    return {
        "episodes_total": n,
        "episodes_completed": comp,
        "completion_rate": round(comp / n, 4) if n else 0.0,
        "fall_count": falls,
        "mean_penalized_time_s": round(float(np.mean(penalized)), 3) if n else 0.0,
        "mean_effective_time_s": round(float(np.mean(eff_times)), 3) if n else 0.0,
        "mean_wall_bonus_s": round(float(np.mean(bonuses)), 3) if n else 0.0,
        "mean_ground_penalty_s": round(float(np.mean(penalties)), 3) if n else 0.0,
        "mean_ground_walk_ratio": round(float(np.mean([e["ground_walk_ratio"] for e in eps])), 4) if n else 0.0,
        "mean_speed_xy": round(float(np.mean([e["mean_speed_xy"] for e in eps])), 2) if n else 0.0,
        "mean_wall_total_disp_hu": round(float(np.mean([e["wall_total_disp_hu"] for e in eps])), 2) if n else 0.0,
        "wall_max_duration_s": round(max((e["wall_max_duration_s"] for e in eps), default=0.0), 3),
        "wall_max_disp_hu": round(max((e["wall_max_disp_hu"] for e in eps), default=0.0), 2),
        "sustained_wall_episodes": sum(1 for e in eps if e["wall_segments_sustained"] > 0),
        "inference_p95_ms": round(float(np.percentile(lat, 95)), 4) if len(lat) else 0.0,
    }


@dataclass(frozen=True)
class CompetitorSpec:
    name: str
    hidden_sizes: tuple
    learning_rate: float
    explore_prob: float
    wall_weight: int
    warmstart: bool
    wall_seek_prob: float = 0.0


DEFAULT_COMPETITORS = (
    CompetitorSpec("M1_wall_steady_192", (192, 192), 1.0e-3, 0.02, 2, True, 0.25),
    CompetitorSpec("M2_wall_seeker_192", (192, 192), 1.4e-3, 0.06, 4, True, 0.50),
    CompetitorSpec("M3_wall_hunter_128", (128, 128), 1.5e-3, 0.08, 4, False, 0.45),
    CompetitorSpec("M4_lava_floor_192", (192, 192), 1.6e-3, 0.08, 5, True, 0.65),
)


@dataclass(frozen=True)
class LeagueBudget:
    """D-016 bounded budget for Milestone 3 multi-model long-route league."""

    seed: int = 20270301
    waypoints_per_route: int = 4
    train_routes: int = 16
    val_routes: int = 8
    blind_routes: int = 10
    rounds: int = 3
    epochs_per_round: int = 10
    batch_size: int = 64
    max_samples: int = 28000
    max_wall_seconds: float = 420.0
    time_limit_s: float = 30.0
    speedup_margin_s: float = 0.05

    def __post_init__(self):
        if not math.isfinite(self.max_wall_seconds) or self.max_wall_seconds <= 0:
            raise ValueError("max_wall_seconds must be positive finite")
        if self.waypoints_per_route < 2 or self.rounds < 1 or self.epochs_per_round < 1:
            raise ValueError("invalid waypoints_per_route, rounds, or epochs_per_round")
        if self.max_samples < 1 or self.batch_size < 1:
            raise ValueError("max_samples and batch_size must be >= 1")


def _rank_key(can_stats: dict, val_stats: dict) -> tuple:
    """D-024/D-029 fair tournament ranking key using wall-priority effective time (higher is better)."""
    eff_t = float(val_stats.get("mean_effective_time_s", val_stats["mean_penalized_time_s"]))
    return (
        float(can_stats["completion_rate"]),
        float(val_stats["completion_rate"]),
        -float(val_stats["fall_count"]),
        -eff_t,
        float(val_stats["mean_speed_xy"]),
    )


def run_angel_city_league(
    city_root: Path,
    out_champion: Path,
    *,
    init_checkpoint: Path | None = None,
    budget: LeagueBudget = LeagueBudget(),
    competitors: tuple[CompetitorSpec, ...] = DEFAULT_COMPETITORS,
) -> dict:
    """Execute bounded 4-model x K-round real Angel City 4-waypoint competitive league."""
    t_start = time.perf_counter()
    geo = Geometry(Path(city_root))

    train_ac = mine_reachable_sector_routes(
        geo,
        sector_name="train_long",
        x_min=TRAIN_SECTOR[0],
        x_max=TRAIN_SECTOR[1],
        target_count=budget.train_routes,
        waypoints_per_route=budget.waypoints_per_route,
        seed=budget.seed,
        max_attempts=260,
        time_limit=budget.time_limit_s,
    )
    val_ac = mine_reachable_sector_routes(
        geo,
        sector_name="val_long",
        x_min=VAL_SECTOR[0],
        x_max=VAL_SECTOR[1],
        target_count=budget.val_routes,
        waypoints_per_route=budget.waypoints_per_route,
        seed=budget.seed + 202,
        max_attempts=260,
        time_limit=budget.time_limit_s,
    )
    canonical = [
        (f"canonical/{cname}", make_course(cname, seed=sd), sd)
        for cname, sd in CANONICAL_BASIC_COURSES
    ]

    if not train_ac or not val_ac:
        raise RuntimeError(f"Insufficient reachable long routes: train={len(train_ac)}, val={len(val_ac)}")

    codec = ActionCodec(allow_tactical=False)
    obs_dim = 47

    # 1. Seed canonical anti-forgetting demos FIRST (never dropped by max_samples cap!)
    can_demos: list[tuple[np.ndarray, np.ndarray]] = []
    for _, bundle, sd in canonical:
        ep, _, d_obs, d_acts = rollout_episode(
            bundle, lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd, max_decisions=500, record_expert_for_dagger=True,
        )
        if ep["completed"]:
            can_demos.extend(zip(d_obs, d_acts))

    # 2. Seed West-sector Champion Demonstration Pool with verified scripted baselines
    champion_pool: dict[str, dict] = {}
    for _, bundle, sd in train_ac:
        ep, _, d_obs, d_acts = rollout_episode(
            bundle, lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd, max_decisions=int(budget.time_limit_s * 20) + 10,
            record_expert_for_dagger=True,
        )
        if ep["completed"] and not ep["fell"]:
            wt0 = compute_wall_priority_time(ep, time_limit=float(budget.time_limit_s))
            champion_pool[bundle.route.name] = {
                "bundle": bundle,
                "seed": sd,
                "effective_time_s": float(wt0["effective_time_s"]),
                "elapsed_s": float(ep["elapsed_s"]),
                "mean_speed_xy": float(ep["mean_speed_xy"]),
                "source": "scripted_baseline",
                "obs": d_obs,
                "acts": d_acts,
            }

    # 3. Initialize competitors & warm-start baseline protection
    init_pol = None
    if init_checkpoint is not None:
        init_pol = FactorizedMLPPolicy.load_npz(Path(init_checkpoint))
        if not _policy_is_finite(init_pol):
            raise ValueError("init_checkpoint contains non-finite weights")

    out_champion = Path(out_champion)
    out_champion.parent.mkdir(parents=True, exist_ok=True)

    best_global_key = None
    best_global_name = "warmstart_init"
    if init_pol is not None:
        init_can = _summarize_penalized_time(canonical, init_pol)
        init_val = _summarize_penalized_time(val_ac, init_pol)
        best_global_key = _rank_key(init_can, init_val)
        init_pol.save_npz(out_champion)

    roster: list[tuple[CompetitorSpec, FactorizedMLPPolicy]] = []
    for idx, spec in enumerate(competitors):
        if spec.warmstart and init_pol is not None and init_pol.hidden_sizes == spec.hidden_sizes:
            pol = _clone_policy(
                init_pol,
                noise_std=0.008 if idx > 0 else 0.0,
                rng=np.random.default_rng(budget.seed + idx * 31),
            )
        else:
            pol = FactorizedMLPPolicy(obs_dim, codec.space.nvec, hidden_sizes=spec.hidden_sizes, seed=budget.seed + idx * 53)
        roster.append((spec, pol))

    round_logs = []
    total_champion_upgrades = 0

    for r in range(1, budget.rounds + 1):
        if time.perf_counter() - t_start > budget.max_wall_seconds:
            break

        # Train each competitor on canonical anti-forgetting + current Champion Pool + DAgger
        round_standings = []
        round_upgrades = 0
        pending_upgrades: dict[str, dict] = {}
        for idx, (spec, pol) in enumerate(roster):
            if time.perf_counter() - t_start > budget.max_wall_seconds:
                break

            obs_buf, act_buf = [], []
            # Anti-forgetting canonical replay FIRST
            for o, a in can_demos:
                reps = 3 * (3 if int(a[3]) == 1 else (2 if int(a[4]) == 1 else 1))
                for _ in range(reps):
                    obs_buf.append(o)
                    act_buf.append(a)

            # Champion demonstration pool (rebalanced for jump/crouch & competitor's wall_weight)
            for rec in champion_pool.values():
                for o, a in zip(rec["obs"], rec["acts"]):
                    on_wall = float(o[10]) > 0.5
                    reps = spec.wall_weight if on_wall else 1
                    if int(a[3]) == 1:
                        reps = max(reps, 3)
                    elif int(a[4]) == 1:
                        reps = max(reps, 2)
                    for _ in range(reps):
                        obs_buf.append(o)
                        act_buf.append(a)

            # Lightweight DAgger on failed West-sector routes (rounds >= 2 or wide fresh net)
            if r >= 2 or not spec.warmstart:
                for rec in champion_pool.values():
                    ep_d, _, d_obs, d_acts = rollout_episode(
                        rec["bundle"],
                        lambda o, p=pol: p.act(o, deterministic=True)[0],
                        seed=rec["seed"] + r * 13,
                        max_decisions=int(budget.time_limit_s * 20) + 10,
                        record_expert_for_dagger=True,
                    )
                    if not ep_d["completed"]:
                        for o, a in zip(d_obs, d_acts):
                            reps = 2 if int(a[3]) == 1 else 1
                            for _ in range(reps):
                                obs_buf.append(o)
                                act_buf.append(a)

            obs_arr = np.asarray(obs_buf[:budget.max_samples], dtype=np.float32)
            act_arr = np.asarray(act_buf[:budget.max_samples], dtype=np.int64)

            lr_cur = spec.learning_rate * (0.78 ** (r - 1))
            updater = BCUpdater(
                pol,
                BCConfig(learning_rate=lr_cur, batch_size=budget.batch_size, max_grad_norm=1.0),
                seed=budget.seed + r * 100 + idx * 17,
            )
            last_loss = None
            epochs_done = 0
            for ep_i in range(budget.epochs_per_round):
                if time.perf_counter() - t_start > budget.max_wall_seconds:
                    break
                frac = ep_i / max(1, budget.epochs_per_round - 1)
                updater.optimizer.lr = lr_cur * (0.2 + 0.8 * 0.5 * (1.0 + math.cos(math.pi * frac)))
                m = updater.train_epoch(obs_arr, act_arr)
                last_loss = float(m["bc_loss"])
                epochs_done += 1
                if not math.isfinite(last_loss) or not _policy_is_finite(pol):
                    raise RuntimeError(f"D-016 stop: non-finite loss/weights in {spec.name} round {r}")

            # Explore West Train-Sector to harvest strictly lower wall-priority effective_time_s trajectories!
            # Stage upgrades in pending_upgrades and commit after the round so all competitors
            # train on the exact same pool within a round (order-independent standings).
            rng_exp = np.random.default_rng(budget.seed + r * 503 + idx * 41)
            for rname, rec in champion_pool.items():
                best_eff = pending_upgrades[rname]["effective_time_s"] if rname in pending_upgrades else rec["effective_time_s"]
                trials_to_try = [(0.0, 0.0)]
                if spec.explore_prob > 0.0 or spec.wall_seek_prob > 0.0:
                    trials_to_try.append((spec.explore_prob, spec.wall_seek_prob))
                for ep_p, ws_p in trials_to_try:
                    comp, fell, eff_t, elap, mspd, tobs, tacts = rollout_collect_own_trajectory(
                        rec["bundle"], pol, seed=rec["seed"], explore_prob=ep_p,
                        wall_seek_prob=ws_p, rng=rng_exp,
                        max_decisions=int(budget.time_limit_s * 20) + 10,
                    )
                    if comp and not fell and tobs and eff_t < best_eff - budget.speedup_margin_s:
                        best_eff = eff_t
                        pending_upgrades[rname] = {
                            "effective_time_s": eff_t,
                            "elapsed_s": elap,
                            "mean_speed_xy": mspd,
                            "source": f"{spec.name}_r{r}",
                            "obs": tobs,
                            "acts": tacts,
                        }

            # Tournament evaluation on Mid Val Sector + Canonical 4 anti-forgetting
            can_st = _summarize_penalized_time(canonical, pol)
            val_st = _summarize_penalized_time(val_ac, pol)
            rk = _rank_key(can_st, val_st)
            if (best_global_key is None or rk > best_global_key) and _policy_is_finite(pol):
                best_global_key = rk
                best_global_name = f"{spec.name}_r{r}"
                pol.save_npz(out_champion)

            round_standings.append({
                "name": spec.name,
                "hidden_sizes": list(spec.hidden_sizes),
                "params": pol.parameter_count(),
                "epochs_done": epochs_done,
                "bc_loss": None if last_loss is None else round(last_loss, 5),
                "canonical_completion": can_st["completion_rate"],
                "val_completion": val_st["completion_rate"],
                "val_falls": val_st["fall_count"],
                "val_penalized_time_s": val_st["mean_penalized_time_s"],
                "val_effective_time_s": val_st["mean_effective_time_s"],
                "val_wall_bonus_s": val_st["mean_wall_bonus_s"],
                "val_ground_penalty_s": val_st["mean_ground_penalty_s"],
                "val_ground_walk_ratio": val_st["mean_ground_walk_ratio"],
                "val_mean_speed_xy": val_st["mean_speed_xy"],
                "val_mean_wall_disp_hu": val_st["mean_wall_total_disp_hu"],
                "val_wall_max_disp_hu": val_st["wall_max_disp_hu"],
                "_rank_key": rk,
                "_idx": idx,
            })

        if not round_standings:
            break

        # Commit staged champion trajectory upgrades synchronously at end of round
        for rname, upg in pending_upgrades.items():
            champion_pool[rname].update(upg)
            round_upgrades += 1
            total_champion_upgrades += 1

        round_standings.sort(key=lambda x: x["_rank_key"], reverse=True)
        leader_idx = round_standings[0]["_idx"]
        eliminated_name = None

        # Elimination & elite mutation (replace bottom-ranked same-shape or weakest challenger)
        if r < budget.rounds and len(round_standings) >= 2:
            bottom_idx = round_standings[-1]["_idx"]
            eliminated_name = roster[bottom_idx][0].name
            leader_pol = roster[leader_idx][1]
            bot_spec = roster[bottom_idx][0]
            if bot_spec.hidden_sizes == leader_pol.hidden_sizes:
                mutated = _clone_policy(
                    leader_pol, noise_std=0.015, rng=np.random.default_rng(budget.seed + r * 997)
                )
                roster[bottom_idx] = (bot_spec, mutated)

        clean_standings = [
            {k: v for k, v in row.items() if not k.startswith("_")}
            for row in round_standings
        ]
        round_logs.append({
            "round": r,
            "champion_pool_upgrades": round_upgrades,
            "eliminated_and_mutated": eliminated_name,
            "standings": clean_standings,
        })

    pool_sources = {}
    for rec in champion_pool.values():
        pool_sources[rec["source"]] = pool_sources.get(rec["source"], 0) + 1

    return {
        "champion_checkpoint": str(out_champion),
        "champion_sha256": _file_sha256(out_champion),
        "champion_winner": best_global_name,
        "physics_sha256": _file_sha256(MOTION_CONFIG),
        "waypoints_per_route": budget.waypoints_per_route,
        "train_long_routes": len(train_ac),
        "val_long_routes": len(val_ac),
        "total_champion_trajectory_upgrades": total_champion_upgrades,
        "champion_pool_sources": pool_sources,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "rounds": round_logs,
    }


def evaluate_league_champion(
    champion_path: Path,
    city_root: Path,
    *,
    compare_v2_path: Path | None = None,
    seed: int = 20270301,
    waypoints_per_route: int = 4,
    val_routes: int = 8,
    blind_routes: int = 10,
    time_limit_s: float = 30.0,
) -> dict:
    """Standalone final championship evaluation on strictly held-out Blind East 4-waypoint routes."""
    ckpt = Path(champion_path)
    champ = FactorizedMLPPolicy.load_npz(ckpt)
    if not _policy_is_finite(champ):
        raise ValueError("loaded champion checkpoint contains non-finite weights")

    geo = Geometry(Path(city_root))
    val_ac = mine_reachable_sector_routes(
        geo, sector_name="val_long", x_min=VAL_SECTOR[0], x_max=VAL_SECTOR[1],
        target_count=val_routes, waypoints_per_route=waypoints_per_route,
        seed=seed + 202, max_attempts=260, time_limit=time_limit_s,
    )
    blind_ac = mine_reachable_sector_routes(
        geo, sector_name="blind_east_long", x_min=BLIND_SECTOR[0], x_max=BLIND_SECTOR[1],
        target_count=blind_routes, waypoints_per_route=waypoints_per_route,
        seed=seed + 303, max_attempts=260, time_limit=time_limit_s,
    )
    canonical = [
        (cname, make_course(cname, seed=sd), sd) for cname, sd in CANONICAL_BASIC_COURSES
    ]

    # Compute raw & wall-priority effective time for scripted baseline on blind East long routes
    scripted_blind_times = []
    scripted_blind_eff = []
    scripted_blind_gwalk = []
    scripted_blind_wdisp = []
    for _, b, sd in blind_ac:
        ep, _, _, _ = rollout_episode(
            b, lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd, max_decisions=int(time_limit_s * 20) + 10,
        )
        scripted_blind_times.append(float(ep["elapsed_s"]) if ep["completed"] else float(time_limit_s))
        wt = compute_wall_priority_time(ep, time_limit=float(time_limit_s))
        scripted_blind_eff.append(wt["effective_time_s"])
        scripted_blind_gwalk.append(float(ep["ground_walk_ratio"]))
        scripted_blind_wdisp.append(float(ep["wall_total_disp_hu"]))

    champ_blind_summary = _summarize_penalized_time(blind_ac, champ)
    report = {
        "champion_checkpoint": str(ckpt),
        "champion_sha256": _file_sha256(ckpt),
        "physics_sha256": _file_sha256(MOTION_CONFIG),
        "waypoints_per_route": waypoints_per_route,
        "model_summary": {
            "obs_dim": champ.obs_dim,
            "action_nvec": list(champ.action_nvec),
            "hidden_sizes": list(champ.hidden_sizes),
            "parameter_count": champ.parameter_count(),
            "allow_tactical": False,
        },
        "blind_east_long_4wp": {
            "champion_with_penalized_time": champ_blind_summary,
            "scripted_mean_penalized_time_s": round(float(np.mean(scripted_blind_times)), 3) if scripted_blind_times else 0.0,
            "scripted_mean_effective_time_s": round(float(np.mean(scripted_blind_eff)), 3) if scripted_blind_eff else 0.0,
            "scripted_mean_ground_walk_ratio": round(float(np.mean(scripted_blind_gwalk)), 4) if scripted_blind_gwalk else 0.0,
            "scripted_mean_wall_total_disp_hu": round(float(np.mean(scripted_blind_wdisp)), 2) if scripted_blind_wdisp else 0.0,
            **evaluate_suite_paired(champ, blind_ac, include_scripted=True),
        },
        "val_mid_long_4wp": evaluate_suite_paired(champ, val_ac, include_scripted=True),
        "synthetic_canonical_4": evaluate_suite_paired(champ, canonical, include_scripted=True),
        "synthetic_unseen_blind_3": evaluate_suite_paired(champ, _build_unseen_bundles(), include_scripted=True),
    }

    if compare_v2_path is not None:
        v2 = FactorizedMLPPolicy.load_npz(Path(compare_v2_path))
        if not _policy_is_finite(v2):
            raise ValueError("compare_v2 checkpoint contains non-finite weights")
        report["v2_baseline_comparison"] = {
            "checkpoint": str(compare_v2_path),
            "blind_east_long_4wp": _summarize_penalized_time(blind_ac, v2),
            "val_mid_long_4wp": _summarize_penalized_time(val_ac, v2),
        }
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Milestone 3 Angel City 4-waypoint multi-model league")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("league", help="Run bounded 4-model competitive league")
    p_run.add_argument("--city", type=Path, required=True)
    p_run.add_argument("--init", type=Path, default=Path("models/pilot_basic_v2.npz"))
    p_run.add_argument("--out", type=Path, default=Path("models/pilot_long_champion_v1.npz"))
    p_run.add_argument("--rounds", type=int, default=3)
    p_run.add_argument("--seed", type=int, default=20270301)
    p_run.add_argument("--max-wall-seconds", type=float, default=420.0)
    p_run.add_argument("--out-json", type=Path, default=None)

    p_ev = sub.add_parser("eval", help="Standalone Blind East 4-waypoint championship eval")
    p_ev.add_argument("--city", type=Path, required=True)
    p_ev.add_argument("--checkpoint", type=Path, required=True)
    p_ev.add_argument("--compare-v2", type=Path, default=None)
    p_ev.add_argument("--seed", type=int, default=20270301)
    p_ev.add_argument("--out-json", type=Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "league":
        budget = LeagueBudget(seed=args.seed, rounds=args.rounds, max_wall_seconds=args.max_wall_seconds)
        res = run_angel_city_league(args.city, args.out, init_checkpoint=args.init, budget=budget)
        txt = json.dumps(res, indent=2, ensure_ascii=False)
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(txt + "\n", encoding="utf-8")
        print(txt)
        return 0

    rep = evaluate_league_champion(
        args.checkpoint, args.city, compare_v2_path=args.compare_v2, seed=args.seed
    )
    txt = json.dumps(rep, indent=2, ensure_ascii=False)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(txt + "\n", encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
