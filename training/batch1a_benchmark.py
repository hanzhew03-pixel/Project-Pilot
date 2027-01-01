"""Batch 1A non-training benchmark: >=100 layout-isolated routes & unstuck eval suite.

Strict compliance with docs/NEXT_TRAINING_PLAN.md (Batch 1A) and Codex #8278688467:
- Pure non-training benchmark construction & evaluation (no model training, no reward
  or physics edits, never touches ``blind_east_holdout_v2`` in batch0_split_manifest.json).
- Generates >= 100 layout-isolated synthetic routes across known-distribution and
  unseen-layout partitions with randomized spawns, initial yaws, waypoint order/turns,
  left/right mirroring, wall lengths/spacings, elevation drops/steps, and entry angles,
  verified with route-signature deduplication.
- Generates 24 similar unstuck/recovery evaluation scenarios modeled after Batch 0
  failure classes (step-ledge block, corner wall trap, wall rebound, overshoot realign,
  low-ceiling jump trap, decoy wall seek) WITHOUT copying East #3 or East #9.
- Reports partition breakdowns, Worst-5% tail metrics, stuck_rate, fall_rate,
  recovery_time_s, and 60 Hz physics-step wall/hop diagnostics.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

from .baselines import scripted_pilot_policy
from .basic_pilot_v1 import rollout_episode
from .env import MOTION_CONFIG
from .policy import FactorizedMLPPolicy
from .routes import CourseBundle, RouteSpec, Waypoint, _build_synthetic_geometry


PHYSICS_SHA256 = "21e1b975da9a0a20d17305899bf450a18cad486ada5d64331a5d4b87a1f4d49d"
BATCH1A_MANIFEST_PATH = Path(__file__).with_name("batch1a_benchmark_manifest.json")

# 6 layout-isolated families x 18 routes each = 108 independent test routes (>= 100)
# First 3 families -> known_distribution (54 routes)
# Last 3 families  -> unseen_layout (54 routes)
ISOLATED_LAYOUT_FAMILIES = (
    ("sprint_chicane_iso", "known_distribution"),
    ("slide_hurdle_iso", "known_distribution"),
    ("single_wall_iso", "known_distribution"),
    ("double_wall_shift_iso", "unseen_layout"),
    ("drop_step_corridor_iso", "unseen_layout"),
    ("oblique_entry_wall_iso", "unseen_layout"),
)

# 6 unstuck/recovery evaluation families x 4 seeds each = 24 scenarios
UNSTUCK_EVAL_FAMILIES = (
    "unstuck_step_ledge",
    "unstuck_corner_wall",
    "unstuck_wall_rebound",
    "unstuck_overshoot_realign",
    "unstuck_low_soffit_trap",
    "unstuck_decoy_wall",
)

ISOLATED_SEEDS_PER_FAMILY = 18
UNSTUCK_SEEDS_PER_FAMILY = 4
ISOLATED_BASE_SEED = 20271100
UNSTUCK_BASE_SEED = 20272200


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(Path(path).read_bytes())


def _mirror_box(box, mirror_y: float):
    lo, hi = box
    if mirror_y >= 0.0:
        return ([float(lo[0]), float(lo[1]), float(lo[2])], [float(hi[0]), float(hi[1]), float(hi[2])])
    return ([float(lo[0]), float(-hi[1]), float(lo[2])], [float(hi[0]), float(-lo[1]), float(hi[2])])


def _mirror_pt(pt, mirror_y: float):
    return (float(pt[0]), float(pt[1]) * mirror_y, float(pt[2]))


def _route_dict(route: RouteSpec, boxes: list) -> dict:
    return {
        "name": route.name,
        "spawn": [round(float(x), 4) for x in route.spawn],
        "spawn_yaw": round(float(route.spawn_yaw), 4),
        "time_limit": float(route.time_limit),
        "fall_z": float(route.fall_z),
        "min_wallruns": int(route.min_wallruns),
        "waypoints": [
            {
                "name": w.name,
                "pos": [round(float(x), 4) for x in w.pos],
                "radius_xy": float(w.radius_xy),
                "radius_z": float(w.radius_z),
                "require_ground": bool(w.require_ground),
            }
            for w in route.waypoints
        ],
        "boxes": [
            [[round(float(v), 4) for v in lo], [round(float(v), 4) for v in hi]]
            for lo, hi in boxes
        ],
    }


def _spec_sha256(spec: dict) -> str:
    raw = json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(raw)


def _route_sig(spec: dict) -> tuple:
    return (
        tuple(round(float(x), 2) for x in spec["spawn"]),
        round(float(spec["spawn_yaw"]), 2),
        tuple(tuple(round(float(x), 2) for x in w["pos"]) for w in spec["waypoints"]),
        len(spec["boxes"]),
    )


def build_course_from_spec(spec: dict) -> CourseBundle:
    """Reconstruct an exact CourseBundle from a frozen Batch 1A spec dict."""
    geo = _build_synthetic_geometry([(lo, hi) for lo, hi in spec["boxes"]])
    wps = tuple(
        Waypoint(
            w["name"],
            tuple(float(v) for v in w["pos"]),
            radius_xy=float(w["radius_xy"]),
            radius_z=float(w["radius_z"]),
            require_ground=bool(w["require_ground"]),
        )
        for w in spec["waypoints"]
    )
    route = RouteSpec(
        name=str(spec["name"]),
        spawn=tuple(float(v) for v in spec["spawn"]),
        spawn_yaw=float(spec["spawn_yaw"]),
        waypoints=wps,
        time_limit=float(spec["time_limit"]),
        fall_z=float(spec["fall_z"]),
        min_wallruns=int(spec["min_wallruns"]),
    )
    return CourseBundle(geo, route)


def make_isolated_layout_spec(family: str, *, seed: int, mirror: bool = False) -> dict:
    """Generate one deterministic layout-isolated synthetic course spec."""
    rng = np.random.default_rng(int(seed) * 1307 + sum(ord(c) for c in family) * 31 + (17 if mirror else 0))
    my = -1.0 if mirror else 1.0
    tag = "m1" if mirror else "m0"

    if family == "sprint_chicane_iso":
        sx = float(rng.uniform(-45.0, 45.0))
        sy = float(rng.uniform(-55.0, 55.0))
        syaw = float(rng.uniform(-35.0, 35.0))
        leg1 = float(rng.uniform(340.0, 520.0))
        a1 = math.radians(float(rng.uniform(-22.0, 22.0)))
        p1 = (sx + leg1 * math.cos(a1), sy + leg1 * math.sin(a1), 0.0)
        leg2 = float(rng.uniform(340.0, 520.0))
        a2 = a1 + math.radians(float(rng.uniform(22.0, 52.0)) * (1.0 if seed % 2 == 0 else -1.0))
        p2 = (p1[0] + leg2 * math.cos(a2), p1[1] + leg2 * math.sin(a2), 0.0)
        leg3 = float(rng.uniform(300.0, 460.0))
        a3 = a2 - math.radians(float(rng.uniform(18.0, 45.0)) * (1.0 if seed % 2 == 0 else -1.0))
        p3 = (p2[0] + leg3 * math.cos(a3), p2[1] + leg3 * math.sin(a3), 0.0)
        xs = [sx, p1[0], p2[0], p3[0]]
        ys = [sy, p1[1], p2[1], p3[1]]
        boxes = [([min(xs) - 240.0, min(ys) - 240.0, -32.0], [max(xs) + 240.0, max(ys) + 240.0, 0.0])]
        wps = (
            Waypoint("wp1", _mirror_pt(p1, my), radius_xy=56.0, radius_z=64.0),
            Waypoint("wp2", _mirror_pt(p2, my), radius_xy=56.0, radius_z=64.0),
            Waypoint("wp3", _mirror_pt(p3, my), radius_xy=60.0, radius_z=64.0),
        )
        route = RouteSpec(
            name=f"{family}_{tag}_s{seed}",
            spawn=_mirror_pt((sx, sy, 0.0), my),
            spawn_yaw=syaw * my,
            waypoints=wps,
            time_limit=18.0,
        )
        return _route_dict(route, [_mirror_box(b, my) for b in boxes])

    if family == "slide_hurdle_iso":
        sx = float(rng.uniform(-30.0, 30.0))
        sy = float(rng.uniform(-50.0, 50.0))
        syaw = float(rng.uniform(-16.0, 16.0))
        sof_x0 = float(rng.uniform(210.0, 310.0))
        sof_len = float(rng.uniform(120.0, 210.0))
        hur_x0 = sof_x0 + sof_len + float(rng.uniform(160.0, 260.0))
        hur_h = float(rng.uniform(22.0, 30.0))
        end_x = hur_x0 + float(rng.uniform(240.0, 360.0))
        end_y = float(rng.uniform(-55.0, 55.0))
        boxes = [
            ([-160.0, -220.0, -32.0], [end_x + 220.0, 220.0, 0.0]),
            ([sof_x0, -220.0, 54.0], [sof_x0 + sof_len, 220.0, 124.0]),
            ([hur_x0, -220.0, 0.0], [hur_x0 + 36.0, 220.0, hur_h]),
        ]
        wps = (
            Waypoint("post_slide", _mirror_pt((sof_x0 + sof_len + 65.0, sy * 0.35, 0.0), my), radius_xy=58.0, radius_z=64.0),
            Waypoint("finish", _mirror_pt((end_x, end_y, 0.0), my), radius_xy=60.0, radius_z=64.0),
        )
        route = RouteSpec(
            name=f"{family}_{tag}_s{seed}",
            spawn=_mirror_pt((sx, sy, 0.0), my),
            spawn_yaw=syaw * my,
            waypoints=wps,
            time_limit=16.0,
        )
        return _route_dict(route, [_mirror_box(b, my) for b in boxes])

    if family == "single_wall_iso":
        wall_y = float(rng.uniform(76.0, 88.0))
        sx = float(rng.uniform(-24.0, 24.0))
        sy = wall_y - float(rng.uniform(22.0, 28.0))
        syaw = float(rng.uniform(-6.0, 6.0))
        takeoff_end = float(rng.uniform(210.0, 255.0))
        chasm = float(rng.uniform(380.0, 460.0))
        land_start = takeoff_end + chasm
        land_x = land_start + float(rng.uniform(170.0, 240.0))
        land_y = -float(rng.uniform(0.0, 36.0))
        boxes = [
            ([-140.0, -190.0, -32.0], [takeoff_end, 190.0, 0.0]),
            ([land_start, -190.0, -32.0], [land_x + 260.0, 190.0, 0.0]),
            ([takeoff_end - 120.0, wall_y, 0.0], [land_start + 90.0, wall_y + 32.0, 260.0]),
        ]
        wps = (
            Waypoint("wall_mid", _mirror_pt((takeoff_end + chasm * 0.50, wall_y - 24.0, 44.0), my), radius_xy=68.0, radius_z=96.0),
            Waypoint("landing", _mirror_pt((land_x, land_y, 0.0), my), radius_xy=76.0, radius_z=80.0, require_ground=True),
        )
        route = RouteSpec(
            name=f"{family}_{tag}_s{seed}",
            spawn=_mirror_pt((sx, sy, 0.0), my),
            spawn_yaw=syaw * my,
            waypoints=wps,
            time_limit=16.0,
            min_wallruns=1,
        )
        return _route_dict(route, [_mirror_box(b, my) for b in boxes])

    if family == "double_wall_shift_iso":
        sx = float(rng.uniform(-22.0, 22.0))
        w1_y = 80.0
        w2_y = -80.0
        sy = w1_y - float(rng.uniform(22.0, 26.0))
        syaw = float(rng.uniform(-5.0, 5.0))
        takeoff_end = float(rng.uniform(210.0, 232.0))
        gap_len = float(rng.uniform(605.0, 660.0))
        land_start = takeoff_end + gap_len
        drop_z = -float(rng.uniform(0.0, 16.0))
        boxes = [
            ([-140.0, -190.0, -32.0], [takeoff_end, 190.0, 0.0]),
            ([land_start, -190.0, drop_z - 32.0], [land_start + 520.0, 190.0, drop_z]),
            ([takeoff_end - 110.0, w1_y, 0.0], [takeoff_end + gap_len * 0.56, w1_y + 32.0, 260.0]),
            ([takeoff_end + gap_len * 0.34, w2_y - 32.0, drop_z], [land_start + 100.0, w2_y, 260.0]),
        ]
        wps = (
            Waypoint("w1_mid", _mirror_pt((takeoff_end + gap_len * 0.32, w1_y - 24.0, 48.0), my), radius_xy=68.0, radius_z=96.0),
            Waypoint("w2_mid", _mirror_pt((takeoff_end + gap_len * 0.72, w2_y + 24.0, 54.0), my), radius_xy=68.0, radius_z=104.0),
            Waypoint("landing", _mirror_pt((land_start + 210.0, 0.0, drop_z), my), radius_xy=80.0, radius_z=80.0, require_ground=True),
        )
        route = RouteSpec(
            name=f"{family}_{tag}_s{seed}",
            spawn=_mirror_pt((sx, sy, 0.0), my),
            spawn_yaw=syaw * my,
            waypoints=wps,
            time_limit=20.0,
            min_wallruns=2,
        )
        return _route_dict(route, [_mirror_box(b, my) for b in boxes])

    if family == "drop_step_corridor_iso":
        sx = float(rng.uniform(-30.0, 30.0))
        sy = float(rng.uniform(-45.0, 45.0))
        syaw = float(rng.uniform(-18.0, 18.0))
        drop_x = float(rng.uniform(260.0, 360.0))
        drop_z = -float(rng.uniform(40.0, 96.0))
        step_x = drop_x + float(rng.uniform(260.0, 360.0))
        step_h = float(rng.uniform(26.0, 42.0))
        end_x = step_x + float(rng.uniform(240.0, 340.0))
        end_y = float(rng.uniform(-55.0, 55.0))
        boxes = [
            ([-160.0, -210.0, -32.0], [drop_x, 210.0, 0.0]),
            ([drop_x, -210.0, drop_z - 32.0], [step_x, 210.0, drop_z]),
            ([step_x, -210.0, drop_z - 32.0], [end_x + 220.0, 210.0, drop_z + step_h]),
        ]
        wps = (
            Waypoint("lower_deck", _mirror_pt((drop_x + 140.0, sy * 0.4, drop_z), my), radius_xy=64.0, radius_z=72.0),
            Waypoint("upper_finish", _mirror_pt((end_x, end_y, drop_z + step_h), my), radius_xy=64.0, radius_z=72.0),
        )
        route = RouteSpec(
            name=f"{family}_{tag}_s{seed}",
            spawn=_mirror_pt((sx, sy, 0.0), my),
            spawn_yaw=syaw * my,
            waypoints=wps,
            time_limit=18.0,
        )
        return _route_dict(route, [_mirror_box(b, my) for b in boxes])

    if family == "oblique_entry_wall_iso":
        wall_y = float(rng.uniform(76.0, 86.0))
        sx = float(rng.uniform(-24.0, 24.0))
        sy = wall_y - float(rng.uniform(22.0, 30.0))
        syaw = float(rng.uniform(4.0, 14.0))  # oblique entry angle toward +y wall
        takeoff_end = float(rng.uniform(210.0, 255.0))
        chasm = float(rng.uniform(340.0, 420.0))
        land_start = takeoff_end + chasm
        land_x = land_start + float(rng.uniform(170.0, 240.0))
        land_y = -float(rng.uniform(0.0, 32.0))
        boxes = [
            ([-140.0, -190.0, -32.0], [takeoff_end, 190.0, 0.0]),
            ([land_start, -190.0, -32.0], [land_x + 260.0, 190.0, 0.0]),
            ([takeoff_end - 160.0, wall_y, 0.0], [land_start + 90.0, wall_y + 32.0, 260.0]),
        ]
        wps = (
            Waypoint("oblique_wall", _mirror_pt((takeoff_end + chasm * 0.48, wall_y - 24.0, 42.0), my), radius_xy=70.0, radius_z=96.0),
            Waypoint("landing", _mirror_pt((land_x, land_y, 0.0), my), radius_xy=78.0, radius_z=80.0, require_ground=True),
        )
        route = RouteSpec(
            name=f"{family}_{tag}_s{seed}",
            spawn=_mirror_pt((sx, sy, 0.0), my),
            spawn_yaw=syaw * my,
            waypoints=wps,
            time_limit=16.0,
            min_wallruns=1,
        )
        return _route_dict(route, [_mirror_box(b, my) for b in boxes])

    raise ValueError(f"unknown isolated layout family: {family!r}")


def make_unstuck_eval_spec(family: str, *, seed: int) -> dict:
    """Generate one similar unstuck/recovery evaluation scenario (NOT East #3/#9)."""
    rng = np.random.default_rng(int(seed) * 1613 + sum(ord(c) for c in family) * 41)

    if family == "unstuck_step_ledge":
        # Models East #9 failure class: +36..+44 HU vertical step blocking ground walk.
        step_x = float(rng.uniform(220.0, 320.0))
        step_h = float(rng.uniform(36.0, 44.0))
        end_x = step_x + float(rng.uniform(240.0, 340.0))
        sy = float(rng.uniform(-45.0, 45.0))
        syaw = float(rng.uniform(-20.0, 20.0))
        boxes = [
            ([-140.0, -200.0, -32.0], [step_x, 200.0, 0.0]),
            ([step_x, -200.0, -32.0], [end_x + 220.0, 200.0, step_h]),
        ]
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(0.0, sy, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("ledge_top", (step_x + 90.0, sy * 0.4, step_h), radius_xy=62.0, radius_z=72.0),
                Waypoint("finish", (end_x, 0.0, step_h), radius_xy=64.0, radius_z=72.0),
            ),
            time_limit=16.0,
        )
        return _route_dict(route, boxes)

    if family == "unstuck_corner_wall":
        # Models East #3 wall failure class: right-angle wall pocket requiring turn-out.
        corner_x = float(rng.uniform(260.0, 340.0))
        side_y = float(rng.uniform(65.0, 95.0)) * (1.0 if seed % 2 == 0 else -1.0)
        exit_y = -side_y * 1.8
        syaw = float(rng.uniform(-10.0, 10.0))
        w_min_y = side_y if side_y > 0 else side_y - 32.0
        w_max_y = side_y + 32.0 if side_y > 0 else side_y
        boxes = [
            ([-160.0, -320.0, -32.0], [corner_x + 220.0, 320.0, 0.0]),
            ([corner_x, -120.0 if side_y > 0 else -320.0, 0.0], [corner_x + 40.0, 320.0 if side_y > 0 else 120.0, 220.0]),
            ([40.0, w_min_y, 0.0], [corner_x + 40.0, w_max_y, 220.0]),
        ]
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(0.0, side_y * 0.4, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("corner_escape", (corner_x - 80.0, exit_y, 0.0), radius_xy=64.0, radius_z=72.0),
                Waypoint("finish", (corner_x + 150.0, exit_y, 0.0), radius_xy=68.0, radius_z=72.0),
            ),
            time_limit=18.0,
        )
        return _route_dict(route, boxes)

    if family == "unstuck_wall_rebound":
        # Pilot spawns angled into a solid barrier and must rebound/steer around.
        bar_x = float(rng.uniform(180.0, 240.0))
        gap_sign = 1.0 if seed % 2 == 0 else -1.0
        syaw = -gap_sign * float(rng.uniform(15.0, 30.0))
        boxes = [
            ([-140.0, -280.0, -32.0], [bar_x + 460.0, 280.0, 0.0]),
            ([bar_x, -140.0 if gap_sign > 0 else -20.0, 0.0], [bar_x + 44.0, 20.0 if gap_sign > 0 else 140.0, 180.0]),
        ]
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(0.0, -gap_sign * 30.0, 0.0),
            spawn_yaw=syaw,
            waypoints=(
                Waypoint("around", (bar_x + 70.0, gap_sign * 110.0, 0.0), radius_xy=66.0, radius_z=72.0),
                Waypoint("finish", (bar_x + 320.0, 0.0, 0.0), radius_xy=66.0, radius_z=72.0),
            ),
            time_limit=16.0,
        )
        return _route_dict(route, boxes)

    if family == "unstuck_overshoot_realign":
        # Sharp hairpin turn (>120 deg) testing high-speed overshoot & realignment.
        leg1 = float(rng.uniform(280.0, 360.0))
        turn_sign = 1.0 if seed % 2 == 0 else -1.0
        boxes = [([-200.0, -320.0, -32.0], [leg1 + 260.0, 320.0, 0.0])]
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(0.0, 0.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("apex", (leg1, 0.0, 0.0), radius_xy=54.0, radius_z=64.0),
                Waypoint("hairpin_back", (leg1 - 210.0, turn_sign * 190.0, 0.0), radius_xy=62.0, radius_z=64.0),
            ),
            time_limit=16.0,
        )
        return _route_dict(route, boxes)

    if family == "unstuck_low_soffit_trap":
        # Low overhead beam where repeated jumping hits ceiling; sliding/crouching clears it.
        beam_x0 = float(rng.uniform(190.0, 260.0))
        beam_len = float(rng.uniform(150.0, 220.0))
        end_x = beam_x0 + beam_len + float(rng.uniform(200.0, 280.0))
        boxes = [
            ([-140.0, -200.0, -32.0], [end_x + 200.0, 200.0, 0.0]),
            ([beam_x0, -200.0, 52.0], [beam_x0 + beam_len, 200.0, 140.0]),
        ]
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(0.0, float(rng.uniform(-35.0, 35.0)), 0.0),
            spawn_yaw=float(rng.uniform(-12.0, 12.0)),
            waypoints=(
                Waypoint("under_exit", (beam_x0 + beam_len + 70.0, 0.0, 0.0), radius_xy=60.0, radius_z=64.0),
                Waypoint("finish", (end_x, 0.0, 0.0), radius_xy=60.0, radius_z=64.0),
            ),
            time_limit=16.0,
        )
        return _route_dict(route, boxes)

    if family == "unstuck_decoy_wall":
        # Decoy side wall near spawn pulling away from the actual waypoint direction.
        side = 1.0 if seed % 2 == 0 else -1.0
        wy = side * float(rng.uniform(68.0, 82.0))
        w_min_y = wy if side > 0 else wy - 32.0
        w_max_y = wy + 32.0 if side > 0 else wy
        boxes = [
            ([-140.0, -320.0, -32.0], [640.0, 320.0, 0.0]),
            ([80.0, w_min_y, 0.0], [420.0, w_max_y, 240.0]),
        ]
        route = RouteSpec(
            name=f"{family}_s{seed}",
            spawn=(0.0, wy - side * 26.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("off_wall", (260.0, -side * 150.0, 0.0), radius_xy=64.0, radius_z=64.0),
                Waypoint("finish", (520.0, -side * 190.0, 0.0), radius_xy=64.0, radius_z=64.0),
            ),
            time_limit=16.0,
        )
        return _route_dict(route, boxes)

    raise ValueError(f"unknown unstuck eval family: {family!r}")


