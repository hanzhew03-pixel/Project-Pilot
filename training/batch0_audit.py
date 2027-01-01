"""Batch 0 diagnostic replay and wall-contact metric audit (no training).

Reads the frozen 192x192 long/wall East league checkpoints, replays the ten old
East 4-waypoint league routes, compares legacy decision-point wall statistics
from ``rollout_episode`` against same-trajectory 60 Hz physics-step contact
observations, and freezes East #3/#9 as regression routes with a new disjoint
unseen East blind set. It never trains, edits rewards/hyperparameters, alters
the frozen physics file, or touches the formal motion gate.

Run:
  python -B -m training.batch0_audit --city-root D:\\steam\\angel_city_rl\\extracted \
      --models-dir models --out-json logs/batch0_audit.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

from .angel_city_parkour import BLIND_SECTOR, mine_reachable_sector_routes
from .basic_pilot_v1 import rollout_episode
from .env import MOTION_CONFIG, PilotArenaEnv
from .policy import FactorizedMLPPolicy
from .routes import Geometry
from .spaces import PilotAction

PHYSICS_SHA256 = "21e1b975da9a0a20d17305899bf450a18cad486ada5d64331a5d4b87a1f4d49d"
MODEL_SPECS = {
    "pilot_long_champion_v1.npz": {
        "sha256": "1333d0511b577f7756a82bcaf155dbc75243840c61928d6396df75410e591413",
        "role": "main_long_champion",
        "expected_hidden": (192, 192),
        "expected_params": 51286,
    },
    "pilot_wall_champion_v1.npz": {
        "sha256": "6693ddef2dab416affb681aeb93fa1eb4ce4946c0b506f710b65edec8949b8ae",
        "role": "wall_run_champion",
        "expected_hidden": (192, 192),
        "expected_params": 51286,
    },
}
LEAGUE_BASE_SEED = 20270301
EAST_LEAGUE_SEED = LEAGUE_BASE_SEED + 303  # 20270604, matches angel_city_league
EAST_ROUTE_COUNT = 10
EAST_WAYPOINTS = 4
EAST_TIME_LIMIT = 30.0
EAST_MAX_ATTEMPTS = 260
EAST_SECTOR = "blind_east_long"
EAST_MAX_DECISIONS = int(EAST_TIME_LIMIT * 20) + 10
REGRESSION_ROUTE_NUMBERS_1BASED = (3, 9)
REGRESSION_SLOTS_0BASED = tuple(n - 1 for n in REGRESSION_ROUTE_NUMBERS_1BASED)
FRESH_BLIND_SEED = 20280101
FRESH_BLIND_SECTOR = "blind_east_holdout_v2"
FRESH_BLIND_MAX_ATTEMPTS = 260
MANIFEST_PATH = Path(__file__).with_name("batch0_split_manifest.json")
SPEED_LOW_DIAGNOSTIC = 50.0
SAME_WALL_DOT = 0.95


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(Path(path).read_bytes())


def _same_wall(a, b, threshold: float = SAME_WALL_DOT) -> bool:
    if a is None or b is None:
        return False
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    na = math.hypot(ax, ay)
    nb = math.hypot(bx, by)
    if na < 1e-9 or nb < 1e-9:
        return False
    return (ax * bx + ay * by) / (na * nb) >= threshold


def _vec(v):
    if v is None:
        return None
    return [round(float(x), 6) for x in np.asarray(v).tolist()]


def route_spec_dict(route) -> dict:
    return {
        "name": route.name,
        "spawn": [float(x) for x in route.spawn],
        "spawn_yaw": float(route.spawn_yaw),
        "time_limit": float(route.time_limit),
        "fall_z": float(route.fall_z),
        "min_wallruns": int(route.min_wallruns),
        "waypoints": [
            {
                "name": w.name,
                "pos": [float(x) for x in w.pos],
                "radius_xy": float(w.radius_xy),
                "radius_z": float(w.radius_z),
                "require_ground": bool(w.require_ground),
            }
            for w in route.waypoints
        ],
    }


def route_spec_sha256(route) -> str:
    raw = json.dumps(route_spec_dict(route), sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(raw)


def route_signature(route) -> tuple:
    return (
        tuple(round(float(x), 3) for x in route.spawn),
        round(float(route.spawn_yaw), 3),
        tuple(tuple(round(float(x), 3) for x in w.pos) for w in route.waypoints),
    )


def mine_league_east_routes(geo, *, seed: int = EAST_LEAGUE_SEED,
                            sector_name: str = EAST_SECTOR,
                            target_count: int = EAST_ROUTE_COUNT,
                            waypoints_per_route: int = EAST_WAYPOINTS,
                            time_limit: float = EAST_TIME_LIMIT,
                            max_attempts: int = EAST_MAX_ATTEMPTS):
    return mine_reachable_sector_routes(
        geo,
        sector_name=sector_name,
        x_min=BLIND_SECTOR[0],
        x_max=BLIND_SECTOR[1],
        target_count=target_count,
        waypoints_per_route=waypoints_per_route,
        seed=seed,
        max_attempts=max_attempts,
        time_limit=time_limit,
    )


def build_split_manifest(geo):
    """Deterministically rebuild the old East split and the fresh blind split."""
    old = mine_league_east_routes(geo)
    if len(old) != EAST_ROUTE_COUNT:
        raise RuntimeError(f"expected {EAST_ROUTE_COUNT} old East routes, got {len(old)}")
    fresh = mine_league_east_routes(
        geo,
        seed=FRESH_BLIND_SEED,
        sector_name=FRESH_BLIND_SECTOR,
        max_attempts=FRESH_BLIND_MAX_ATTEMPTS,
    )
    if len(fresh) != EAST_ROUTE_COUNT:
        raise RuntimeError(f"expected {EAST_ROUTE_COUNT} fresh East routes, got {len(fresh)}")
    old_sigs = {route_signature(b.route) for _, b, _ in old}
    fresh_sigs = {route_signature(b.route) for _, b, _ in fresh}
    if len(old_sigs) != len(old) or len(fresh_sigs) != len(fresh):
        raise RuntimeError("duplicate route signature inside split")
    if old_sigs & fresh_sigs:
        raise RuntimeError("fresh blind routes overlap retired East routes")
    manifest = {
        "version": 1,
        "physics_sha256": _sha256_file(MOTION_CONFIG),
        "old_east_league": {
            "sector": EAST_SECTOR,
            "seed": EAST_LEAGUE_SEED,
            "waypoints_per_route": EAST_WAYPOINTS,
            "time_limit_s": EAST_TIME_LIMIT,
            "count": len(old),
            "regression_route_numbers_1based": list(REGRESSION_ROUTE_NUMBERS_1BASED),
            "routes": [
                {
                    "slot_1based": i + 1,
                    "name": b.route.name,
                    "role": "regression" if i in REGRESSION_SLOTS_0BASED else "retired_old_blind",
                    "spec_sha256": route_spec_sha256(b.route),
                    "spec": route_spec_dict(b.route),
                }
                for i, (_, b, _) in enumerate(old)
            ],
        },
        "fresh_blind": {
            "sector": FRESH_BLIND_SECTOR,
            "seed": FRESH_BLIND_SEED,
            "waypoints_per_route": EAST_WAYPOINTS,
            "time_limit_s": EAST_TIME_LIMIT,
            "count": len(fresh),
            "routes": [
                {
                    "slot_1based": i + 1,
                    "name": b.route.name,
                    "role": "fresh_unseen_blind",
                    "spec_sha256": route_spec_sha256(b.route),
                    "spec": route_spec_dict(b.route),
                }
                for i, (_, b, _) in enumerate(fresh)
            ],
        },
    }
    return manifest, old, fresh


def route_spec_sha256_from_dict(spec: dict) -> str:
    raw = json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(raw)


def route_spec_signature_from_dict(spec: dict) -> tuple:
    return (
        tuple(round(float(x), 3) for x in spec["spawn"]),
        round(float(spec["spawn_yaw"]), 3),
        tuple(tuple(round(float(x), 3) for x in w["pos"]) for w in spec["waypoints"]),
    )


def validate_split_manifest_data(manifest: dict) -> None:
    """Structural/hash/disjointness validation without needing city geometry."""
    if not isinstance(manifest, dict):
        raise ValueError("split manifest must be a JSON object")
    if manifest.get("version") != 1:
        raise ValueError("unsupported split manifest version")
    if manifest.get("physics_sha256") != _sha256_file(MOTION_CONFIG):
        raise ValueError("split manifest physics SHA256 mismatch")
    old = manifest.get("old_east_league")
    fresh = manifest.get("fresh_blind")
    if not isinstance(old, dict) or not isinstance(fresh, dict):
        raise ValueError("split manifest missing old_east_league or fresh_blind")
    if old.get("seed") != EAST_LEAGUE_SEED or fresh.get("seed") != FRESH_BLIND_SEED:
        raise ValueError("split manifest seed mismatch")
    if old["seed"] == fresh["seed"]:
        raise ValueError("fresh blind seed reuses old seed")
    if old.get("sector") != EAST_SECTOR or fresh.get("sector") != FRESH_BLIND_SECTOR:
        raise ValueError("split manifest sector mismatch")
    if old.get("waypoints_per_route") != EAST_WAYPOINTS or fresh.get("waypoints_per_route") != EAST_WAYPOINTS:
        raise ValueError("split manifest waypoint count mismatch")
    if old.get("time_limit_s") != EAST_TIME_LIMIT or fresh.get("time_limit_s") != EAST_TIME_LIMIT:
        raise ValueError("split manifest time limit mismatch")
    regression = old.get("regression_route_numbers_1based")
    if regression != list(REGRESSION_ROUTE_NUMBERS_1BASED):
        raise ValueError("regression route numbers mismatch")

    def _check_group(group, expected_sector, expected_role, *, check_roles):
        routes = group.get("routes")
        if not isinstance(routes, list) or len(routes) != group.get("count"):
            raise ValueError(f"{expected_sector}: route count mismatch")
        if len(routes) != EAST_ROUTE_COUNT:
            raise ValueError(f"{expected_sector}: expected {EAST_ROUTE_COUNT} routes")
        spec_hashes, signatures, names = set(), set(), set()
        for i, entry in enumerate(routes, 1):
            if entry.get("slot_1based") != i:
                raise ValueError(f"{expected_sector}: bad slot at {i}")
            spec = entry.get("spec")
            if not isinstance(spec, dict):
                raise ValueError(f"{expected_sector}: missing spec at slot {i}")
            expected_name = f"ac_{expected_sector}_{i - 1:02d}"
            if entry.get("name") != expected_name or spec.get("name") != expected_name:
                raise ValueError(f"{expected_sector}: route name mismatch at slot {i}")
            if len(spec.get("waypoints", [])) != EAST_WAYPOINTS:
                raise ValueError(f"{expected_sector}: waypoint count mismatch at slot {i}")
            if entry.get("spec_sha256") != route_spec_sha256_from_dict(spec):
                raise ValueError(f"{expected_sector}: spec hash mismatch at slot {i}")
            if check_roles:
                expected = "regression" if i in REGRESSION_ROUTE_NUMBERS_1BASED else expected_role
                if entry.get("role") != expected:
                    raise ValueError(f"{expected_sector}: role mismatch at slot {i}")
            elif entry.get("role") != expected_role:
                raise ValueError(f"{expected_sector}: role mismatch at slot {i}")
            sig = route_spec_signature_from_dict(spec)
            if entry["spec_sha256"] in spec_hashes or sig in signatures or expected_name in names:
                raise ValueError(f"{expected_sector}: duplicate route at slot {i}")
            spec_hashes.add(entry["spec_sha256"])
            signatures.add(sig)
            names.add(expected_name)
        return spec_hashes, signatures, names

    old_hashes, old_sigs, old_names = _check_group(
        old, EAST_SECTOR, "retired_old_blind", check_roles=True,
    )
    fresh_hashes, fresh_sigs, fresh_names = _check_group(
        fresh, FRESH_BLIND_SECTOR, "fresh_unseen_blind", check_roles=False,
    )
    if old_hashes & fresh_hashes or old_sigs & fresh_sigs or old_names & fresh_names:
        raise ValueError("fresh blind routes overlap old East routes")


def verify_split_manifest(geo, manifest_path: Path = MANIFEST_PATH):
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing frozen split manifest: {manifest_path}")
    stored = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_split_manifest_data(stored)
    rebuilt, old, fresh = build_split_manifest(geo)
    if stored != rebuilt:
        raise ValueError("frozen split manifest differs from deterministic rebuild")
    return stored, old, fresh


def _summarize_loiter_intervals(decisions):
    intervals = []
    cur = None
    for r in decisions:
        loiter = float(r["info"].get("loiter_s", 0.0))
        if loiter > 0.0:
            if cur is None:
                cur = {
                    "start_decision": r["d"], "start_time_s": r["t"],
                    "start_feet": r["pre"]["feet"],
                    "end_decision": r["d"], "end_time_s": r["t"],
                    "end_feet": r["post"]["feet"],
                    "max_loiter_s": loiter,
                }
            cur["end_decision"] = r["d"]
            cur["end_time_s"] = r["t"]
            cur["end_feet"] = r["post"]["feet"]
            cur["max_loiter_s"] = max(cur["max_loiter_s"], loiter)
        elif cur is not None:
            intervals.append(cur)
            cur = None
    if cur is not None:
        intervals.append(cur)
    return intervals


def _summarize_low_speed(decisions, threshold: float = SPEED_LOW_DIAGNOSTIC):
    intervals = []
    cur = None
    for r in decisions:
        speed = float(r["info"].get("speed_xy", 0.0))
        if speed < threshold:
            if cur is None:
                cur = {
                    "start_decision": r["d"], "start_time_s": r["t"],
                    "start_feet": r["pre"]["feet"],
                    "end_decision": r["d"], "end_time_s": r["t"],
                    "end_feet": r["post"]["feet"],
                    "min_speed_hu_s": speed, "max_speed_hu_s": speed,
                }
            cur["end_decision"] = r["d"]
            cur["end_time_s"] = r["t"]
            cur["end_feet"] = r["post"]["feet"]
            cur["min_speed_hu_s"] = min(cur["min_speed_hu_s"], speed)
            cur["max_speed_hu_s"] = max(cur["max_speed_hu_s"], speed)
        elif cur is not None:
            if cur["end_decision"] - cur["start_decision"] >= 2:
                intervals.append(cur)
            cur = None
    if cur is not None and cur["end_decision"] - cur["start_decision"] >= 2:
        intervals.append(cur)
    return intervals


def trace_rollout(bundle, policy_fn, *, seed: int = 0, decision_ticks: int = 3,
                  max_decisions: int = 600, include_decisions: bool = False) -> dict:
    """Run one episode while observing every outer 60 Hz physics tick.

    This is diagnostic only: it wraps Arena.step to record post-step state and
    otherwise executes the exact same PilotArenaEnv/RouteReferee path as
    rollout_episode.
    """
    env = PilotArenaEnv(
        bundle, config_path=MOTION_CONFIG, decision_ticks=decision_ticks,
        enable_sensors=True, allow_tactical=False,
    )
    codec = env.action_codec
    obs, _ = env.reset(seed=seed)
    dt_dec = float(env.dt_decision)
    dt_tick = 1.0 / float(env.arena.cfg["hz"])
    infer_ms = []
    decisions = []
    all_ticks = []
    cur_ticks = []
    orig_step = env.arena.step

    def wrapped_step(*args, **kwargs):
        bf = env.arena.feet.copy()
        bv = env.arena.vel.copy()
        bw = None if env.arena.wall_normal is None else env.arena.wall_normal.copy()
        ba = float(env.arena.wall_age)
        ret = orig_step(*args, **kwargs)
        aw = None if env.arena.wall_normal is None else env.arena.wall_normal.copy()
        cur_ticks.append({
            "before_feet": _vec(bf), "after_feet": _vec(env.arena.feet),
            "before_vel": _vec(bv), "after_vel": _vec(env.arena.vel),
            "before_wall": _vec(bw), "after_wall": _vec(aw),
            "before_wall_age": round(ba, 6),
            "after_wall_age": round(float(env.arena.wall_age), 6),
            "events": list(env.arena.events),
        })
        return ret

    env.arena.step = wrapped_step
    prev_xy = env.arena.feet[:2].copy()
    total_xy_travel = 0.0
    wall_active = False
    wall_seg_normal = None
    wall_seg_abs = 0.0
    wall_seg_signed = 0.0
    wall_seg_steps = 0
    wall_seg_start_d = None
    wall_segments = []
    dropped_single_step_wall_runs = 0
    kick_count = 0
    ground_walk_s = 0.0
    t_cur = 0.0
    completed = False
    term_reason = "max_decisions"
    metrics = None
    step_speeds = []
    try:
        for di in range(max_decisions):
            if not np.isfinite(obs).all():
                raise ValueError("non-finite observation during trace_rollout")
            pre = {
                "feet": _vec(env.arena.feet),
                "vel": _vec(env.arena.vel),
                "yaw": round(float(env.yaw_deg), 6),
                "grounded": bool(env._grounded),
                "can_stand": bool(env._can_stand),
                "on_wall": env.arena.wall_normal is not None,
                "wall_normal": _vec(env.arena.wall_normal),
                "wall_age": round(float(env.arena.wall_age), 6),
                "slide": bool(env.arena.in_slide),
                "double_available": bool(env.arena.double_available),
                "wp_index": int(env.referee.wp_index),
                "loiter_s": round(float(env.referee.loiter_s), 6),
                "sensor_right_dist": round(float(obs[26]), 4),
                "sensor_right_run": round(float(obs[27]), 4),
                "sensor_left_dist": round(float(obs[38]), 4),
                "sensor_left_run": round(float(obs[39]), 4),
                "sensor_knee_ahead": round(float(obs[40]), 4),
                "sensor_overhead": round(float(obs[41]), 4),
                "sensor_forward_head": round(float(obs[42]), 4),
                "sensor_can_stand": round(float(obs[43]), 4),
                "sensor_ground_under": round(float(obs[44]), 4),
                "sensor_ground_near": round(float(obs[45]), 4),
                "sensor_ground_far": round(float(obs[46]), 4),
            }
            t0 = time.perf_counter()
            policy_out = policy_fn(obs)
            infer_ms.append((time.perf_counter() - t0) * 1000.0)
            if isinstance(policy_out, PilotAction):
                raw_for_step = policy_out
                raw = codec.encode(policy_out)
            else:
                raw = np.asarray(policy_out, dtype=np.int64)
                raw_for_step = raw
            act = codec.decode(raw_for_step)
            cur_ticks.clear()
            obs, reward, term, trunc, info = env.step(raw_for_step)
            t_cur += dt_dec
            cur_xy = env.arena.feet[:2].copy()
            delta_xy = cur_xy - prev_xy
            total_xy_travel += float(np.linalg.norm(delta_xy))
            speed = float(info.get("speed_xy", 0.0))
            step_speeds.append(speed)
            if "kick" in info.get("events", ()):
                kick_count += 1

            if (t_cur > 0.40 and env._grounded and not env.arena.in_slide
                    and env.arena.wall_normal is None):
                ground_walk_s += dt_dec
            wn = env.arena.wall_normal
            if wn is not None:
                wn_xy = np.array([float(wn[0]), float(wn[1])], dtype=float)
                wn_norm = float(np.linalg.norm(wn_xy))
                wn_unit = wn_xy / wn_norm if wn_norm > 1e-9 else None
                same_wall = (
                    wall_active and wall_seg_normal is not None and wn_unit is not None
                    and float(np.dot(wall_seg_normal, wn_unit)) >= SAME_WALL_DOT
                )
                if not same_wall:
                    if wall_active:
                        if wall_seg_steps >= 2:
                            wall_segments.append({
                                "duration_s": max(0.0, (wall_seg_steps - 1) * dt_dec),
                                "abs_disp_hu": wall_seg_abs,
                                "signed_disp_hu": wall_seg_signed,
                                "steps": wall_seg_steps,
                                "start_decision": wall_seg_start_d,
                            })
                        else:
                            dropped_single_step_wall_runs += 1
                    wall_active = True
                    wall_seg_normal = wn_unit
                    wall_seg_abs = 0.0
                    wall_seg_signed = 0.0
                    wall_seg_steps = 1
                    wall_seg_start_d = di
                else:
                    tang = np.array([-wn_unit[1], wn_unit[0]], dtype=float)
                    proj = float(np.dot(delta_xy, tang))
                    wall_seg_abs += abs(proj)
                    wall_seg_signed += proj
                    wall_seg_steps += 1
            elif wall_active:
                if wall_seg_steps >= 2:
                    wall_segments.append({
                        "duration_s": max(0.0, (wall_seg_steps - 1) * dt_dec),
                        "abs_disp_hu": wall_seg_abs,
                        "signed_disp_hu": wall_seg_signed,
                        "steps": wall_seg_steps,
                        "start_decision": wall_seg_start_d,
                    })
                else:
                    dropped_single_step_wall_runs += 1
                wall_active = False
                wall_seg_normal = None
                wall_seg_abs = 0.0
                wall_seg_signed = 0.0
                wall_seg_steps = 0
                wall_seg_start_d = None
            prev_xy = cur_xy

            ticks = list(cur_ticks)
            all_ticks.extend(ticks)
            row = {
                "d": di, "t": round(t_cur, 4),
                "action_raw": [int(x) for x in raw],
                "action": {
                    "forward": act.forward, "right": act.right,
                    "yaw_delta_deg": act.yaw_delta_deg, "jump": act.jump,
                    "crouch": act.crouch, "sprint": act.sprint,
                    "wall_intent": act.wall_intent, "tactical": act.tactical,
                },
                "pre": pre,
                "post": {
                    "feet": _vec(env.arena.feet), "vel": _vec(env.arena.vel),
                    "yaw": round(float(env.yaw_deg), 6),
                    "grounded": bool(env._grounded),
                    "can_stand": bool(env._can_stand),
                    "on_wall": env.arena.wall_normal is not None,
                    "wall_normal": _vec(env.arena.wall_normal),
                    "wall_age": round(float(env.arena.wall_age), 6),
                    "slide": bool(env.arena.in_slide),
                },
                "reward": float(reward), "terminated": bool(term), "truncated": bool(trunc),
                "info": {
                    k: (float(v) if isinstance(v, (float, np.floating)) else v)
                    for k, v in info.items() if k != "metrics"
                },
                "termination_reason": info.get("termination_reason"),
                "ticks": ticks,
            }
            decisions.append(row)
            if term or trunc:
                m = info["metrics"]
                completed = bool(m.completed)
                term_reason = str(m.termination_reason)
                metrics = m
                break
    finally:
        env.arena.step = orig_step

    if wall_active:
        if wall_seg_steps >= 2:
            wall_segments.append({
                "duration_s": max(0.0, (wall_seg_steps - 1) * dt_dec),
                "abs_disp_hu": wall_seg_abs,
                "signed_disp_hu": wall_seg_signed,
                "steps": wall_seg_steps,
                "start_decision": wall_seg_start_d,
            })
        else:
            dropped_single_step_wall_runs += 1

    boundary_normal_switch_steps = sum(
        1 for a, b in zip(decisions, decisions[1:])
        if a["post"]["wall_normal"] is not None
        and b["post"]["wall_normal"] is not None
        and not _same_wall(a["post"]["wall_normal"], b["post"]["wall_normal"])
    )

    # Legacy decision-point wall summary (matches rollout_episode definitions).
    sustained = [s for s in wall_segments if s["steps"] >= 3 and s["abs_disp_hu"] >= 40.0]
    decision_wall = {
        "segments": [
            {
                "duration_s": round(s["duration_s"], 4),
                "abs_disp_hu": round(s["abs_disp_hu"], 4),
                "signed_disp_hu": round(s["signed_disp_hu"], 4),
                "steps": s["steps"],
                "backtracking": bool(s["abs_disp_hu"] > abs(s["signed_disp_hu"]) + 1e-6),
            }
            for s in wall_segments
        ],
        "wall_segments_sustained": len(sustained),
        "wall_segments_hu": [round(s["abs_disp_hu"], 2) for s in sustained],
        "wall_max_duration_s": round(max((s["duration_s"] for s in wall_segments), default=0.0), 3),
        "wall_total_duration_s": round(sum(s["duration_s"] for s in wall_segments), 3),
        "wall_max_disp_hu": round(max((s["abs_disp_hu"] for s in wall_segments), default=0.0), 2),
        "wall_total_disp_hu": round(sum(s["abs_disp_hu"] for s in wall_segments), 2),
        "on_wall_decisions": sum(1 for r in decisions if r["post"]["on_wall"]),
        "total_decisions": len(decisions),
        "appended_segment_count": len(wall_segments),
        "dropped_single_step_wall_runs": dropped_single_step_wall_runs,
        "boundary_normal_switch_steps": boundary_normal_switch_steps,
        "backtracking_segments": sum(1 for s in wall_segments if s["abs_disp_hu"] > abs(s["signed_disp_hu"]) + 1e-6),
        "max_signed_abs_gap_hu": round(max((s["abs_disp_hu"] - abs(s["signed_disp_hu"]) for s in wall_segments), default=0.0), 4),
    }

    # Same-trajectory 60 Hz physics tick wall summary.
    tick_segments = []
    active = False
    seg_start = None
    seg_norm = None
    seg_steps = 0
    seg_abs = 0.0
    seg_net = 0.0
    seg_sign_changes = 0
    last_dir = None
    for ti, tick in enumerate(all_ticks):
        w = tick["after_wall"]
        if w is not None:
            if not active or not _same_wall(seg_norm, w):
                if active and seg_steps >= 1:
                    tick_segments.append({
                        "start_tick": seg_start, "end_tick": ti - 1, "steps": seg_steps,
                        "normal": seg_norm,
                        "abs_tick_disp_hu": seg_abs, "net_tick_disp_hu": seg_net,
                        "sign_changes": seg_sign_changes,
                    })
                active = True
                seg_start = ti
                seg_norm = w
                seg_steps = 1
                seg_abs = 0.0
                seg_net = 0.0
                seg_sign_changes = 0
                last_dir = None
            else:
                bf = np.array(tick["before_feet"], dtype=float)
                af = np.array(tick["after_feet"], dtype=float)
                tang = np.array([-w[1], w[0]], dtype=float)
                nt = float(np.linalg.norm(tang))
                if nt > 1e-9:
                    tang = tang / nt
                    sd = float(np.dot((af - bf)[:2], tang))
                    seg_abs += abs(sd)
                    seg_net += sd
                    if abs(sd) > 0.05:
                        sg = 1 if sd > 0 else -1
                        if last_dir is not None and sg != last_dir:
                            seg_sign_changes += 1
                        last_dir = sg
                seg_steps += 1
        else:
            if active and seg_steps >= 1:
                tick_segments.append({
                    "start_tick": seg_start, "end_tick": ti - 1, "steps": seg_steps,
                    "normal": seg_norm,
                    "abs_tick_disp_hu": seg_abs, "net_tick_disp_hu": seg_net,
                    "sign_changes": seg_sign_changes,
                })
            active = False
            seg_norm = None
            seg_steps = 0
    if active and seg_steps >= 1:
        tick_segments.append({
            "start_tick": seg_start, "end_tick": len(all_ticks) - 1, "steps": seg_steps,
            "normal": seg_norm,
            "abs_tick_disp_hu": seg_abs, "net_tick_disp_hu": seg_net,
            "sign_changes": seg_sign_changes,
        })

    inner_off_wall = []
    inner_off_any_wall_boundary = []
    inner_normal_switch = []
    inner_tap_only = []
    for row in decisions:
        bw = row["pre"]["wall_normal"]
        aw = row["post"]["wall_normal"]
        tick_walls = [t["after_wall"] for t in row["ticks"]]
        if _same_wall(bw, aw):
            for k, w in enumerate(tick_walls, 1):
                if w is None:
                    inner_off_wall.append({
                        "decision": row["d"], "time_s": row["t"], "tick": k,
                        "before": bw, "after": aw, "tick_walls": tick_walls,
                    })
                elif not _same_wall(w, aw):
                    inner_normal_switch.append({
                        "decision": row["d"], "time_s": row["t"], "tick": k,
                        "before": bw, "after": aw, "tick_wall": w,
                    })
        elif bw is not None and aw is not None:
            for k, w in enumerate(tick_walls, 1):
                if w is None:
                    inner_off_any_wall_boundary.append({
                        "decision": row["d"], "time_s": row["t"], "tick": k,
                        "before": bw, "after": aw, "tick_walls": tick_walls,
                    })
        if bw is None and aw is None and any(w is not None for w in tick_walls):
            inner_tap_only.append({
                "decision": row["d"], "time_s": row["t"], "tick_walls": tick_walls,
            })

    on_ticks = sum(1 for t in all_ticks if t["after_wall"] is not None)
    wall_60hz = {
        "tick_count": len(all_ticks),
        "on_wall_ticks": on_ticks,
        "on_wall_fraction": round(on_ticks / max(1, len(all_ticks)), 4),
        "wall_contact_time_est_s": round(on_ticks * dt_tick, 4),
        "segment_count": len(tick_segments),
        "max_steps": max((s["steps"] for s in tick_segments), default=0),
        "max_span_s": round(max((max(0, s["steps"] - 1) * dt_tick for s in tick_segments), default=0.0), 4),
        "max_contact_time_s": round(max((s["steps"] * dt_tick for s in tick_segments), default=0.0), 4),
        "total_span_s": round(sum(max(0, s["steps"] - 1) * dt_tick for s in tick_segments), 4),
        "total_contact_time_s": round(sum(s["steps"] * dt_tick for s in tick_segments), 4),
        "max_abs_disp_hu": round(max((s["abs_tick_disp_hu"] for s in tick_segments), default=0.0), 4),
        "total_abs_disp_hu": round(sum(s["abs_tick_disp_hu"] for s in tick_segments), 4),
        "total_net_disp_hu": round(sum(s["net_tick_disp_hu"] for s in tick_segments), 4),
        "segments_with_sign_changes": sum(1 for s in tick_segments if s["sign_changes"] > 0),
        "total_sign_changes": sum(s["sign_changes"] for s in tick_segments),
        "segments_with_abs_gt_absnet": sum(
            1 for s in tick_segments if s["abs_tick_disp_hu"] > abs(s["net_tick_disp_hu"]) + 1e-4
        ),
        "segments": [
            {
                "start_tick": s["start_tick"], "end_tick": s["end_tick"],
                "steps": s["steps"], "normal": s["normal"],
                "abs_tick_disp_hu": round(s["abs_tick_disp_hu"], 4),
                "net_tick_disp_hu": round(s["net_tick_disp_hu"], 4),
                "sign_changes": s["sign_changes"],
            }
            for s in tick_segments
        ],
        "boundary_pairs_same_normal": sum(
            1 for row in decisions if _same_wall(row["pre"]["wall_normal"], row["post"]["wall_normal"])
        ),
        "boundary_normal_switch_steps": boundary_normal_switch_steps,
        "inner_off_wall_ticks": len(inner_off_wall),
        "inner_off_wall_ticks_any_boundary": len(inner_off_any_wall_boundary),
        "inner_normal_switch_ticks": len(inner_normal_switch),
        "inner_wall_tap_only_decisions": len(inner_tap_only),
        "inner_off_wall_details": inner_off_wall[:20],
        "inner_off_any_wall_boundary_details": inner_off_any_wall_boundary[:20],
        "inner_normal_switch_details": inner_normal_switch[:20],
        "inner_wall_tap_only_details": inner_tap_only[:20],
    }

    wp_events = []
    for row in decisions:
        if row["info"].get("reached_waypoint"):
            wp_events.append({
                "waypoint_index_1based": int(row["info"]["wp_index"]),
                "decision": row["d"], "time_s": row["t"],
                "feet": row["post"]["feet"],
            })
    jumps = []
    for row in decisions:
        a = row["action"]
        if not a["jump"]:
            continue
        pre = row["pre"]
        near_left = pre["sensor_left_run"] > 0.5 and pre["sensor_left_dist"] < 0.55
        near_right = pre["sensor_right_run"] > 0.5 and pre["sensor_right_dist"] < 0.55
        sides = [s for s, flag in (("left", near_left), ("right", near_right)) if flag]
        jumps.append({
            "decision": row["d"], "time_s": row["t"],
            "raw_action": row["action_raw"], "action": a,
            "pre_feet": pre["feet"], "pre_yaw": pre["yaw"],
            "grounded": pre["grounded"], "on_wall": pre["on_wall"],
            "slide": pre["slide"], "can_stand": pre["can_stand"],
            "sensor_right": [pre["sensor_right_dist"], pre["sensor_right_run"]],
            "sensor_left": [pre["sensor_left_dist"], pre["sensor_left_run"]],
            "sensor_overhead": pre["sensor_overhead"],
            "sensor_forward_head": pre["sensor_forward_head"],
            "waypoint_index": pre["wp_index"],
            "near_runnable_wall_sides": sides,
            "wall_seek_candidate": bool(
                pre["grounded"] and not pre["on_wall"]
                and (sides or a["wall_intent"] in ("left", "right"))
            ),
            "post_feet": row["post"]["feet"], "post_on_wall": row["post"]["on_wall"],
            "post_can_stand": row["post"]["can_stand"],
        })

    final_row = decisions[-1]
    wp_index = int(final_row["info"].get("wp_index", len(bundle.route.waypoints)))
    next_wp = bundle.route.waypoints[wp_index] if wp_index < len(bundle.route.waypoints) else None
    fx, fy, fz = final_row["post"]["feet"]
    if next_wp is not None:
        dist_xy = math.hypot(fx - next_wp.pos[0], fy - next_wp.pos[1])
        dist_3d = math.sqrt((fx - next_wp.pos[0]) ** 2 + (fy - next_wp.pos[1]) ** 2 + (fz - next_wp.pos[2]) ** 2)
        next_info = {
            "waypoint_index_1based": wp_index + 1, "name": next_wp.name,
            "pos": [float(x) for x in next_wp.pos],
            "horizontal_distance_hu": round(dist_xy, 2),
            "distance_3d_hu": round(dist_3d, 2),
            "delta_z_hu": round(float(next_wp.pos[2]) - float(fz), 2),
        }
    else:
        next_info = None
    elapsed_s = float(metrics.elapsed_s) if metrics is not None else t_cur
    final = {
        "decision": final_row["d"], "time_s": final_row["t"],
        "feet": final_row["post"]["feet"], "vel": final_row["post"]["vel"],
        "yaw": final_row["post"]["yaw"],
        "grounded": final_row["post"]["grounded"],
        "on_wall": final_row["post"]["on_wall"],
        "can_stand": final_row["post"]["can_stand"],
        "waypoints_reached": wp_index,
        "total_waypoints": len(bundle.route.waypoints),
        "loiter_s": float(final_row["info"].get("loiter_s", 0.0)),
        "termination_reason": final_row["termination_reason"],
        "next_waypoint": next_info,
    }
    summary = {
        "course": bundle.route.name,
        "seed": int(seed),
        "completed": completed,
        "reason": term_reason,
        "fell": term_reason == "fell",
        "waypoints": f"{wp_index}/{len(bundle.route.waypoints)}",
        "elapsed_s": round(elapsed_s, 3),
        "mean_speed_xy": round(float(metrics.mean_speed_xy) if metrics else float(np.mean(step_speeds)) if step_speeds else 0.0, 2),
        "peak_speed_xy": round(float(metrics.peak_speed_xy) if metrics else (float(max(step_speeds)) if step_speeds else 0.0), 2),
        "total_xy_travel_hu": round(total_xy_travel, 2),
        "ground_walk_time_s": round(ground_walk_s, 3),
        "ground_walk_ratio": round(min(1.0, ground_walk_s / max(elapsed_s, 1e-6)), 4),
        "kick_count": kick_count,
        "decisions": len(decisions),
        "inference_p95_ms": round(float(np.percentile(infer_ms, 95)), 4) if infer_ms else 0.0,
        "waypoint_events": wp_events,
        "final_state": final,
        "stuck_intervals": {
            "loiter_intervals": _summarize_loiter_intervals(decisions),
            "low_speed_threshold_hu_s": SPEED_LOW_DIAGNOSTIC,
            "low_speed_intervals": _summarize_low_speed(decisions),
        },
        "jump_actions": jumps,
        "wall_decision": decision_wall,
        "wall_60hz": wall_60hz,
    }
    if metrics is not None:
        summary["legacy_rollout_episode"] = {
            "completed": bool(metrics.completed),
            "waypoints": f"{metrics.waypoints_reached}/{metrics.total_waypoints}",
            "reason": metrics.termination_reason,
            "elapsed_s": round(float(metrics.elapsed_s), 3),
            "wall_segments_sustained": decision_wall["wall_segments_sustained"],
            "wall_segments_hu": decision_wall["wall_segments_hu"],
            "wall_max_duration_s": decision_wall["wall_max_duration_s"],
            "wall_total_duration_s": decision_wall["wall_total_duration_s"],
            "wall_max_disp_hu": decision_wall["wall_max_disp_hu"],
            "wall_total_disp_hu": decision_wall["wall_total_disp_hu"],
        }
    summary["decision_count"] = len(decisions)
    if include_decisions:
        summary["decisions_log"] = decisions
    return summary


def load_models(models_dir: Path):
    models = {}
    models_dir = Path(models_dir)
    for name, spec in MODEL_SPECS.items():
        path = models_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"missing local checkpoint: {path}")
        actual_sha = _sha256_file(path)
        if actual_sha != spec["sha256"]:
            raise ValueError(f"checkpoint hash mismatch for {name}: {actual_sha}")
        pol = FactorizedMLPPolicy.load_npz(path)
        if tuple(pol.hidden_sizes) != tuple(spec["expected_hidden"]):
            raise ValueError(f"hidden sizes mismatch for {name}: {pol.hidden_sizes}")
        if int(pol.parameter_count()) != int(spec["expected_params"]):
            raise ValueError(f"parameter count mismatch for {name}: {pol.parameter_count()}")
        if pol.obs_dim != 47 or tuple(int(x) for x in pol.action_nvec) != (3, 3, 5, 2, 2, 2, 4):
            raise ValueError(f"model interface mismatch for {name}")
        for arr in (*pol.weights, *pol.biases, *pol.ln_gammas, *pol.ln_betas,
                    pol.actor_w, pol.actor_b, pol.value_w, pol.value_b):
            if not np.isfinite(arr).all():
                raise ValueError(f"non-finite weights in {name}")
        models[name] = pol
    return models


def _compact_episode(summary: dict, *, target: bool) -> dict:
    keep = [
        "course", "seed", "completed", "reason", "fell", "waypoints", "elapsed_s",
        "mean_speed_xy", "peak_speed_xy", "total_xy_travel_hu", "ground_walk_time_s",
        "ground_walk_ratio", "kick_count", "decisions", "inference_p95_ms",
        "waypoint_events", "final_state", "stuck_intervals", "jump_actions",
        "wall_decision", "wall_60hz", "legacy_rollout_episode",
    ]
    out = {k: summary.get(k) for k in keep if k in summary}
    if not target and "wall_60hz" in out:
        # Keep aggregate fields and counts; no need to duplicate huge detail lists.
        w = dict(out["wall_60hz"])
        w["segments"] = w.get("segments", [])
        for key in ("inner_off_wall_details", "inner_normal_switch_details", "inner_wall_tap_only_details"):
            if len(w.get(key, [])) > 5:
                w[key] = w[key][:5]
        out["wall_60hz"] = w
    return out


def _audit_row(summary: dict) -> dict:
    wd = summary["wall_decision"]
    w6 = summary["wall_60hz"]
    return {
        "course": summary["course"],
        "completed": summary["completed"],
        "reason": summary["reason"],
        "waypoints": summary["waypoints"],
        "elapsed_s": summary["elapsed_s"],
        "decision_on_wall": f"{wd['on_wall_decisions']}/{wd['total_decisions']}",
        "tick_on_wall": f"{w6['on_wall_ticks']}/{w6['tick_count']}",
        "legacy_max_duration_s": wd["wall_max_duration_s"],
        "legacy_total_duration_s": wd["wall_total_duration_s"],
        "tick_max_contact_time_s": w6["max_contact_time_s"],
        "tick_contact_time_est_s": w6["wall_contact_time_est_s"],
        "legacy_max_disp_hu": wd["wall_max_disp_hu"],
        "legacy_total_disp_hu": wd["wall_total_disp_hu"],
        "tick_total_abs_disp_hu": w6["total_abs_disp_hu"],
        "tick_total_net_disp_hu": w6["total_net_disp_hu"],
        "legacy_sustained_segments": wd["wall_segments_sustained"],
        "legacy_sustained_hu": wd["wall_segments_hu"],
        "legacy_dropped_single_step_runs": wd["dropped_single_step_wall_runs"],
        "boundary_normal_switch_steps": wd["boundary_normal_switch_steps"],
        "inner_off_wall_ticks": w6["inner_off_wall_ticks"],
        "inner_off_wall_ticks_any_boundary": w6["inner_off_wall_ticks_any_boundary"],
        "inner_normal_switch_ticks": w6["inner_normal_switch_ticks"],
        "inner_wall_tap_only_decisions": w6["inner_wall_tap_only_decisions"],
        "legacy_backtracking_segments": wd["backtracking_segments"],
        "legacy_max_signed_abs_gap_hu": wd["max_signed_abs_gap_hu"],
        "tick_segments_with_sign_changes": w6["segments_with_sign_changes"],
        "tick_total_sign_changes": w6["total_sign_changes"],
    }


def run_batch0(city_root: Path, models_dir: Path, *, trace_dir: Path | None = None) -> dict:
    t_start = time.perf_counter()
    if _sha256_file(MOTION_CONFIG) != PHYSICS_SHA256:
        raise ValueError("frozen physics config SHA256 mismatch")
    geo = Geometry(Path(city_root))
    manifest_path = MANIFEST_PATH
    manifest, old_routes, fresh_routes = verify_split_manifest(geo, manifest_path)
    manifest_sha = _sha256_file(manifest_path)
    models = load_models(Path(models_dir))
    if trace_dir is not None:
        Path(trace_dir).mkdir(parents=True, exist_ok=True)

    east_seed = manifest["old_east_league"]["seed"]
    old_by_slot = {i + 1: (fam, bundle, sd) for i, (fam, bundle, sd) in enumerate(old_routes)}
    hardcoded_seed = EAST_LEAGUE_SEED
    if east_seed != hardcoded_seed:
        raise ValueError("manifest seed mismatch")

    # Full old-East evaluation (pure model, deterministic) and authoritative rollout_episode check.
    east_results = {}
    wall_rows = {}
    target_slots = {n for n in REGRESSION_ROUTE_NUMBERS_1BASED}
    for model_name, pol in models.items():
        per_route = {}
        wall_rows[model_name] = {}
        for slot in range(1, EAST_ROUTE_COUNT + 1):
            fam, bundle, sd = old_by_slot[slot]
            official, _, _, _ = rollout_episode(
                bundle,
                lambda o, p=pol: p.act(o, deterministic=True)[0],
                seed=sd,
                max_decisions=EAST_MAX_DECISIONS,
            )
            traced = trace_rollout(
                bundle,
                lambda o, p=pol: p.act(o, deterministic=True)[0],
                seed=sd,
                decision_ticks=3,
                max_decisions=EAST_MAX_DECISIONS,
                include_decisions=(slot in target_slots),
            )
            # Cross-check trace's replicated legacy decision statistics against rollout_episode.
            for key in ("completed", "reason", "waypoints", "elapsed_s", "decisions"):
                if traced[key] != official[key]:
                    raise RuntimeError(f"trace/rollout mismatch {model_name} slot {slot} {key}")
            for key in ("wall_segments_sustained", "wall_segments_hu", "wall_max_duration_s",
                        "wall_total_duration_s", "wall_max_disp_hu", "wall_total_disp_hu"):
                if traced["wall_decision"][key] != official[key]:
                    raise RuntimeError(f"trace/rollout wall mismatch {model_name} slot {slot} {key}")
            per_route[f"east_{slot:02d}"] = {
                "name": bundle.route.name,
                "completed": bool(official["completed"]),
                "reason": official["reason"],
                "waypoints": official["waypoints"],
                "elapsed_s": official["elapsed_s"],
                "mean_speed_xy": official["mean_speed_xy"],
                "fell": bool(official["fell"]),
                "legacy_rollout": {k: official[k] for k in (
                    "wall_segments_sustained", "wall_segments_hu", "wall_max_duration_s",
                    "wall_total_duration_s", "wall_max_disp_hu", "wall_total_disp_hu",
                    "ground_walk_ratio", "decisions",
                )},
                "detail": _compact_episode(traced, target=(slot in target_slots)),
            }
            wall_rows[model_name][f"east_{slot:02d}"] = _audit_row(traced)
            if trace_dir is not None and slot in target_slots:
                (Path(trace_dir) / f"east_{slot:02d}_{model_name.replace('.npz','')}.json").write_text(
                    json.dumps(traced, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            # Verify the trace's legacy stats equal the values returned by rollout_episode.
            if traced["legacy_rollout_episode"] != {
                "completed": bool(official["completed"]),
                "waypoints": official["waypoints"],
                "reason": official["reason"],
                "elapsed_s": official["elapsed_s"],
                "wall_segments_sustained": official["wall_segments_sustained"],
                "wall_segments_hu": official["wall_segments_hu"],
                "wall_max_duration_s": official["wall_max_duration_s"],
                "wall_total_duration_s": official["wall_total_duration_s"],
                "wall_max_disp_hu": official["wall_max_disp_hu"],
                "wall_total_disp_hu": official["wall_total_disp_hu"],
            }:
                raise RuntimeError(f"legacy summary mismatch {model_name} slot {slot}")
        comp = sum(1 for v in per_route.values() if v["completed"])
        times = [v["elapsed_s"] for v in per_route.values() if v["completed"]]
        east_results[model_name] = {
            "routes": per_route,
            "summary": {
                "completed": comp,
                "total": EAST_ROUTE_COUNT,
                "fall_count": sum(1 for v in per_route.values() if v["fell"]),
                "mean_completed_time_s": round(float(np.mean(times)), 3) if times else 0.0,
                "mean_inference_p95_ms": round(float(np.mean([
                    v["detail"]["inference_p95_ms"] for v in per_route.values()
                ])), 4),
            },
        }

    # Literal decision_ticks=1 control runs (different control cadence; reported separately).
    literal_60hz = {
        "note": (
            "decision_ticks=1 changes the policy call cadence to 60 Hz and divides "
            "yaw_delta_deg by 1 instead of 3, so it is a separate control run rather "
            "than a same-trajectory 60 Hz observation of the 20 Hz policy."
        )
    }
    for model_name, pol in models.items():
        literal_60hz[model_name] = {}
        for slot in sorted(REGRESSION_ROUTE_NUMBERS_1BASED):
            _, bundle, sd = old_by_slot[slot]
            ep, ms, _, _ = rollout_episode(
                bundle,
                lambda o, p=pol: p.act(o, deterministic=True)[0],
                seed=sd,
                decision_ticks=1,
                max_decisions=int(bundle.route.time_limit * 60) + 10,
            )
            literal_60hz[model_name][f"east_{slot:02d}"] = {
                "completed": bool(ep["completed"]), "reason": ep["reason"],
                "waypoints": ep["waypoints"], "elapsed_s": ep["elapsed_s"],
                "decisions": ep["decisions"],
                "wall_segments_sustained": ep["wall_segments_sustained"],
                "wall_segments_hu": ep["wall_segments_hu"],
                "wall_max_duration_s": ep["wall_max_duration_s"],
                "wall_total_duration_s": ep["wall_total_duration_s"],
                "wall_max_disp_hu": ep["wall_max_disp_hu"],
                "wall_total_disp_hu": ep["wall_total_disp_hu"],
            }

    target_details = {}
    for slot in sorted(REGRESSION_ROUTE_NUMBERS_1BASED):
        key = f"east_{slot:02d}"
        target_details[key] = {
            "name": old_by_slot[slot][1].route.name,
            "role": "regression",
            "models": {
                model_name: east_results[model_name]["routes"][key]["detail"]
                for model_name in models
            },
        }

    # Aggregate wall audit flags across all East 20 episodes.
    aggregate = {
        "episodes": 2 * EAST_ROUTE_COUNT,
        "inner_off_wall_ticks": sum(
            row["inner_off_wall_ticks"] for m in wall_rows.values() for row in m.values()
        ),
        "inner_off_wall_ticks_any_boundary": sum(
            row["inner_off_wall_ticks_any_boundary"] for m in wall_rows.values() for row in m.values()
        ),
        "inner_normal_switch_ticks": sum(
            row["inner_normal_switch_ticks"] for m in wall_rows.values() for row in m.values()
        ),
        "inner_wall_tap_only_decisions": sum(
            row["inner_wall_tap_only_decisions"] for m in wall_rows.values() for row in m.values()
        ),
        "legacy_dropped_single_step_runs": sum(
            row["legacy_dropped_single_step_runs"] for m in wall_rows.values() for row in m.values()
        ),
        "boundary_normal_switch_steps": sum(
            row["boundary_normal_switch_steps"] for m in wall_rows.values() for row in m.values()
        ),
        "legacy_backtracking_segments": sum(
            row["legacy_backtracking_segments"] for m in wall_rows.values() for row in m.values()
        ),
        "tick_segments_with_sign_changes": sum(
            row["tick_segments_with_sign_changes"] for m in wall_rows.values() for row in m.values()
        ),
        "tick_total_sign_changes": sum(
            row["tick_total_sign_changes"] for m in wall_rows.values() for row in m.values()
        ),
        "episodes_with_any_inner_discrepancy": sum(
            1 for m in wall_rows.values() for row in m.values()
            if row["inner_off_wall_ticks"] or row["inner_off_wall_ticks_any_boundary"]
            or row["inner_normal_switch_ticks"] or row["inner_wall_tap_only_decisions"]
        ),
        "episodes_with_legacy_backtracking": sum(
            1 for m in wall_rows.values() for row in m.values()
            if row["legacy_backtracking_segments"]
        ),
    }

    result = {
        "batch": 0,
        "mode": "diagnostic_only_no_training",
        "physics_config": str(MOTION_CONFIG),
        "physics_sha256": PHYSICS_SHA256,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "models": {
            name: {
                "path": f"models/{name}",
                "sha256": _sha256_file(Path(models_dir) / name),
                "role": MODEL_SPECS[name]["role"],
                "hidden_sizes": list(MODEL_SPECS[name]["expected_hidden"]),
                "parameter_count": MODEL_SPECS[name]["expected_params"],
                "obs_dim": 47,
                "action_nvec": [3, 3, 5, 2, 2, 2, 4],
                "allow_tactical": False,
                "east_mean_inference_p95_ms": east_results[name]["summary"]["mean_inference_p95_ms"],
            }
            for name in models
        },
        "split_manifest": {
            "path": "training/batch0_split_manifest.json",
            "sha256": manifest_sha,
            "old_east_seed": east_seed,
            "old_east_route_count": EAST_ROUTE_COUNT,
            "regression_route_numbers_1based": list(REGRESSION_ROUTE_NUMBERS_1BASED),
            "regression_route_names": [old_by_slot[n][1].route.name for n in REGRESSION_ROUTE_NUMBERS_1BASED],
            "fresh_blind_seed": FRESH_BLIND_SEED,
            "fresh_blind_sector": FRESH_BLIND_SECTOR,
            "fresh_blind_count": len(fresh_routes),
            "fresh_blind_route_names": [b.route.name for _, b, _ in fresh_routes],
            "fresh_blind_route_sha256": [route_spec_sha256(b.route) for _, b, _ in fresh_routes],
            "retired_old_east_names": [
                b.route.name for i, (_, b, _) in enumerate(old_routes) if (i + 1) not in target_slots
            ],
        },
        "east_league": east_results,
        "target_replays": target_details,
        "wall_audit": {"rows": wall_rows, "aggregate": aggregate},
        "literal_decision_ticks_1_control": literal_60hz,
    }
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Batch 0 failure replay and wall-contact audit")
    ap.add_argument("--city-root", type=Path, required=True,
                    help="unpacked Angel City geometry root (contains urban_blocks.json etc.)")
    ap.add_argument("--models-dir", type=Path, default=Path("models"))
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--trace-dir", type=Path, default=None,
                    help="optional local ignored directory for detailed target traces")
    ap.add_argument("--write-split-manifest", action="store_true",
                    help="write/refresh training/batch0_split_manifest.json deterministically and exit")
    args = ap.parse_args(argv)
    geo = Geometry(args.city_root)
    if args.write_split_manifest:
        manifest, old, fresh = build_split_manifest(geo)
        MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({
            "manifest": str(MANIFEST_PATH),
            "sha256": _sha256_file(MANIFEST_PATH),
            "old_routes": len(old),
            "fresh_blind_routes": len(fresh),
            "regression_route_numbers_1based": list(REGRESSION_ROUTE_NUMBERS_1BASED),
        }, ensure_ascii=False, indent=2))
        return 0
    result = run_batch0(args.city_root, args.models_dir, trace_dir=args.trace_dir)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(text + "\n", encoding="utf-8")
    # Avoid dumping huge detail structures to stdout; print compact summary.
    compact = {
        "physics_sha256": result["physics_sha256"],
        "models": result["models"],
        "split_manifest": {k: v for k, v in result["split_manifest"].items() if k != "fresh_blind_route_sha256"},
        "east_summary": {n: d["summary"] for n, d in result["east_league"].items()},
        "wall_aggregate": result["wall_audit"]["aggregate"],
        "literal_decision_ticks_1_control": result["literal_decision_ticks_1_control"],
        "elapsed_s": result["elapsed_s"],
    }
    print(json.dumps(compact, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
