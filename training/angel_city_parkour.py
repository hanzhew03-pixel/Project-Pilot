"""Milestone 2: Real Angel City (mp_angel_city) spatially-split reachable parkour trainer & verifier.

Extends Milestone 1 (`basic_pilot_v1`) onto real unpacked Titanfall 2
`mp_angel_city` collision geometry (`calibrated` layer) with strict spatial
sector isolation so blind evaluation tests genuinely unseen city blocks:
- Train sector: X < 600 HU
- Val sector:   600 <= X < 1600 HU
- Blind sector: X >= 1600 HU (never touched during mining, training, or selection)

Strictly preserves D-016 bounded budgets, finite checks, anti-forgetting checks
on canonical/unseen synthetic courses, and separation from GatedExperimentRunner.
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
from .routes import CourseBundle, Geometry, RouteSpec, Waypoint, make_course
from .spaces import ActionCodec
from .spawn import ground_marker


TRAIN_SECTOR = (-1e9, 600.0)
VAL_SECTOR = (600.0, 1600.0)
BLIND_SECTOR = (1600.0, 1e9)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ground_sector_markers(geo, *, x_min: float, x_max: float, min_sep_xy: float = 120.0,
                          min_sep_z: float = 64.0) -> list[tuple[float, float, float]]:
    """Ground and deduplicate map markers strictly within [x_min, x_max) on calibrated layer."""
    dummy = RouteSpec("ground_probe", (0.0, 0.0, 0.0), 0.0, (Waypoint("w0", (300.0, 0.0, 0.0)),))
    env0 = PilotArenaEnv(CourseBundle(geo, dummy, clip_mode=None), config_path=MOTION_CONFIG)
    arena = env0.arena

    uniq: list[tuple[float, float, float]] = []
    for sp in getattr(geo, "spawns", ()):
        o = sp.get("origin_hu")
        if o is None or len(o) != 3:
            continue
        # ground_marker is vertical-only; filter X before grounding so blind markers are never touched.
        if not (x_min <= float(o[0]) < x_max):
            continue
        p = tuple(float(x) for x in ground_marker(arena, o))
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= min_sep_xy or abs(p[2] - q[2]) >= min_sep_z for q in uniq):
            uniq.append(p)
    return uniq


def mine_reachable_sector_routes(
    geo,
    *,
    sector_name: str,
    x_min: float,
    x_max: float,
    target_count: int = 12,
    waypoints_per_route: int = 2,
    seed: int = 20270201,
    max_attempts: int = 160,
    time_limit: float = 18.0,
) -> list[tuple[str, CourseBundle, int]]:
    """Deterministically mine basic-movement-reachable routes strictly inside [x_min, x_max).

    Uses ONLY the scripted baseline for reachability filtering (never inspects any
    learned neural policy), ensuring zero policy-selection bias on blind sectors.
    """
    if waypoints_per_route < 2:
        raise ValueError("waypoints_per_route must be >= 2")
    pts = ground_sector_markers(geo, x_min=x_min, x_max=x_max)
    if len(pts) < waypoints_per_route + 1:
        raise ValueError(f"sector {sector_name!r} has only {len(pts)} grounded markers")

    rng = np.random.default_rng(int(seed))
    fall_z = float(geo.bounds[0][2]) - 120.0
    found: list[tuple[str, CourseBundle, int]] = []
    seen_sig = set()

    for attempt in range(max_attempts):
        if len(found) >= target_count:
            break
        p0 = pts[int(rng.integers(0, len(pts)))]
        chain = [p0]
        ok_chain = True
        for _ in range(waypoints_per_route):
            prev = chain[-1]
            nbrs = [
                q for q in pts
                if 260.0 <= math.hypot(q[0] - prev[0], q[1] - prev[1]) <= 780.0
                and -140.0 <= (q[2] - prev[2]) <= 56.0
                and all(math.hypot(q[0] - c[0], q[1] - c[1]) >= 200.0 for c in chain)
            ]
            if not nbrs:
                ok_chain = False
                break
            chain.append(nbrs[int(rng.integers(0, len(nbrs)))])
        if not ok_chain:
            continue
        sig = tuple((round(c[0]), round(c[1]), round(c[2])) for c in chain)
        if sig in seen_sig:
            continue
        seen_sig.add(sig)

        yaw0 = math.degrees(math.atan2(chain[1][1] - chain[0][1], chain[1][0] - chain[0][0]))
        wps = tuple(
            Waypoint(f"wp{k}", chain[k], radius_xy=64.0, radius_z=72.0)
            for k in range(1, len(chain))
        )
        route = RouteSpec(
            name=f"ac_{sector_name}_{len(found):02d}",
            spawn=chain[0],
            spawn_yaw=yaw0,
            waypoints=wps,
            time_limit=time_limit,
            fall_z=fall_z,
        )
        bundle = CourseBundle(geo, route, clip_mode=None)
        ep, _, _, _ = rollout_episode(
            bundle,
            lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=attempt,
            max_decisions=int(time_limit * 20) + 10,
        )
        if ep["completed"] and not ep["fell"]:
            found.append((f"angel_city/{sector_name}", bundle, attempt))
    return found


@dataclass(frozen=True)
class AngelCityTrainBudget:
    """D-016 bounded budget for Milestone 2 real Angel City fine-tuning."""

    seed: int = 20270201
    train_routes_2wp: int = 24
    train_routes_3wp: int = 12
    val_routes: int = 10
    blind_routes: int = 12
    initial_epochs: int = 18
    dagger_rounds: int = 2
    dagger_epochs: int = 12
    batch_size: int = 64
    learning_rate: float = 1.2e-3
    max_samples: int = 36000
    max_wall_seconds: float = 240.0

    def __post_init__(self):
        if not math.isfinite(self.max_wall_seconds) or self.max_wall_seconds <= 0:
            raise ValueError("max_wall_seconds must be positive finite")
        if not math.isfinite(self.learning_rate) or self.learning_rate <= 0:
            raise ValueError("learning_rate must be positive finite")
        if self.max_samples < 1 or self.batch_size < 1:
            raise ValueError("max_samples and batch_size must be >= 1")


def train_angel_city_pilot_v2(
    city_root: Path,
    out_checkpoint: Path,
    *,
    init_checkpoint: Path | None = None,
    budget: AngelCityTrainBudget = AngelCityTrainBudget(),
) -> dict:
    """Fine-tune or train Milestone 2 basic pilot on spatially-isolated real Angel City routes."""
    t_start = time.perf_counter()
    geo = Geometry(Path(city_root))

    train_ac = (
        mine_reachable_sector_routes(
            geo, sector_name="train_2wp", x_min=TRAIN_SECTOR[0], x_max=TRAIN_SECTOR[1],
            target_count=budget.train_routes_2wp, waypoints_per_route=2, seed=budget.seed,
        )
        + mine_reachable_sector_routes(
            geo, sector_name="train_3wp", x_min=TRAIN_SECTOR[0], x_max=TRAIN_SECTOR[1],
            target_count=budget.train_routes_3wp, waypoints_per_route=3, seed=budget.seed + 101,
            time_limit=24.0,
        )
    )
    val_ac = mine_reachable_sector_routes(
        geo, sector_name="val", x_min=VAL_SECTOR[0], x_max=VAL_SECTOR[1],
        target_count=budget.val_routes, waypoints_per_route=2, seed=budget.seed + 202,
    )
    canonical = [
        (f"canonical/{cname}", make_course(cname, seed=sd), sd)
        for cname, sd in CANONICAL_BASIC_COURSES
    ]

    if not train_ac or not val_ac:
        raise RuntimeError(f"Insufficient reachable Angel City routes: train={len(train_ac)}, val={len(val_ac)}")

    codec = ActionCodec(allow_tactical=False)
    obs_list, act_list = [], []

    def _append_rebalanced(d_obs, d_acts, weight=1):
        for o, a in zip(d_obs, d_acts):
            reps = weight * (4 if int(a[3]) == 1 else (2 if int(a[4]) == 1 else 1))
            for _ in range(reps):
                obs_list.append(o)
                act_list.append(a)

    # Collect canonical anti-forgetting replay FIRST so max_samples cap can never drop core skills.
    for _, bundle, sd in canonical:
        ep, _, d_obs, d_acts = rollout_episode(
            bundle, lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd, max_decisions=500, record_expert_for_dagger=True,
        )
        if ep["completed"]:
            _append_rebalanced(d_obs, d_acts, weight=3)

    # Collect real Angel City train-sector expert demos
    for _, bundle, sd in train_ac:
        ep, _, d_obs, d_acts = rollout_episode(
            bundle, lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd, max_decisions=500, record_expert_for_dagger=True,
        )
        if ep["completed"]:
            _append_rebalanced(d_obs, d_acts, weight=1)

    obs_arr = np.asarray(obs_list[:budget.max_samples], dtype=np.float32)
    act_arr = np.asarray(act_list[:budget.max_samples], dtype=np.int64)

    if init_checkpoint is not None:
        policy = FactorizedMLPPolicy.load_npz(Path(init_checkpoint))
        if not _policy_is_finite(policy):
            raise ValueError("init_checkpoint contains non-finite weights")
    else:
        policy = FactorizedMLPPolicy(
            int(obs_arr.shape[1]), codec.space.nvec, hidden_sizes=(128, 128), seed=budget.seed
        )

    out_checkpoint = Path(out_checkpoint)
    out_checkpoint.parent.mkdir(parents=True, exist_ok=True)

    def _eval_selection_key():
        v_ac = evaluate_suite_paired(policy, val_ac, include_scripted=False)["policy"]["overall"]
        v_can = evaluate_suite_paired(policy, canonical, include_scripted=False)["policy"]["overall"]
        key = (
            v_can["completion_rate"],
            v_ac["completion_rate"],
            -v_ac["fall_count"],
            v_ac["mean_speed_xy"],
        )
        return key, v_ac, v_can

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
            frac = ep_i / max(1, n_epochs - 1)
            updater.optimizer.lr = lr * (0.15 + 0.85 * 0.5 * (1.0 + math.cos(math.pi * frac)))
            last_m = updater.train_epoch(obs_arr, act_arr)
            if not math.isfinite(last_m["bc_loss"]) or not _policy_is_finite(policy):
                raise RuntimeError("D-016 stop: non-finite loss or weights during Angel City training")
        return last_m, "ok"

    history = []
    best_key = None
    best_round = -1
    if init_checkpoint is not None:
        best_key, v_ac_init, v_can_init = _eval_selection_key()
        policy.save_npz(out_checkpoint)
        history.append({
            "round": -1,
            "dataset_size": int(obs_arr.shape[0]),
            "bc_loss": None,
            "val_ac_completion": v_ac_init["completion_rate"],
            "canonical_completion": v_can_init["completion_rate"],
            "status": "warmstart_baseline",
        })

    m0, status = _run_epochs(budget.initial_epochs, budget.learning_rate, 0)
    key0, v_ac0, v_can0 = _eval_selection_key()
    if (best_key is None or key0 >= best_key) and _policy_is_finite(policy):
        best_key = key0
        best_round = 0
        policy.save_npz(out_checkpoint)
    history.append({
        "round": 0,
        "dataset_size": int(obs_arr.shape[0]),
        "bc_loss": round(float(m0["bc_loss"]), 5) if m0 else None,
        "val_ac_completion": v_ac0["completion_rate"],
        "canonical_completion": v_can0["completion_rate"],
        "status": status,
    })

    for r in range(1, budget.dagger_rounds + 1):
        if time.perf_counter() - t_start > budget.max_wall_seconds:
            break
        new_obs, new_acts = [], []
        for _, bundle, sd in (*train_ac, *canonical):
            ep, _, d_obs, d_acts = rollout_episode(
                bundle, lambda o, p=policy: p.act(o, deterministic=True)[0],
                seed=sd + r * 19, max_decisions=500, record_expert_for_dagger=True,
            )
            if not ep["completed"]:
                for o, a in zip(d_obs, d_acts):
                    reps = 3 if int(a[3]) == 1 else 1
                    for _ in range(reps):
                        new_obs.append(o)
                        new_acts.append(a)
            else:
                for idx_s, (o, a) in enumerate(zip(d_obs, d_acts)):
                    if int(a[3]) == 1 or idx_s % 4 == 0:
                        new_obs.append(o)
                        new_acts.append(a)
        if new_obs and obs_arr.shape[0] < budget.max_samples:
            room = budget.max_samples - obs_arr.shape[0]
            obs_arr = np.concatenate([obs_arr, np.asarray(new_obs[:room], dtype=np.float32)], axis=0)
            act_arr = np.concatenate([act_arr, np.asarray(new_acts[:room], dtype=np.int64)], axis=0)

        mr, status = _run_epochs(budget.dagger_epochs, budget.learning_rate * (0.65 ** r), r)
        key_r, v_acr, v_canr = _eval_selection_key()
        if key_r >= best_key and _policy_is_finite(policy):
            best_key = key_r
            best_round = r
            policy.save_npz(out_checkpoint)
        history.append({
            "round": r,
            "dataset_size": int(obs_arr.shape[0]),
            "bc_loss": round(float(mr["bc_loss"]), 5) if mr else None,
            "val_ac_completion": v_acr["completion_rate"],
            "canonical_completion": v_canr["completion_rate"],
            "status": status,
        })

    return {
        "checkpoint": str(out_checkpoint),
        "checkpoint_sha256": _file_sha256(out_checkpoint),
        "physics_sha256": _file_sha256(MOTION_CONFIG),
        "warmstarted_from": None if init_checkpoint is None else str(init_checkpoint),
        "train_ac_routes": len(train_ac),
        "val_ac_routes": len(val_ac),
        "parameter_count": policy.parameter_count(),
        "best_round": best_round,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "history": history,
    }


def evaluate_angel_city_checkpoint(
    checkpoint_path: Path,
    city_root: Path,
    *,
    compare_v1_path: Path | None = None,
    seed: int = 20270201,
    val_routes: int = 10,
    blind_routes: int = 12,
) -> dict:
    """Standalone closed-loop evaluation on spatially-isolated real Angel City sectors + synthetic anti-forgetting."""
    ckpt = Path(checkpoint_path)
    policy = FactorizedMLPPolicy.load_npz(ckpt)
    if not _policy_is_finite(policy):
        raise ValueError("loaded checkpoint contains non-finite weights")

    geo = Geometry(Path(city_root))
    val_ac = mine_reachable_sector_routes(
        geo, sector_name="val", x_min=VAL_SECTOR[0], x_max=VAL_SECTOR[1],
        target_count=val_routes, waypoints_per_route=2, seed=seed + 202,
    )
    blind_ac = mine_reachable_sector_routes(
        geo, sector_name="blind_east", x_min=BLIND_SECTOR[0], x_max=BLIND_SECTOR[1],
        target_count=blind_routes, waypoints_per_route=2, seed=seed + 303,
    )
    canonical = [
        (cname, make_course(cname, seed=sd), sd) for cname, sd in CANONICAL_BASIC_COURSES
    ]

    report = {
        "checkpoint": str(ckpt),
        "checkpoint_sha256": _file_sha256(ckpt),
        "physics_sha256": _file_sha256(MOTION_CONFIG),
        "spatial_sectors": {
            "train_x_lt": TRAIN_SECTOR[1],
            "val_x_range": list(VAL_SECTOR),
            "blind_x_ge": BLIND_SECTOR[0],
        },
        "model_summary": {
            "obs_dim": policy.obs_dim,
            "action_nvec": list(policy.action_nvec),
            "hidden_sizes": list(policy.hidden_sizes),
            "parameter_count": policy.parameter_count(),
            "allow_tactical": False,
        },
        "angel_city_blind_east": evaluate_suite_paired(policy, blind_ac, include_scripted=True),
        "angel_city_val_mid": evaluate_suite_paired(policy, val_ac, include_scripted=True),
        "synthetic_canonical_4": evaluate_suite_paired(policy, canonical, include_scripted=True),
        "synthetic_unseen_blind_3": evaluate_suite_paired(policy, _build_unseen_bundles(), include_scripted=True),
    }

    if compare_v1_path is not None:
        v1 = FactorizedMLPPolicy.load_npz(Path(compare_v1_path))
        if not _policy_is_finite(v1):
            raise ValueError("compare_v1 checkpoint contains non-finite weights")
        report["v1_zero_shot_comparison"] = {
            "checkpoint": str(compare_v1_path),
            "angel_city_blind_east": evaluate_suite_paired(v1, blind_ac, include_scripted=False)["policy"]["overall"],
            "angel_city_val_mid": evaluate_suite_paired(v1, val_ac, include_scripted=False)["policy"]["overall"],
        }
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Milestone 2 real Angel City parkour trainer & verifier")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_tr = sub.add_parser("train", help="Train Milestone 2 real Angel City basic pilot")
    p_tr.add_argument("--city", type=Path, required=True)
    p_tr.add_argument("--out", type=Path, default=Path("models/pilot_basic_v2.npz"))
    p_tr.add_argument("--init", type=Path, default=None)
    p_tr.add_argument("--seed", type=int, default=20270201)
    p_tr.add_argument("--max-wall-seconds", type=float, default=240.0)

    p_ev = sub.add_parser("eval", help="Standalone closed-loop eval on spatially-isolated real Angel City")
    p_ev.add_argument("--city", type=Path, required=True)
    p_ev.add_argument("--checkpoint", type=Path, required=True)
    p_ev.add_argument("--compare-v1", type=Path, default=None)
    p_ev.add_argument("--seed", type=int, default=20270201)
    p_ev.add_argument("--out-json", type=Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "train":
        budget = AngelCityTrainBudget(seed=args.seed, max_wall_seconds=args.max_wall_seconds)
        res = train_angel_city_pilot_v2(args.city, args.out, init_checkpoint=args.init, budget=budget)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    rep = evaluate_angel_city_checkpoint(
        args.checkpoint, args.city, compare_v1_path=args.compare_v1, seed=args.seed
    )
    txt = json.dumps(rep, indent=2, ensure_ascii=False)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(txt + "\n", encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