def build_batch1a_manifest(*, verify_reachable: bool = True) -> dict:
    """Deterministically construct & deduplicate the >=100-route Batch 1A benchmark manifest.

    When ``verify_reachable=True`` (default), uses ONLY ``scripted_pilot_policy`` to
    verify physical reachability (zero neural-policy bias, matching ``mine_reachable_sector_routes``).
    """
    isolated_entries = []
    seen_sigs = set()
    seen_hashes = set()

    def _is_reachable(spec: dict, sd: int) -> bool:
        if not verify_reachable:
            return True
        bundle = build_course_from_spec(spec)
        tlim = float(bundle.route.time_limit)
        ep, _, _, _ = rollout_episode(
            bundle,
            lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=sd,
            max_decisions=int(tlim * 20) + 10,
        )
        return bool(ep["completed"]) and not bool(ep["fell"])

    for fam_idx, (family, partition) in enumerate(ISOLATED_LAYOUT_FAMILIES):
        fam_found = 0
        for attempt in range(180):
            if fam_found >= ISOLATED_SEEDS_PER_FAMILY:
                break
            mirror = bool(fam_found % 2 == 1)
            sd = ISOLATED_BASE_SEED + fam_idx * 1000 + attempt
            spec = make_isolated_layout_spec(family, seed=sd, mirror=mirror)
            sig = _route_sig(spec)
            h = _spec_sha256(spec)
            if sig in seen_sigs or h in seen_hashes:
                continue
            if not _is_reachable(spec, sd):
                continue
            seen_sigs.add(sig)
            seen_hashes.add(h)
            isolated_entries.append({
                "name": spec["name"],
                "family": family,
                "partition": partition,
                "mirror": mirror,
                "seed": sd,
                "spec_sha256": h,
                "spec": spec,
            })
            fam_found += 1
        if fam_found < ISOLATED_SEEDS_PER_FAMILY:
            raise RuntimeError(
                f"could only mine {fam_found}/{ISOLATED_SEEDS_PER_FAMILY} reachable routes for {family}"
            )

    unstuck_entries = []
    for fam_idx, family in enumerate(UNSTUCK_EVAL_FAMILIES):
        fam_found = 0
        for attempt in range(60):
            if fam_found >= UNSTUCK_SEEDS_PER_FAMILY:
                break
            sd = UNSTUCK_BASE_SEED + fam_idx * 1000 + attempt
            spec = make_unstuck_eval_spec(family, seed=sd)
            sig = _route_sig(spec)
            h = _spec_sha256(spec)
            if sig in seen_sigs or h in seen_hashes:
                continue
            if not _is_reachable(spec, sd):
                continue
            seen_sigs.add(sig)
            seen_hashes.add(h)
            unstuck_entries.append({
                "name": spec["name"],
                "family": family,
                "partition": "unstuck_eval",
                "mirror": False,
                "seed": sd,
                "spec_sha256": h,
                "spec": spec,
            })
            fam_found += 1
        if fam_found < UNSTUCK_SEEDS_PER_FAMILY:
            raise RuntimeError(
                f"could only mine {fam_found}/{UNSTUCK_SEEDS_PER_FAMILY} reachable unstuck scenarios for {family}"
            )

    payload = {
        "version": 1,
        "physics_sha256": _sha256_file(MOTION_CONFIG),
        "isolated_count": len(isolated_entries),
        "unstuck_count": len(unstuck_entries),
        "total_count": len(isolated_entries) + len(unstuck_entries),
        "isolated_routes": isolated_entries,
        "unstuck_scenarios": unstuck_entries,
    }
    raw_suite = json.dumps(
        {
            "isolated": [e["spec_sha256"] for e in isolated_entries],
            "unstuck": [e["spec_sha256"] for e in unstuck_entries],
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    payload["suite_sha256"] = _sha256_bytes(raw_suite)
    return payload


def validate_batch1a_manifest(manifest: dict) -> None:
    """Fail-closed validation of Batch 1A benchmark manifest integrity & uniqueness."""
    if not isinstance(manifest, dict):
        raise ValueError("Batch 1A manifest must be a dict")
    if manifest.get("physics_sha256") != PHYSICS_SHA256:
        raise ValueError("Batch 1A manifest physics_sha256 mismatch")
    iso = manifest.get("isolated_routes", [])
    uns = manifest.get("unstuck_scenarios", [])
    if len(iso) < 100:
        raise ValueError(f"Batch 1A requires >= 100 isolated routes, got {len(iso)}")
    if len(uns) < 12:
        raise ValueError(f"Batch 1A requires >= 12 unstuck scenarios, got {len(uns)}")
    if manifest.get("isolated_count") != len(iso) or manifest.get("unstuck_count") != len(uns):
        raise ValueError("Batch 1A manifest counts do not match list lengths")

    seen_sigs = set()
    seen_hashes = set()
    for entry in (*iso, *uns):
        spec = entry["spec"]
        expected_h = _spec_sha256(spec)
        if entry.get("spec_sha256") != expected_h:
            raise ValueError(f"spec_sha256 mismatch for {entry.get('name')}")
        sig = _route_sig(spec)
        if sig in seen_sigs or expected_h in seen_hashes:
            raise ValueError(f"duplicate route in Batch 1A manifest: {entry.get('name')}")
        seen_sigs.add(sig)
        seen_hashes.add(expected_h)

    raw_suite = json.dumps(
        {
            "isolated": [e["spec_sha256"] for e in iso],
            "unstuck": [e["spec_sha256"] for e in uns],
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    if manifest.get("suite_sha256") != _sha256_bytes(raw_suite):
        raise ValueError("Batch 1A manifest suite_sha256 mismatch")


def load_batch1a_manifest(path: Path = BATCH1A_MANIFEST_PATH) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_batch1a_manifest(data)
    return data


def _summarize_partition(records: list[dict]) -> dict:
    n = len(records)
    if n == 0:
        return {
            "count": 0,
            "completion_rate": 0.0,
            "fall_rate": 0.0,
            "stuck_rate": 0.0,
            "mean_penalized_time_s": 0.0,
            "mean_speed_xy": 0.0,
            "worst_5pct_count": 0,
            "worst_5pct_completion_rate": 0.0,
            "worst_5pct_mean_penalized_time_s": 0.0,
        }
    comp = sum(1 for r in records if r["completed"])
    falls = sum(1 for r in records if r["fell"])
    stuck = sum(
        1 for r in records
        if r["reason"] == "stalled" or (not r["completed"] and r["low_speed_ratio"] >= 0.45)
    )
    ranked_worst = sorted(
        records,
        key=lambda r: (1 if r["completed"] else 0, -r["penalized_time_s"], r["mean_speed_xy"]),
    )
    w_n = max(1, int(math.ceil(0.05 * n)))
    worst = ranked_worst[:w_n]

    waits = [r["hop_ground_wait_mean_ticks"] for r in records if r["hop_ground_wait_mean_ticks"] is not None]
    rec_times = [r["low_speed_s"] for r in records if r["completed"] and r["low_speed_s"] > 0.0]

    return {
        "count": n,
        "completed": comp,
        "completion_rate": round(comp / n, 4),
        "fall_count": falls,
        "fall_rate": round(falls / n, 4),
        "stuck_count": stuck,
        "stuck_rate": round(stuck / n, 4),
        "mean_penalized_time_s": round(float(np.mean([r["penalized_time_s"] for r in records])), 3),
        "mean_speed_xy": round(float(np.mean([r["mean_speed_xy"] for r in records])), 2),
        "mean_wall_net_disp_hu": round(float(np.mean([r["wall_total_net_disp_hu"] for r in records])), 2),
        "mean_hop_ground_wait_ticks": round(float(np.mean(waits)), 2) if waits else None,
        "recovery_time_s": round(float(np.mean(rec_times)), 3) if rec_times else 0.0,
        "worst_5pct_count": w_n,
        "worst_5pct_completion_rate": round(sum(1 for r in worst if r["completed"]) / w_n, 4),
        "worst_5pct_mean_penalized_time_s": round(float(np.mean([r["penalized_time_s"] for r in worst])), 3),
        "worst_5pct_courses": [r["course"] for r in worst],
    }


def evaluate_batch1a_benchmark(
    policy_fn,
    *,
    manifest: dict | None = None,
    partitions: tuple[str, ...] = ("known_distribution", "unseen_layout", "unstuck_eval"),
) -> dict:
    """Evaluate a policy function on the frozen Batch 1A benchmark with 60 Hz instrumentation."""
    if manifest is None:
        manifest = load_batch1a_manifest()
    else:
        validate_batch1a_manifest(manifest)

    entries = [
        e for e in (*manifest["isolated_routes"], *manifest["unstuck_scenarios"])
        if e["partition"] in partitions
    ]
    records = []
    infer_ms = []
    for entry in entries:
        bundle = build_course_from_spec(entry["spec"])
        tlim = float(bundle.route.time_limit)
        ep, ms, _, _ = rollout_episode(
            bundle,
            policy_fn,
            seed=int(entry["seed"]),
            max_decisions=int(tlim * 20) + 10,
            enable_physics_instrumentation=True,
        )
        p60 = ep["physics_60hz"]
        infer_ms.extend(ms)
        records.append({
            "course": ep["course"],
            "family": entry["family"],
            "partition": entry["partition"],
            "completed": bool(ep["completed"]),
            "fell": bool(ep["fell"]),
            "reason": str(ep["reason"]),
            "elapsed_s": float(ep["elapsed_s"]),
            "penalized_time_s": float(ep["elapsed_s"]) if ep["completed"] else tlim,
            "mean_speed_xy": float(ep["mean_speed_xy"]),
            "wall_total_net_disp_hu": float(p60["wall_total_net_disp_hu"]),
            "hop_ground_wait_mean_ticks": p60["hop_ground_wait_mean_ticks"],
            "low_speed_ratio": float(p60["low_speed_ratio"]),
            "low_speed_s": round(float(p60["low_speed_ticks"]) / 60.0, 3),
        })

    by_partition = {}
    for part in partitions:
        part_recs = [r for r in records if r["partition"] == part]
        if part_recs:
            by_partition[part] = _summarize_partition(part_recs)

    by_family = {}
    for fam in sorted({r["family"] for r in records}):
        by_family[fam] = _summarize_partition([r for r in records if r["family"] == fam])

    lat = np.asarray(infer_ms, dtype=np.float64)
    return {
        "physics_sha256": manifest["physics_sha256"],
        "suite_sha256": manifest["suite_sha256"],
        "total_evaluated": len(records),
        "dedup_unique_courses": len({r["course"] for r in records}),
        "inference_p95_ms": round(float(np.percentile(lat, 95)), 4) if len(lat) else 0.0,
        "overall": _summarize_partition(records),
        "by_partition": by_partition,
        "by_family": by_family,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Batch 1A non-training benchmark builder & evaluator.")
    parser.add_argument("--write-manifest", action="store_true", help="Write frozen batch1a_benchmark_manifest.json.")
    parser.add_argument("--checkpoint", type=Path, default=None, help="Optional .npz policy to evaluate.")
    parser.add_argument("--scripted", action="store_true", help="Evaluate scripted baseline on the benchmark.")
    parser.add_argument("--out-json", type=Path, default=None, help="Optional path to save evaluation JSON.")
    args = parser.parse_args(argv)

    if args.write_manifest:
        manifest = build_batch1a_manifest()
        validate_batch1a_manifest(manifest)
        BATCH1A_MANIFEST_PATH.write_text(
            json.dumps(manifest, indent=2, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        print(
            json.dumps(
                {
                    "manifest": str(BATCH1A_MANIFEST_PATH),
                    "isolated_count": manifest["isolated_count"],
                    "unstuck_count": manifest["unstuck_count"],
                    "suite_sha256": manifest["suite_sha256"],
                    "physics_sha256": manifest["physics_sha256"],
                },
                indent=2,
            )
        )

    if args.scripted or args.checkpoint is not None:
        manifest = load_batch1a_manifest()
        results = {}
        if args.scripted:
            t0 = time.perf_counter()
            results["scripted"] = evaluate_batch1a_benchmark(
                lambda o: scripted_pilot_policy(o, use_stim=False),
                manifest=manifest,
            )
            results["scripted"]["wall_s"] = round(time.perf_counter() - t0, 2)
        if args.checkpoint is not None:
            pol = FactorizedMLPPolicy.load_npz(args.checkpoint)
            t0 = time.perf_counter()
            results["checkpoint"] = evaluate_batch1a_benchmark(
                lambda o, p=pol: p.act(o, deterministic=True)[0],
                manifest=manifest,
            )
            results["checkpoint"]["wall_s"] = round(time.perf_counter() - t0, 2)
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
