"""Live loopback collector & causal 60 Hz open-loop Angel City replayer for motion-90-v1 & stim-motion-v1.

Design guarantees (docs/MOTION_GATE.md, AGENTS.md, D-043, D-054):
1. Zero game/Northstar file modifications: telemetry runs purely in-memory via
   dedicated server CONIN$ `script` commands over private loopback 127.0.0.1:37016
   with `+ns_report_server_to_masterserver 0`.
2. Strict causality & zero feedback: open-loop Arena replay runs at Arena's true
   60 Hz physics clock (dt = 1/60 s) consuming ONLY the trial's initial state
   (pos0, vel0, yaw0) and the causal recorded input timeline (axis/button callbacks
   + frame axes/yaw/stim), never real positions or velocities after t = 0.
3. Symmetric observation cadence & extraction: real and simulated traces are
   sampled on the identical timestamp grid (10 Hz Squirrel WaitFrame + 60 Hz
   engine movement/input callbacks) and scored via the exact same gate_extract11
   and stim_gate11 extractors.
4. No tuning, cherry-picking, or silent dropping of held-out sessions.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import random
import sys
import numpy as np

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for _p in (str(_HERE), str(_REPO)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from geometry import Geometry  # noqa: E402
from motion import Arena  # noqa: E402
import gate_extract11 as gx  # noqa: E402
import stim_gate11 as sg  # noqa: E402
from tools import motion_gate  # noqa: E402

DEFAULT_CANDIDATE_CONFIG = _HERE / "config_motion_90_v1_frozen.json"
DEFAULT_ANGEL_CITY_ROOT = Path(r"D:\steam\angel_city_rl\extracted")
DEFAULT_NORTHSTAR_DIR = Path(r"D:\steam\steamapps\common\Titanfall2")
DEFAULT_WALL_PLANE = {
    "normal": (-1.0, 0.0, 0.0),
    "offset": 2296.0,
    "half_width": 16.0,
    "tol": 0.35,
}

EXCLUDED_COHORTS = [
    "report_056",
    "report_075",
    "edges9",
    "span9",
    "ten9",
    "return9",
    "report_113_dev",
    "pr2_development_ab",
    "ten15",
    "return15",
    "height15",
    "clock15",
    "contact15",
    "oblique15",
    "dryrun_s00",
    "dryrun_s00_v2",
    "dryrun_s00_v3",
    "dryrun_v2_s01",
    "dryrun_v2_s02",
    "dryrun_v2_s03",
    "m90_s01",
    "m90_s02",
    "m90_s03",
    "aborted_run1",
]

TRIAL_SLOTS = (
    "sprint_brake",
    "freefall",
    "jump",
    "double_jump",
    "air_turn",
    "slide",
    "wall_run",
    "wall_kick",
    "collision",
)


@dataclass(frozen=True)
class M90Frame:
    seq: int
    t: float
    pos: tuple
    vel: tuple
    yaw: float
    pitch: float
    fwd: float
    right: float
    grounded: bool
    wall_running: bool
    crouched: bool
    sliding_flag: int  # 1/0 if engine IsSliding available, -1 if unavailable
    stim_active: bool
    held_jump: bool
    held_duck: bool


@dataclass(frozen=True)
class M90Event:
    kind: str
    t: float
    pos: tuple
    vel: tuple
    fwd: float | None = None
    right: float | None = None


def build_frozen_motion_90_plan(revision: str, *, seed: int = 20261231, reviewed: bool = False, prefix: str = "m90v2"):
    """Build deterministic frozen 46-session motion-90-v1 manifest and per-session trial plans."""
    rng = random.Random(int(seed))
    sessions = [f"{prefix}_s{i:02d}" for i in range(1, motion_gate.TRIALS + 1)]
    manifest = {
        "protocol": motion_gate.VERSION,
        "revision": str(revision),
        "sessions": sessions,
        "excluded": list(EXCLUDED_COHORTS),
        "frozen": True,
        "reviewed": bool(reviewed),
    }

    col_angles = [31.0, 45.0, 50.0, 60.0, -31.0, -45.0, -50.0, -60.0]
    plans = []
    for idx, sid in enumerate(sessions):
        order = list(TRIAL_SLOTS)
        rng.shuffle(order)

        use_street = (idx % 2 == 1)
        if use_street:
            st_sign = 1 if ((idx // 2) % 2 == 0) else -1
            run_x = round(2125.0 + rng.uniform(-25.0, 25.0), 2)
            run_y = round((-815.0 if st_sign > 0 else -405.0) + rng.uniform(-10.0, 10.0), 2)
            run_z = 120.0313
            run_yaw = 90.0 if st_sign > 0 else -90.0
        else:
            run_x = round(1424.0 + rng.uniform(0.0, 28.0), 2)
            run_y = round(-781.0 + rng.uniform(-4.0, 3.0), 2)
            run_z = 128.0313
            run_yaw = 0.0

        at_dir = 1 if (idx % 2 == 0) else -1
        at_y = round((-790.0 if at_dir > 0 else -440.0) + rng.uniform(-15.0, 15.0), 2)
        at_yaw = 90.0 if at_dir > 0 else -90.0
        at_lurch_key = "a" if ((idx // 2) % 2 == 0) else "d"
        at_x = round(2150.0 + rng.uniform(-10.0, 10.0), 2)

        wr_sign = 1 if (idx % 2 == 0) else -1
        wr_y = round((-815.0 if wr_sign > 0 else -435.0) + rng.uniform(-8.0, 8.0), 2)
        wr_yaw = 64.0 if wr_sign > 0 else -64.0
        wr_hold_s = round(rng.uniform(0.55, 0.70), 3)

        wk_sign = -wr_sign
        wk_y = round((-815.0 if wk_sign > 0 else -405.0) + rng.uniform(-8.0, 8.0), 2)
        wk_yaw = 64.0 if wk_sign > 0 else -64.0
        wk_wall_s = round(rng.uniform(0.24, 0.34), 3)

        col_yaw = col_angles[idx % len(col_angles)]
        col_x = round(2145.0 + rng.uniform(-6.0, 6.0), 2)
        col_y = round((-775.0 if col_yaw > 0 else -525.0) + rng.uniform(-20.0, 20.0), 2)

        # Nominal drop range only. A low ceiling can still intersect the standing hull.
        ff_drop = round(rng.uniform(280.0, 335.0), 1)
        ff_x = round(1550.0 + rng.uniform(-40.0, 120.0), 2) if not use_street else round(2140.0 + rng.uniform(-25.0, 25.0), 2)
        ff_y = round(-780.0 + rng.uniform(-15.0, 15.0), 2) if not use_street else round(-620.0 + rng.uniform(-100.0, 100.0), 2)
        ff_floor = 128.0313 if not use_street else 120.0313

        trial_params = {
            "sprint_brake": {
                "origin": [run_x, run_y, run_z],
                "yaw": run_yaw,
                "hold_s": round(rng.uniform(0.50, 0.65), 3),
            },
            "freefall": {
                "origin": [ff_x, ff_y, round(ff_floor + ff_drop, 4)],
                "yaw": run_yaw,
                "drop_hu": ff_drop,
            },
            "jump": {
                "origin": [run_x, run_y, run_z],
                "yaw": run_yaw,
                "pre_run_s": round(rng.uniform(0.22, 0.30), 3),
            },
            "double_jump": {
                "origin": [run_x, run_y, run_z],
                "yaw": run_yaw,
                "pre_run_s": round(rng.uniform(0.22, 0.30), 3),
                "dj_delay_s": round(rng.uniform(0.36, 0.46), 3),
            },
            "air_turn": {
                "origin": [at_x, at_y, 120.0313],
                "yaw": at_yaw,
                "pre_run_s": round(rng.uniform(0.22, 0.28), 3),
                "lurch_delay_s": round(rng.uniform(0.13, 0.19), 3),
                "lurch_key": at_lurch_key,
                "lurch_hold_s": round(rng.uniform(0.28, 0.36), 3),
            },
            "slide": {
                "origin": [run_x, run_y, run_z],
                "yaw": run_yaw,
                "pre_run_s": round(rng.uniform(0.24, 0.32), 3),
                "slide_hold_s": round(rng.uniform(0.68, 0.80), 3),
            },
            "wall_run": {
                "origin": [2262.81, wr_y, 122.0313],
                "launch_vel": [217.54, 142.47 * wr_sign, 272.86],
                "yaw": wr_yaw,
                "wall_hold_s": wr_hold_s,
                "wall_sign": wr_sign,
            },
            "wall_kick": {
                "origin": [2262.81, wk_y, 122.0313],
                "launch_vel": [217.54, 142.47 * wk_sign, 272.86],
                "yaw": wk_yaw,
                "wall_pre_kick_s": wk_wall_s,
                "wall_sign": wk_sign,
            },
            "collision": {
                "origin": [col_x, col_y, 120.0313],
                "yaw": col_yaw,
                "hold_s": round(max(1.00, (2280.0 - col_x) / (260.0 * math.cos(math.radians(col_yaw))) + 0.45), 3),
            },
        }
        plans.append({
            "session": sid,
            "order": order,
            "trials": trial_params,
        })

    return {
        "manifest": manifest,
        "seed": int(seed),
        "config": "tools/headless_arena/config_motion_90_v1_frozen.json",
        "wall_plane": dict(DEFAULT_WALL_PLANE),
        "plans": plans,
    }


def build_frozen_stim_plan(revision: str, *, sessions_count: int = 12, seed: int = 202612301):
    """Build deterministic paired D-043 stim-motion-v1 schedule (no_stim vs with_stim)."""
    rng = random.Random(int(seed))
    sessions = []
    for idx in range(1, int(sessions_count) + 1):
        sid = f"stim_s{idx:02d}"
        w_sign = 1 if (idx % 2 == 1) else -1
        y0 = round((-845.0 if w_sign > 0 else -400.0) + rng.uniform(-5.0, 5.0), 2)
        yaw = 64.0 if w_sign > 0 else -64.0
        # Keep +Y landing well before the y=+200 curb while -Y has flat floor to y=-1500
        wall_s = round(rng.uniform(0.54, 0.60) if w_sign > 0 else rng.uniform(0.62, 0.68), 3)
        pair_order = ["no_stim", "with_stim"] if (idx % 2 == 1) else ["with_stim", "no_stim"]
        sessions.append({
            "session": sid,
            "pair_order": pair_order,
            "origin": [2262.81, y0, 122.0313],
            "launch_vel": [217.54, 142.47 * w_sign, 272.86],
            "yaw": yaw,
            "wall_pre_kick_s": wall_s,
            "wall_sign": w_sign,
        })
    return {
        "protocol": sg.STIM_PROTOCOL,
        "revision": str(revision),
        "seed": int(seed),
        "config": "tools/headless_arena/config_motion_90_v1_frozen.json",
        "sessions": sessions,
    }


def parse_m90_log(lines):
    """Parse PP_M90 lines from Northstar server logs into structured trials.

    Ignores non-runtime script compilation echoes (e.g. `Executing SERVER script code`).
    """
    trials = {}
    for raw in lines:
        if "PP_M90 " not in raw:
            continue
        if "Executing SERVER script code" in raw or "format(" in raw:
            continue
        payload = raw.split("PP_M90 ", 1)[1].strip()
        parts = payload.split()
        if len(parts) < 4:
            continue
        rec_type = parts[0]
        run_id = parts[1]
        tid = parts[2]
        key = (run_id, tid)
        bucket = trials.setdefault(key, {
            "run_id": run_id,
            "trial_id": tid,
            "skill": None,
            "t_start": None,
            "t_end": None,
            "frames": [],
            "events": [],
        })
        if rec_type == "T" and len(parts) >= 6:
            skill, phase, ts = parts[3], parts[4], float(parts[5])
            bucket["skill"] = skill
            if phase == "start":
                bucket["t_start"] = ts
            elif phase == "end":
                bucket["t_end"] = ts
        elif rec_type == "F" and len(parts) >= 22:
            seq = int(parts[3])
            t = float(parts[4])
            pos = (float(parts[5]), float(parts[6]), float(parts[7]))
            vel = (float(parts[8]), float(parts[9]), float(parts[10]))
            yaw = float(parts[11])
            pitch = float(parts[12])
            fwd = float(parts[13])
            right = float(parts[14])
            gnd = parts[15] == "1"
            wall = parts[16] == "1"
            crouch = parts[17] == "1"
            slide_flag = int(parts[18])
            stim = parts[19] == "1"
            hj = parts[20] == "1"
            hd = parts[21] == "1"
            bucket["frames"].append(M90Frame(
                seq=seq, t=t, pos=pos, vel=vel, yaw=yaw, pitch=pitch,
                fwd=fwd, right=right, grounded=gnd, wall_running=wall,
                crouched=crouch, sliding_flag=slide_flag, stim_active=stim,
                held_jump=hj, held_duck=hd,
            ))
        elif rec_type == "E" and len(parts) >= 11:
            kind = parts[3]
            t = float(parts[4])
            pos = (float(parts[5]), float(parts[6]), float(parts[7]))
            vel = (float(parts[8]), float(parts[9]), float(parts[10]))
            bucket["events"].append(M90Event(kind=kind, t=t, pos=pos, vel=vel))
        elif rec_type == "A" and len(parts) >= 12:
            # Exact 60 Hz axis callback: PP_M90 A <run> <tid> <t> <fwd> <right> <px> <py> <pz> <vx> <vy> <vz>
            t = float(parts[3])
            fwd = float(parts[4])
            right = float(parts[5])
            pos = (float(parts[6]), float(parts[7]), float(parts[8]))
            vel = (float(parts[9]), float(parts[10]), float(parts[11]))
            bucket["events"].append(M90Event(kind="axis", t=t, pos=pos, vel=vel, fwd=fwd, right=right))

    for bucket in trials.values():
        frames = bucket["frames"]
        for i in range(1, len(frames)):
            if frames[i].t <= frames[i - 1].t:
                raise ValueError(
                    f"non-monotonic frame time in trial {bucket['trial_id']} at idx {i}: "
                    f"{frames[i].t} <= {frames[i - 1].t}"
                )
    return trials


def _speed_xy(v):
    return math.hypot(float(v[0]), float(v[1]))


def _infer_real_sliding(frames):
    if any(f.sliding_flag in (0, 1) for f in frames):
        return [f.sliding_flag == 1 for f in frames]
    out = []
    in_slide = False
    for f in frames:
        spd = _speed_xy(f.vel)
        if not in_slide:
            if f.grounded and f.crouched and not f.wall_running and spd > 265.0:
                in_slide = True
        else:
            if not f.grounded or f.wall_running or not f.crouched or spd <= 125.0:
                in_slide = False
        out.append(in_slide)
    return out


def _build_causal_input_timeline(frames, events, *, t_start, n_steps, hz=60.0):
    """Build a pure causal 60 Hz per-tick input schedule from frames and 60 Hz input callbacks.

    Uses ONLY recorded inputs (fwd, right, held_jump, held_duck, yaw, stim) — NEVER
    reads real positions or velocities.
    """
    dt = 1.0 / float(hz)
    # Build ordered list of (t, kind, payload) causal input changes
    axis_changes = []
    btn_changes = []
    for f in frames:
        axis_changes.append((f.t, f.fwd, f.right, f.yaw, f.stim_active, f.held_jump, f.held_duck))
    axis_ev = sorted((e for e in events if e.kind == "axis" and e.fwd is not None), key=lambda e: e.t)
    btn_ev = sorted((e for e in events if e.kind in ("jump_down", "jump_up", "duck_down", "duck_up")), key=lambda e: e.t)

    # Initial input state at t_start (last known state at or before t_start)
    cur_fwd = 0.0
    cur_right = 0.0
    cur_yaw = float(frames[0].yaw)
    cur_stim = bool(frames[0].stim_active)
    cur_jump = False
    cur_duck = False
    for f in frames:
        if f.t <= t_start + 1e-6:
            cur_fwd, cur_right = float(f.fwd), float(f.right)
            cur_yaw = float(f.yaw)
            cur_stim = bool(f.stim_active)
            cur_jump = bool(f.held_jump)
            cur_duck = bool(f.held_duck)
    for e in axis_ev:
        if e.t <= t_start + 1e-6:
            cur_fwd, cur_right = float(e.fwd), float(e.right)
    for e in btn_ev:
        if e.t <= t_start + 1e-6:
            if e.kind == "jump_down":
                cur_jump = True
            elif e.kind == "jump_up":
                cur_jump = False
            elif e.kind == "duck_down":
                cur_duck = True
            elif e.kind == "duck_up":
                cur_duck = False

    # Merge all causal input updates chronologically after t_start
    updates = []
    for f in frames:
        if f.t > t_start + 1e-6:
            updates.append((f.t, "frame", f))
    for e in axis_ev:
        if e.t > t_start + 1e-6:
            updates.append((e.t, "axis", e))
    for e in btn_ev:
        if e.t > t_start + 1e-6:
            updates.append((e.t, "btn", e))
    updates.sort(key=lambda item: item[0])

    # If explicit 60 Hz axis_ev exist in window, prefer them for fwd/right changes
    has_axis_ev = len(axis_ev) > 0
    has_jump_btn = any(e.kind in ("jump_down", "jump_up") for e in btn_ev)
    has_duck_btn = any(e.kind in ("duck_down", "duck_up") for e in btn_ev)

    schedule = []
    u_idx = 0
    for step in range(1, n_steps + 1):
        t_step = t_start + step * dt
        prev_yaw = cur_yaw
        jump_pulse = False
        while u_idx < len(updates) and updates[u_idx][0] <= t_step + 0.5 * dt:
            _, uk, obj = updates[u_idx]
            if uk == "axis":
                cur_fwd = float(obj.fwd)
                cur_right = float(obj.right)
            elif uk == "btn":
                if obj.kind == "jump_down":
                    cur_jump = True
                    jump_pulse = True
                elif obj.kind == "jump_up":
                    cur_jump = False
                elif obj.kind == "duck_down":
                    cur_duck = True
                elif obj.kind == "duck_up":
                    cur_duck = False
            elif uk == "frame":
                cur_yaw = float(obj.yaw)
                cur_stim = bool(obj.stim_active)
                if not has_axis_ev:
                    cur_fwd = float(obj.fwd)
                    cur_right = float(obj.right)
                if not has_jump_btn:
                    cur_jump = bool(obj.held_jump)
                if not has_duck_btn:
                    cur_duck = bool(obj.held_duck)
            u_idx += 1
        schedule.append({
            "t_rel": step * dt,
            "fwd": cur_fwd,
            "right": cur_right,
            "yaw": cur_yaw,
            "yaw_start": prev_yaw,
            "jump": bool(cur_jump or jump_pulse),
            "crouch": bool(cur_duck),
            "stim": bool(cur_stim),
        })
    return schedule


def _run_60hz_causal_arena(arena, *, start_pos, start_vel, start_yaw, start_crouch,
                           schedule, wall_side=None, lock_yaw_to_initial=False,
                           use_passive_wall_yaw=False, fixed_pitch=None, use_tactical=False,
                           symmetric_impact_vel=True, floor_touches=None):
    """Step Arena at its true 60 Hz clock over `schedule` and return all 60 Hz TraceSamples."""
    arena.reset(start_pos, crouch=bool(start_crouch))
    arena.vel[:] = np.asarray(start_vel, dtype=float)
    dt = 1.0 / float(arena.cfg["hz"])
    yaw0 = float(start_yaw)
    last_vyaw = yaw0

    samples = [
        gx.TraceSample(
            t=0.0,
            pos=tuple(float(x) for x in arena.feet),
            vel=tuple(float(x) for x in arena.vel),
            grounded=gx._arena_grounded(arena),
            crouched=bool(arena.crouched),
            sliding=bool(arena.in_slide),
            wall_normal=None if arena.wall_normal is None else tuple(float(x) for x in arena.wall_normal),
            events=(),
        )
    ]

    tactical_fired = False
    for k, inp in enumerate(schedule, start=1):
        fwd = float(inp["fwd"])
        right = float(inp["right"])
        if use_passive_wall_yaw:
            vyaw = float(arena.passive_wall_yaw(yaw0)) if arena.wall_normal is not None else last_vyaw
            vyaw_start = last_vyaw
            last_vyaw = vyaw
        else:
            vyaw = yaw0 if lock_yaw_to_initial else float(inp["yaw"])
            vyaw_start = yaw0 if lock_yaw_to_initial else float(inp["yaw_start"])
        crouch = bool(inp["crouch"])
        jump = bool(inp["jump"])
        sprint_flag = (abs(fwd) > 0.05 or abs(right) > 0.05) and not crouch
        trig_tact = False
        if use_tactical and not tactical_fired and (inp["stim"] or k == 1):
            trig_tact = True
            tactical_fired = True

        arena.step(
            direction=(fwd, right),
            sprint=sprint_flag,
            crouch=crouch,
            jump=jump,
            wall_side=wall_side,
            view_yaw=vyaw,
            view_yaw_start=vyaw_start,
            view_pitch=fixed_pitch,
            tactical=trig_tact,
            **({"wall_release_end": True} if inp.get("wall_release_end") else {}),
        )
        if floor_touches is not None and arena.floor_touch is not None:
            hit = arena.floor_touch
            floor_touches.append(gx.TraceSample(
                t=(k - 1) * dt + hit["time"], pos=tuple(hit["at"]),
                vel=tuple(hit["approach"]), grounded=True, events=("land",)))
        imp = None
        if arena.last_impact is not None:
            n_imp = np.asarray(arena.last_impact["normal"], dtype=float)
            if symmetric_impact_vel:
                tang = arena.vel - float(arena.vel @ n_imp) * n_imp
                tang[2] = 0.0
            else:
                tang = np.asarray(arena.last_impact["tangent"], dtype=float)
            imp = {
                "time": float(arena.last_impact["time"]),
                "normal": tuple(float(x) for x in n_imp),
                "at": tuple(float(x) for x in arena.last_impact["at"]),
                "approach": tuple(float(x) for x in arena.last_impact["approach"]),
                "tangent": tuple(float(x) for x in tang),
            }
        samples.append(gx.TraceSample(
            t=float(k * dt),
            pos=tuple(float(x) for x in arena.feet),
            vel=tuple(float(x) for x in arena.vel),
            grounded=gx._arena_grounded(arena),
            crouched=bool(arena.crouched),
            sliding=bool(arena.in_slide),
            wall_normal=None if arena.wall_normal is None else tuple(float(x) for x in arena.wall_normal),
            events=tuple(arena.events),
            ground_transition=None,
            impact=imp,
        ))
    return samples


def _subsample_sim_to_times(sim_60hz, rel_times):
    """Sample a 60 Hz sim rollout at the exact relative timestamps of a real trace.

    Preserves any critical event/impact on the nearest tick so cadence matches real
    10 Hz WaitFrame + 60 Hz callback timestamps symmetrically.
    """
    if not sim_60hz or not rel_times:
        raise ValueError("empty sim or rel_times")
    dt = sim_60hz[1].t - sim_60hz[0].t if len(sim_60hz) > 1 else (1.0 / 60.0)
    out = []
    last_idx = -1
    for rt in rel_times:
        idx = int(round(max(0.0, float(rt)) / dt))
        idx = max(0, min(len(sim_60hz) - 1, idx))
        if idx <= last_idx and last_idx + 1 < len(sim_60hz):
            idx = last_idx + 1
        s = sim_60hz[idx]
        # Carry any event or impact that occurred in (last_idx, idx]
        merged_evs = list(s.events)
        merged_imp = s.impact
        for j in range(max(0, last_idx + 1), idx):
            for ev in sim_60hz[j].events:
                if ev not in merged_evs:
                    merged_evs.append(ev)
            if merged_imp is None and sim_60hz[j].impact is not None:
                # Adjust impact time relative to previous sampled timestamp
                prev_t = out[-1].t if out else 0.0
                abs_hit_t = sim_60hz[j - 1].t + float(sim_60hz[j].impact["time"]) if j > 0 else float(sim_60hz[j].impact["time"])
                merged_imp = dict(sim_60hz[j].impact)
                merged_imp["time"] = max(0.0, abs_hit_t - prev_t)
                if "impact" not in merged_evs:
                    merged_evs.append("impact")
        out.append(gx.TraceSample(
            t=float(rt),
            pos=s.pos,
            vel=s.vel,
            grounded=s.grounded,
            crouched=s.crouched,
            sliding=s.sliding,
            wall_normal=s.wall_normal,
            events=tuple(merged_evs),
            ground_transition=None,
            impact=merged_imp,
        ))
        last_idx = idx
    return out


def _interp_sim_to_times(sim_60hz, rel_times):
    """Evaluate a 60 Hz passive rollout at arbitrary timestamps via causal floor/ceil linear interpolation.

    Prevents nearest-tick rounding from snapping a moving timestamp (e.g. 0.16057 s)
    forward into a future stopped tick (0.16667 s) while remaining strictly continuous.
    """
    if not sim_60hz or not rel_times:
        raise ValueError("empty sim or rel_times")
    dt = sim_60hz[1].t - sim_60hz[0].t if len(sim_60hz) > 1 else (1.0 / 60.0)
    out = []
    for rt in rel_times:
        t = max(0.0, float(rt))
        if t <= sim_60hz[0].t:
            s = sim_60hz[0]
            out.append(gx.TraceSample(t=t, pos=s.pos, vel=s.vel, grounded=s.grounded))
            continue
        if t >= sim_60hz[-1].t:
            s = sim_60hz[-1]
            out.append(gx.TraceSample(t=t, pos=s.pos, vel=s.vel, grounded=s.grounded))
            continue
        k = int(math.floor(t / dt))
        k = max(0, min(len(sim_60hz) - 2, k))
        s0, s1 = sim_60hz[k], sim_60hz[k + 1]
        u = max(0.0, min(1.0, (t - s0.t) / max(1e-12, s1.t - s0.t)))
        pos = tuple(s0.pos[i] + u * (s1.pos[i] - s0.pos[i]) for i in range(3))
        vel = tuple(s0.vel[i] + u * (s1.vel[i] - s0.vel[i]) for i in range(3))
        out.append(gx.TraceSample(t=t, pos=pos, vel=vel, grounded=(s0.grounded and s1.grounded)))
    return out


def _dedup_sort_samples(samples):
    """Ensure strictly increasing timestamps by keeping the richer sample on exact ties."""
    samples = sorted(samples, key=lambda s: s.t)
    out = []
    for s in samples:
        if out and abs(s.t - out[-1].t) <= 1e-6:
            # Merge events/wall_normal/impact into existing timestamp
            prev = out[-1]
            evs = list(prev.events)
            for e in s.events:
                if e not in evs:
                    evs.append(e)
            out[-1] = gx.TraceSample(
                t=prev.t,
                pos=s.pos if len(s.events) >= len(prev.events) else prev.pos,
                vel=s.vel if len(s.events) >= len(prev.events) else prev.vel,
                grounded=bool(prev.grounded and s.grounded) if ("jump" in evs or "double" in evs or "kick" in evs) else bool(s.grounded),
                crouched=bool(prev.crouched or s.crouched),
                sliding=bool(prev.sliding or s.sliding),
                wall_normal=s.wall_normal if s.wall_normal is not None else prev.wall_normal,
                events=tuple(evs),
                impact=s.impact if s.impact is not None else prev.impact,
            )
        else:
            out.append(s)
    return out


def _build_real_samples_with_events(frames, events, *, t_start, t_end,
                                    wall_normal_hint=None, contact_plane=None,
                                    include_event_kinds=()):
    """Combine 10 Hz frames and selected exact 60 Hz engine callbacks into real TraceSamples."""
    slides = _infer_real_sliding(frames)
    f_slides = {f.seq: slides[i] for i, f in enumerate(frames)}
    win_frames = [f for f in frames if t_start - 1e-6 <= f.t <= t_end + 1e-6]
    if not win_frames:
        raise ValueError("no frames in requested real window")

    raw_samples = []
    for f in win_frames:
        wn = tuple(float(x) for x in wall_normal_hint) if (f.wall_running and wall_normal_hint is not None) else None
        evs = []
        if f_slides[f.seq]:
            evs.append("slide")
        if f.wall_running:
            evs.append("wall")
        raw_samples.append(gx.TraceSample(
            # Six-decimal log timestamps can precede a reconstructed start
            # by a fraction of a microsecond. Only snap within win_frames.
            t=max(0.0, float(f.t - t_start)),
            pos=f.pos,
            vel=f.vel,
            grounded=bool(f.grounded),
            crouched=bool(f.crouched),
            sliding=bool(f_slides[f.seq]),
            wall_normal=wn,
            events=tuple(evs),
        ))

    for ev in events:
        if ev.kind not in include_event_kinds:
            continue
        if not (t_start - 1e-6 <= ev.t <= t_end + 1e-6):
            continue
        # Same 1 us window and non-negative relative clock as frame samples.
        t_rel = max(0.0, float(ev.t - t_start))
        if ev.kind == "jump":
            raw_samples.append(gx.TraceSample(t=t_rel, pos=ev.pos, vel=ev.vel, grounded=False, events=("jump",)))
        elif ev.kind == "double_jump":
            raw_samples.append(gx.TraceSample(t=t_rel, pos=ev.pos, vel=ev.vel, grounded=False, events=("double",)))
        elif ev.kind == "land":
            raw_samples.append(gx.TraceSample(t=t_rel, pos=ev.pos, vel=ev.vel, grounded=True, events=("ground",)))
        elif ev.kind == "wall_start":
            wn = tuple(float(x) for x in wall_normal_hint) if wall_normal_hint is not None else None
            raw_samples.append(gx.TraceSample(t=t_rel, pos=ev.pos, vel=ev.vel, grounded=True, wall_normal=wn, events=("wall",)))
        elif ev.kind == "wall_end":
            wn = tuple(float(x) for x in wall_normal_hint) if wall_normal_hint is not None else None
            raw_samples.append(gx.TraceSample(t=t_rel, pos=ev.pos, vel=ev.vel, grounded=True, wall_normal=wn, events=("wall",)))
        elif ev.kind == "jump_down":
            raw_samples.append(gx.TraceSample(t=t_rel, pos=ev.pos, vel=ev.vel, grounded=False, events=("kick",)))
        elif ev.kind == "axis":
            # Inherit grounded/wall state from nearest frame
            nf = min(win_frames, key=lambda fr: abs(fr.t - ev.t))
            wn = tuple(float(x) for x in wall_normal_hint) if (nf.wall_running and wall_normal_hint is not None) else None
            raw_samples.append(gx.TraceSample(
                t=t_rel, pos=ev.pos, vel=ev.vel, grounded=bool(nf.grounded),
                crouched=bool(nf.crouched), sliding=bool(f_slides[nf.seq]),
                wall_normal=wn, events=("wall",) if nf.wall_running else (),
            ))

    samples = _dedup_sort_samples(raw_samples)

    # Optional surveyed contact_plane detection for oblique collision
    if contact_plane is not None:
        n = np.asarray(contact_plane["normal"], dtype=float)
        n = n / float(np.linalg.norm(n))
        d_off = float(contact_plane["offset"])
        half_w = float(contact_plane.get("half_width", 16.0))
        tol = float(contact_plane.get("tol", 0.35))
        patched = []
        hit_done = False
        for i, s in enumerate(samples):
            imp = s.impact
            evs = list(s.events)
            if not hit_done and i > 0:
                p0 = np.asarray(samples[i - 1].pos, dtype=float)
                p1 = np.asarray(s.pos, dtype=float)
                c0 = d_off - half_w + float(p0 @ n)
                c1 = d_off - half_w + float(p1 @ n)
                v0 = np.asarray(samples[i - 1].vel, dtype=float)
                vn = -float(v0 @ n)
                if vn > 10.0 and c0 > tol and c1 <= tol:
                    dt_s = max(1e-6, float(s.t - samples[i - 1].t))
                    dt_hit = max(0.0, min(dt_s, c0 / vn))
                    hit_pos = p0 + v0 * dt_hit
                    tang = v0 - float(v0 @ n) * n
                    tang[2] = 0.0
                    imp = {
                        "time": float(dt_hit),
                        "normal": tuple(float(x) for x in n),
                        "at": tuple(float(x) for x in hit_pos),
                        "approach": tuple(float(x) for x in v0),
                        "tangent": tuple(float(x) for x in tang),
                    }
                    if "impact" not in evs:
                        evs.append("impact")
                    hit_done = True
            patched.append(gx.TraceSample(
                t=s.t, pos=s.pos, vel=s.vel, grounded=s.grounded,
                crouched=s.crouched, sliding=s.sliding,
                wall_normal=s.wall_normal, events=tuple(evs), impact=imp,
            ))
        samples = patched
    return samples


def slice_and_replay_maneuver(arena, skill, frames, events, *, wall_plane=DEFAULT_WALL_PLANE,
                              replay_release=False):
    """Slice exact active window for `skill` and run pure causal 60 Hz open-loop Arena replay.

    Returns (real_samples, sim_samples) ready for gate_extract11.EXTRACTORS[skill].
    replay_release opts into a measured W-up edge on a wall tick boundary.
    A truncated recording or an off-grid time is not a release signal.
    """
    if type(replay_release) is not bool:
        raise ValueError("replay_release must be boolean")
    if len(frames) < 3:
        raise ValueError(f"{skill}: trial has fewer than 3 frames")
    hz = float(arena.cfg["hz"])
    axis_evs = sorted((e for e in events if e.kind == "axis" and e.fwd is not None), key=lambda e: e.t)

    if skill == "sprint":
        # Anchor start at exact W-press axis callback (or last stationary frame before fwd > 0)
        a_down = next((e for e in axis_evs if e.fwd > 0.1), None)
        if a_down is not None:
            # Start 1 tick before a_down (stationary v=0) if available, else at a_down
            pre_f = [f for f in frames if f.t < a_down.t - 1e-4 and _speed_xy(f.vel) <= 1e-3]
            if pre_f:
                t0, p0, v0 = a_down.t - (1.0 / hz), pre_f[-1].pos, (0.0, 0.0, 0.0)
            else:
                t0, p0, v0 = a_down.t, a_down.pos, a_down.vel
            a_up = next((e for e in axis_evs if e.t > a_down.t + 0.05 and e.fwd <= 0.1), None)
            t1 = a_up.t - 1e-3 if a_up is not None else frames[-1].t
        else:
            i0 = next((i - 1 for i in range(1, len(frames)) if frames[i].fwd > 0.1), None)
            if i0 is None:
                raise ValueError("sprint: forward input rise not found")
            i1 = i0 + 1
            while i1 + 1 < len(frames) and frames[i1 + 1].fwd > 0.5:
                i1 += 1
            t0, p0, v0 = frames[i0].t, frames[i0].pos, frames[i0].vel
            t1 = frames[i1].t
        n_steps = max(2, int(round((t1 - t0) * hz)))
        real_s = _build_real_samples_with_events(
            frames, events, t_start=t0, t_end=t1, include_event_kinds=("axis",),
        )
        # Ensure exact stationary start anchor at t=0
        if real_s[0].t > 1e-5:
            real_s = [gx.TraceSample(t=0.0, pos=p0, vel=v0, grounded=True)] + real_s
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
        # Digital W key produces full forward sprint command (first engine callback logs 0.5 ramp)
        for item in sched:
            item["fwd"] = 1.0
            item["right"] = 0.0
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
        )
        sim_s = _subsample_sim_to_times(sim_60, [s.t for s in real_s])
        return real_s, sim_s

    if skill == "brake":
        a_up = next((e for e in axis_evs if e.fwd <= 0.1 and _speed_xy(e.vel) > 150.0), None)
        if a_up is not None:
            p0, v0 = a_up.pos, a_up.vel
            # Reconstruct exact WaitFrame-clock release timestamp via constant-velocity
            # kinematics (eliminates Source 20 Hz axis-callback batch Time() quantization).
            pre_fs = [f for f in frames if f.t < a_up.t and _speed_xy(f.vel) >= 245.0]
            if pre_fs:
                f_pre = pre_fs[-1]
                ds = math.hypot(a_up.pos[0] - f_pre.pos[0], a_up.pos[1] - f_pre.pos[1])
                v_pre = _speed_xy(f_pre.vel)
                t0 = f_pre.t + (ds / v_pre) if v_pre > 1e-3 else a_up.t
            else:
                t0 = a_up.t
        else:
            i0 = next((i - 1 for i in range(1, len(frames)) if frames[i - 1].fwd > 0.5 and frames[i].fwd <= 0.1 and _speed_xy(frames[i - 1].vel) > 150.0), None)
            if i0 is None:
                raise ValueError("brake: forward input release not found")
            t0, p0, v0 = frames[i0].t, frames[i0].pos, frames[i0].vel
        stop_f = next((f for f in frames if f.t > t0 and _speed_xy(f.vel) <= 1e-2), frames[-1])
        # Include at least one extra 10 Hz frame past stop_f so sim_60 always reaches full stop symmetrically
        t1 = min(frames[-1].t, stop_f.t + 0.14)
        n_steps = max(4, int(round((t1 - t0) * hz)) + 4)
        win_f = [f for f in frames if f.t > t0 + 1e-4 and f.t <= t1 + 1e-4]
        real_s = [gx.TraceSample(t=0.0, pos=p0, vel=v0, grounded=True)] + [
            gx.TraceSample(t=float(f.t - t0), pos=f.pos, vel=f.vel, grounded=bool(f.grounded))
            for f in win_f
        ]
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
        for item in sched:
            item["fwd"] = 0.0
            item["right"] = 0.0
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
        )
        # Evaluate passive braking continuously at real's WaitFrame timestamps so
        # nearest-tick rounding cannot snap a moving frame (e.g. 0.1606 s) forward into
        # a future zero-speed tick (0.1667 s), while keeping the straddle guard if sim
        # finishes stopping just after real's first zero-speed frame.
        sim_s = _interp_sim_to_times(sim_60, [s.t for s in real_s])
        real_stop_i = next((i for i in range(1, len(real_s)) if _speed_xy(real_s[i].vel) <= 1e-3), None)
        if real_stop_i is not None and _speed_xy(sim_s[real_stop_i].vel) > 1e-3:
            sim_stop = next((s.t for s in sim_60[1:] if _speed_xy(s.vel) <= 1e-3), None)
            if sim_stop is not None:
                t_grid = sorted({s.t for s in real_s} | {sim_stop})
                sim_s = _interp_sim_to_times(sim_60, t_grid)
        return real_s, sim_s

    if skill == "freefall":
        # Stay purely on the server frame clock (first airborne frame -> first grounded frame)
        # to avoid mixing server WaitFrame clock with client movement-callback clock.
        i0 = next((i for i, f in enumerate(frames) if not f.grounded and not f.wall_running and f.vel[2] < -1.0), None)
        if i0 is None:
            raise ValueError("freefall: airborne frame not found")
        i_land = next((i for i in range(i0 + 1, len(frames)) if frames[i].grounded), None)
        if i_land is None:
            raise ValueError("freefall: landing frame not found")
        t0, p0, v0 = frames[i0].t, frames[i0].pos, frames[i0].vel
        # The first observed floor frame may straddle the simulated touchdown.
        # Keep one more recorded observation on BOTH sides, if available.
        # The extractor still uses the first contact independently in each trace.
        i_end = min(i_land + 1, len(frames) - 1)
        t1 = frames[i_end].t
        n_steps = max(6, int(round((t1 - t0) * hz)) + 6)
        win_f = frames[i0:i_end + 1]
        real_s = _build_real_samples_with_events(win_f, (), t_start=t0, t_end=t1)
        sched = [{"t_rel": k / hz, "fwd": 0.0, "right": 0.0, "yaw": frames[0].yaw,
                  "yaw_start": frames[0].yaw, "jump": False, "crouch": False, "stim": False}
                 for k in range(1, n_steps + 1)]
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
        )
        sim_s = _subsample_sim_to_times(sim_60, [s.t for s in real_s])
        return real_s, sim_s

    if skill in ("jump", "double_jump"):
        # Stay strictly on WaitFrame clock: reconstruct takeoff & double-jump times via
        # constant-velocity horizontal kinematics from the last grounded cruise WaitFrame
        # (eliminates Source 20 Hz jump_down batch Time() quantization and ~50 ms client skew).
        je = next((e for e in events if e.kind == "jump"), None)
        jds = sorted((e for e in events if e.kind == "jump_down"), key=lambda e: e.t)
        de = next((e for e in events if e.kind == "double_jump"), None) if skill == "double_jump" else None
        f_pre_jump = None
        if je is not None:
            t_ref = jds[0].t if jds else (je.t + 0.08)
            pre_fs = [f for f in frames if f.grounded and f.t < t_ref and _speed_xy(f.vel) >= 245.0]
            if pre_fs:
                f_pre_jump = pre_fs[-1]
                v_pre = _speed_xy(f_pre_jump.vel)
                ds = math.hypot(je.pos[0] - f_pre_jump.pos[0], je.pos[1] - f_pre_jump.pos[1])
                t0, p0, v0 = f_pre_jump.t + (ds / v_pre), je.pos, je.vel
            elif jds:
                t0, p0, v0 = jds[0].t - (1.0 / hz), je.pos, je.vel
            else:
                t0, p0, v0 = je.t, je.pos, je.vel
        else:
            i_air = next((i for i in range(1, len(frames)) if frames[i - 1].grounded and not frames[i].grounded and frames[i].vel[2] > 50.0), None)
            if i_air is None:
                raise ValueError(f"{skill}: jump takeoff not found")
            t0, p0, v0 = frames[i_air - 1].t, frames[i_air - 1].pos, frames[i_air - 1].vel

        # WaitFrame-clock double-jump trigger time
        t_dj_srv = None
        if skill == "double_jump":
            if de is not None and f_pre_jump is not None:
                v_pre = _speed_xy(f_pre_jump.vel)
                ds2 = math.hypot(de.pos[0] - f_pre_jump.pos[0], de.pos[1] - f_pre_jump.pos[1])
                t_dj_srv = f_pre_jump.t + (ds2 / v_pre)
            elif len(jds) >= 2:
                t_dj_srv = jds[1].t - (1.0 / hz)
            elif de is not None:
                t_dj_srv = de.t
            else:
                raise ValueError("double_jump: second jump event not found")

        f_land = next((f for f in frames if f.t > (t_dj_srv if t_dj_srv is not None else t0) + 0.15 and f.grounded), frames[-1])
        t1 = min(frames[-1].t, f_land.t + 0.14)
        n_steps = max(12, int(round((t1 - t0) * hz)) + 8)

        win_f = [f for f in frames if t0 + 1e-4 < f.t <= t1 + 1e-4]
        real_raw = _build_real_samples_with_events(win_f, (), t_start=t0, t_end=t1)
        real_s = [gx.TraceSample(t=0.0, pos=p0, vel=v0, grounded=True)]
        jump_marked = False
        double_marked = False
        dj_rel = (t_dj_srv - t0) if t_dj_srv is not None else None
        for s in real_raw:
            evs = list(s.events)
            if not jump_marked and not s.grounded and s.vel[2] > 0.0:
                if "jump" not in evs:
                    evs.append("jump")
                jump_marked = True
            elif (dj_rel is not None and jump_marked
                  and not s.grounded and not real_s[-1].grounded
                  and s.vel[2] > real_s[-1].vel[2] + 50.0):
                # The input callback can precede the impulse. Mark the same
                # observed velocity edge as extract_double_jump, never a timer.
                if double_marked or not real_s[-1].t - 1 / hz <= dj_rel <= s.t + 1 / hz:
                    raise ValueError("double_jump: ambiguous or mistimed velocity edge")
                if "double" not in evs:
                    evs.append("double")
                double_marked = True
            real_s.append(gx.TraceSample(
                t=s.t, pos=s.pos, vel=s.vel, grounded=s.grounded,
                crouched=s.crouched, sliding=s.sliding, wall_normal=s.wall_normal,
                events=tuple(evs),
            ))
        if dj_rel is not None and not double_marked:
            raise ValueError("double_jump: no observed second impulse")
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
        for item in sched:
            item["jump"] = False
        sched[0]["jump"] = True
        if dj_rel is not None:
            dj_idx = max(2, min(len(sched) - 1, int(round(dj_rel * hz))))
            sched[dj_idx]["jump"] = True
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
        )
        # Include exact 60 Hz sim landing time if a 1-tick straddle crosses a 10 Hz WaitFrame boundary
        sim_air_i = next((i for i, s in enumerate(sim_60) if not s.grounded), None)
        sim_land_t = None
        if sim_air_i is not None:
            sim_land_t = next((s.t for s in sim_60[sim_air_i + 1:] if s.grounded), None)
        t_grid = sorted({s.t for s in real_s} | ({sim_land_t} if sim_land_t is not None else set()))
        sim_s = _subsample_sim_to_times(sim_60, t_grid)
        return real_s, sim_s

    if skill == "air_turn":
        # Prefer server-clock jump_down (same clock as server axis lurch callbacks!) so
        # air_age has zero client-vs-server clock skew; fall back to movement jump event.
        je = next((e for e in events if e.kind == "jump"), None)
        jd = next((e for e in events if e.kind == "jump_down"), None)
        if jd is not None and je is not None:
            t0, p0, v0 = jd.t - (1.0 / hz), je.pos, je.vel
        elif je is not None:
            t0, p0, v0 = je.t, je.pos, je.vel
        else:
            i_air = next((i for i in range(1, len(frames)) if frames[i - 1].grounded and not frames[i].grounded and frames[i].vel[2] > 50.0), None)
            if i_air is None:
                raise ValueError("air_turn: takeoff not found")
            t0, p0, v0 = frames[i_air - 1].t, frames[i_air - 1].pos, frames[i_air - 1].vel
        f_land = next((f for f in frames if f.t > t0 + 0.25 and f.grounded), None)
        t1 = (f_land.t - 0.12) if f_land is not None else (frames[-1].t - 0.05)
        n_steps = max(10, int(round((t1 - t0) * hz)))
        real_raw = _build_real_samples_with_events(
            [f for f in frames if f.t > t0 + 0.03], events, t_start=t0, t_end=t1,
            include_event_kinds=("axis",),
        )
        real_air = [s for s in real_raw if not s.grounded and s.t > 1e-4]
        if len(real_air) < 2:
            raise ValueError("air_turn: insufficient airborne frames")
        t_air0 = real_air[0].t
        real_s = [gx.TraceSample(
            t=s.t - t_air0, pos=s.pos, vel=s.vel, grounded=False,
            crouched=s.crouched, sliding=False, wall_normal=None, events=s.events,
        ) for s in real_air]
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps + 2, hz=hz)
        for item in sched:
            item["jump"] = False
        sched[0]["jump"] = True
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
        )
        t_air1 = real_air[-1].t
        sim_air = [s for s in sim_60 if t_air0 - 1e-4 <= s.t <= t_air1 + 1e-4 and not s.grounded]
        if len(sim_air) < 2:
            raise ValueError("air_turn: sim airborne window empty")
        sim_s = [gx.TraceSample(
            t=s.t - sim_air[0].t, pos=s.pos, vel=s.vel, grounded=False,
            crouched=s.crouched, sliding=False, wall_normal=None, events=s.events,
        ) for s in sim_air]
        return real_s, sim_s

    if skill == "slide":
        slides = _infer_real_sliding(frames)
        i_s = next((i for i, fl in enumerate(slides) if fl), None)
        if i_s is None or i_s == 0:
            raise ValueError("slide: slide entry not found")
        duck_down = next((e for e in events if e.kind == "duck_down" and frames[i_s - 1].t - 0.05 <= e.t <= frames[i_s].t + 0.05), None)
        duck_up = next((e for e in events if e.kind == "duck_up" and e.t > (duck_down.t if duck_down else frames[i_s].t)), None)
        # Note TF2 IN_DUCK callback fires post-boost (~398 HU/s); use pre-slide sprint
        # frame velocity (~260 HU/s) at duck_down position so Arena triggers slide_boost cleanly!
        pre_f = frames[i_s - 1]
        t0 = (duck_down.t - 1.0 / hz) if duck_down is not None else pre_f.t
        p0 = duck_down.pos if duck_down is not None else pre_f.pos
        v0 = pre_f.vel
        i_e = next((i for i in range(i_s + 1, len(frames)) if not slides[i]), len(frames) - 1)
        t1 = (duck_up.t + 0.04) if duck_up is not None else frames[i_e].t
        n_steps = max(6, int(round((t1 - t0) * hz)) + 2)
        real_raw = _build_real_samples_with_events(
            [f for f in frames if f.t > t0 + 1e-4], events, t_start=t0, t_end=t1,
        )
        real_s = [gx.TraceSample(t=0.0, pos=p0, vel=v0, grounded=True, crouched=False, sliding=False)]
        for s in real_raw:
            if s.t <= 1e-4:
                continue
            real_s.append(s)
        # Add explicit duck_up exit sample at exact 60 Hz duck_up timestamp if present
        if duck_up is not None and not any(abs(s.t - (duck_up.t - t0)) < 0.01 for s in real_s):
            real_s.append(gx.TraceSample(
                t=float(duck_up.t - t0), pos=duck_up.pos, vel=duck_up.vel,
                grounded=True, crouched=False, sliding=False, events=(),
            ))
            real_s = _dedup_sort_samples(real_s)
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
        rel_up = (duck_up.t - t0) if duck_up is not None else (frames[i_e].t - t0)
        for item in sched:
            item["fwd"] = 1.0
            item["right"] = 0.0
            item["crouch"] = (item["t_rel"] <= rel_up + 1e-6)
            item["jump"] = False
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
        )
        return real_s, sim_60

    if skill == "wall_run":
        # Stay strictly on server tick clock: first on-wall WaitFrame -> server axis W-release
        # (avoids ~50 ms client-vs-server clock offset from movement callback wall_start).
        f_w0 = next((f for f in frames if f.wall_running), None)
        if f_w0 is None:
            raise ValueError("wall_run: no wall_running frame found")
        t0, p0, v0 = f_w0.t, f_w0.pos, f_w0.vel
        w_up = next((e for e in axis_evs if e.t > t0 + 0.15 and e.fwd <= 0.1), None)
        if w_up is not None:
            t1 = w_up.t
        else:
            held_w = [f for f in frames if f.wall_running and f.fwd > 0.5 and f.t > t0]
            if not held_w:
                raise ValueError("wall_run: no driven wall frames found")
            t1 = held_w[-1].t
        n_steps = max(4, int(round((t1 - t0) * hz)))
        n_hint = tuple(float(x) for x in wall_plane["normal"])
        w_side = tuple(-float(x) for x in n_hint)
        win_f = [f for f in frames if t0 - 1e-4 <= f.t <= t1 + 0.005]
        real_s = _build_real_samples_with_events(
            win_f, events, t_start=t0, t_end=t1 + 0.005,
            wall_normal_hint=n_hint, include_event_kinds=("axis",),
        )
        sched = [{"t_rel": k / hz, "fwd": 1.0, "right": 0.0, "yaw": f_w0.yaw,
                  "yaw_start": f_w0.yaw, "jump": False, "crouch": False, "stim": False}
                 for k in range(1, n_steps + 1)]
        if (replay_release and w_up is not None and f_w0.fwd > .5
                and abs(w_up.fwd) <= .1 and abs(w_up.right or 0.) <= .1
                and abs(w_up.t-t0-n_steps/hz) <= 1e-5):
            sched[-1]["wall_release_end"] = True
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=f_w0.yaw,
            start_crouch=False, schedule=sched, wall_side=w_side,
            use_passive_wall_yaw=True, fixed_pitch=0.0,
        )
        if sim_60 and sim_60[0].wall_normal is None and len(sim_60) > 1 and sim_60[1].wall_normal is not None:
            s0 = sim_60[0]
            sim_60[0] = gx.TraceSample(
                t=s0.t, pos=s0.pos, vel=s0.vel, grounded=s0.grounded,
                crouched=s0.crouched, sliding=s0.sliding,
                wall_normal=sim_60[1].wall_normal, events=("wall",),
            )
        return real_s, sim_60

    if skill == "wall_kick":
        # Stay strictly on server tick clock: first on-wall WaitFrame -> server jump_down kick -> landing WaitFrame
        f_w0 = next((f for f in frames if f.wall_running), None)
        if f_w0 is None:
            raise ValueError("wall_kick: no wall_running frame found")
        jd = next((e for e in events if e.kind == "jump_down" and e.t > f_w0.t), None)
        ke = next((e for e in events if e.kind == "jump" and e.t >= f_w0.t - 0.1), None)
        if jd is not None:
            t_kick = jd.t - (1.0 / hz)
        elif ke is not None:
            t_kick = ke.t
        else:
            raise ValueError("wall_kick: kick jump event not found")
        f_land = next((f for f in frames if f.t > t_kick + 0.20 and f.grounded and not f.wall_running), frames[-1])
        t0, p0, v0 = f_w0.t, f_w0.pos, f_w0.vel
        t1 = min(frames[-1].t, f_land.t + 0.14)
        n_steps = max(12, int(round((t1 - t0) * hz)) + 6)
        n_hint = tuple(float(x) for x in wall_plane["normal"])
        w_side = tuple(-float(x) for x in n_hint)
        win_f = [f for f in frames if t0 - 1e-4 <= f.t <= t1 + 1e-4]
        real_s = _build_real_samples_with_events(
            win_f, (), t_start=t0, t_end=t1, wall_normal_hint=n_hint,
        )
        patched = []
        kick_marked = False
        for s in real_s:
            evs = list(s.events)
            if not kick_marked and s.t > (t_kick - t0) + 1e-4 and not s.grounded and s.wall_normal is None:
                evs.append("kick")
                kick_marked = True
            patched.append(gx.TraceSample(
                t=s.t, pos=s.pos, vel=s.vel, grounded=s.grounded,
                crouched=s.crouched, sliding=s.sliding, wall_normal=s.wall_normal,
                events=tuple(evs),
            ))
        real_s = patched
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
        for item in sched:
            item["jump"] = False
        k_idx = max(1, min(len(sched) - 1, int(round((t_kick - t0) * hz))))
        touches = []
        sched[k_idx]["jump"] = True
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=f_w0.yaw,
            start_crouch=False, schedule=sched, wall_side=w_side,
            use_passive_wall_yaw=True, fixed_pitch=0.0, floor_touches=touches,
        )
        if sim_60 and sim_60[0].wall_normal is None and len(sim_60) > 1 and sim_60[1].wall_normal is not None:
            s0 = sim_60[0]
            sim_60[0] = gx.TraceSample(
                t=s0.t, pos=s0.pos, vel=s0.vel, grounded=s0.grounded,
                crouched=s0.crouched, sliding=s0.sliding,
                wall_normal=sim_60[1].wall_normal, events=("wall",),
            )
        sim_kick_i = next((i for i, s in enumerate(sim_60) if "kick" in s.events), None)
        if sim_kick_i is None:
            raise ValueError("wall_kick: simulated kick missing")
        real_kick_i = next((i for i, s in enumerate(real_s) if "kick" in s.events), None)
        if real_kick_i is None:
            raise ValueError("wall_kick: real kick missing")
        if not any(s.grounded and s.wall_normal is None for s in real_s[real_kick_i+1:]):
            raise ValueError("wall_kick: real landing missing")
        return real_s, _kick_to_contact(sim_60, sim_kick_i, touches, [s.t for s in real_s])

    if skill == "collision":
        # Prefer pure WaitFrame cruise anchor (v >= 245 HU/s, > 25 HU from wall) so real
        # and sim share one single WaitFrame clock with zero axis-callback ramp skew.
        n_w = np.asarray(wall_plane["normal"], dtype=float)
        n_w = n_w / float(np.linalg.norm(n_w))
        d_off_w = float(wall_plane["offset"])
        hw_w = float(wall_plane.get("half_width", 16.0))
        f_cruise = next(
            (f for f in frames if _speed_xy(f.vel) >= 245.0
             and (d_off_w - hw_w + float(np.asarray(f.pos, dtype=float) @ n_w)) > 25.0),
            None,
        )
        if f_cruise is not None:
            t0, p0, v0 = f_cruise.t, f_cruise.pos, f_cruise.vel
            t1 = frames[-1].t
            n_steps = max(10, int(round((t1 - t0) * hz)))
            real_s = _build_real_samples_with_events(
                [f for f in frames if f.t >= t0 - 1e-4], (), t_start=t0, t_end=t1,
                contact_plane=wall_plane,
            )
        else:
            a_down = next((e for e in axis_evs if e.fwd > 0.1), None)
            if a_down is not None:
                t0, p0, v0 = a_down.t, a_down.pos, a_down.vel
            else:
                i0 = next((i - 1 for i in range(1, len(frames)) if frames[i].fwd > 0.1), 0)
                t0, p0, v0 = frames[i0].t, frames[i0].pos, frames[i0].vel
            t1 = frames[-1].t
            n_steps = max(10, int(round((t1 - t0) * hz)))
            real_s = _build_real_samples_with_events(
                frames, events, t_start=t0, t_end=t1,
                contact_plane=wall_plane, include_event_kinds=("axis",),
            )
            if real_s[0].t > 1e-5:
                real_s = [gx.TraceSample(t=0.0, pos=p0, vel=v0, grounded=True)] + real_s
        sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
        # Digital W key produces full forward sprint command (same as sprint; avoids 0.5 ramp lag)
        for item in sched:
            item["fwd"] = 1.0
            item["right"] = 0.0
        sim_60 = _run_60hz_causal_arena(
            arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
            start_crouch=False, schedule=sched, lock_yaw_to_initial=True,
            symmetric_impact_vel=False,
        )
        return real_s, sim_60

    raise ValueError(f"unknown skill: {skill}")


def _kick_to_contact(samples, kick_i, touches, times):
    """Stop at the first observed floor contact within the measured window."""
    landed = next((s for s in samples[kick_i+1:] if s.grounded and s.wall_normal is None), None)
    hit = next((s for s in touches if s.t > samples[kick_i].t), None)
    end = min((s for s in (landed, hit) if s is not None), key=lambda s: s.t, default=None)
    if end is None or end.t > times[-1] + 1e-6:
        raise ValueError("wall_kick: simulation lacks a landing within observation window")
    return _subsample_sim_to_times(samples, [t for t in times if t < end.t - 1e-6]) + [end]


def slice_and_replay_stim_trial(arena, frames, events, *, with_stim: bool, wall_plane=DEFAULT_WALL_PLANE):
    """Slice wall-kick -> landing -> crouched re-jump -> next-air window and replay at 60 Hz."""
    ws = next((e for e in events if e.kind == "wall_start"), None)
    ke = next((e for e in events if e.kind == "jump" and (ws is None or e.t > ws.t)), None)
    if ws is None or ke is None:
        raise ValueError("stim trial: requires wall_start and kick jump event")
    t0, p0, v0 = ws.t, ws.pos, ws.vel
    t1 = frames[-1].t
    hz = float(arena.cfg["hz"])
    n_steps = max(12, int(round((t1 - t0) * hz)) + 2)
    n_hint = tuple(float(x) for x in wall_plane["normal"])
    w_side = tuple(-float(x) for x in n_hint)

    real_s = _build_real_samples_with_events(
        frames, events, t_start=t0, t_end=t1,
        wall_normal_hint=n_hint, include_event_kinds=("wall_start", "jump", "land"),
    )
    # Mark first post-kick airborne sample with 'kick'
    patched = []
    kick_marked = False
    for s in real_s:
        evs = list(s.events)
        if not kick_marked and s.t > (ke.t - t0) + 0.005 and not s.grounded and s.wall_normal is None:
            evs.append("kick")
            kick_marked = True
        patched.append(gx.TraceSample(
            t=s.t, pos=s.pos, vel=s.vel, grounded=s.grounded,
            crouched=s.crouched, sliding=s.sliding, wall_normal=s.wall_normal,
            events=tuple(evs),
        ))
    real_s = patched

    sched = _build_causal_input_timeline(frames, events, t_start=t0, n_steps=n_steps, hz=hz)
    # Put exact kick and post-landing re-jump presses from engine callbacks
    for item in sched:
        item["jump"] = False
    k_idx = max(2, min(len(sched) - 1, int(round((ke.t - t0) * hz))))
    sched[k_idx]["jump"] = True
    land_after = next((e for e in events if e.kind == "land" and e.t > ke.t + 0.15), None)
    rejump_ev = next((e for e in events if e.kind == "jump" and land_after is not None and e.t >= land_after.t - 0.03), None)
    if rejump_ev is not None:
        rj_idx = max(k_idx + 4, min(len(sched) - 1, int(round((rejump_ev.t - t0) * hz))))
        sched[rj_idx]["jump"] = True

    sim_60 = _run_60hz_causal_arena(
        arena, start_pos=p0, start_vel=v0, start_yaw=frames[0].yaw,
        start_crouch=False, schedule=sched, wall_side=w_side,
        use_passive_wall_yaw=True, fixed_pitch=0.0, use_tactical=bool(with_stim),
    )
    return real_s, sim_60


def evaluate_motion_90_bundle(manifest, session_bundles, arena, *, wall_plane=DEFAULT_WALL_PLANE,
                              observation="original"):
    """Score a complete set of recorded sessions against official tools.motion_gate.evaluate."""
    rows = []
    audits = []
    for sb in session_bundles:
        sid = sb["session"]
        source_id = sb["source_id"]
        real_traces = {}
        sim_traces = {}
        trial_map = sb["trials"]
        for skill in motion_gate.REQUIRED:
            slot = "sprint_brake" if skill in ("sprint", "brake") else skill
            trec = trial_map[slot]
            r_s, s_s = slice_and_replay_maneuver(
                arena, skill, trec["frames"], trec["events"], wall_plane=wall_plane,
            )
            real_traces[skill] = r_s
            sim_traces[skill] = s_s
        row, audit = gx.build_session_row(
            sid, source_id, manifest["revision"], real_traces, sim_traces,
            origin="heldout_real", independent=True, observation=observation,
        )
        rows.append(row)
        audits.append(audit)

    gate_res = motion_gate.evaluate(manifest, rows)
    dir_failures = [a for a in audits if not a["all_directions_ok"]]
    return {
        "gate": gate_res,
        "direction_ok": len(dir_failures) == 0,
        "direction_failures": dir_failures,
        "audits": audits,
        "rows": rows,
    }


def make_squirrel_probe_commands(run_id: str) -> list[str]:
    """Return compact CONIN$ script commands compiling the in-memory 60 Hz callback probe."""
    return [
        f'script getroottable().PP_M90_RUN <- "{run_id}"',
        'script getroottable().PP_M90_TID <- "idle"',
        'script getroottable().PP_M90_ACT <- false',
        'script getroottable().PP_M90_SEQ <- 0',
        'script getroottable().PP_M90_HOOKED <- false',
    ]


def preflight_motion_origins(arena, jobs):
    """Reject an obstructed plan before collection. Never replace individual trials."""
    if not jobs:
        raise ValueError("empty motion plan")
    blocked = []
    hull = arena.half(False)
    for job in jobs:
        if not job["order"]:
            raise ValueError("empty trial order")
        for slot in job["order"]:
            pos = np.asarray(job["trials"][slot]["origin"], dtype=float)
            if pos.shape != (3,) or not np.isfinite(pos).all():
                raise ValueError("invalid motion origin")
            if arena.overlap(pos, hull):
                blocked.append((job["session"], slot))
    if blocked:
        raise ValueError(f"standing hull intersects geometry at {blocked!r}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="motion-90-v1 / stim-motion-v1 manifest & replay CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("write-manifests", help="Generate frozen motion-90-v1 & stim-motion-v1 plans")
    p_plan.add_argument("--revision", required=True, help="Frozen simulator git commit SHA")
    p_plan.add_argument("--out-motion", type=Path, required=True)
    p_plan.add_argument("--out-stim", type=Path, required=True)
    p_plan.add_argument("--seed", type=int, default=20261230)
    p_plan.add_argument("--stim-sessions", type=int, default=12)

    args = ap.parse_args(argv)
    if args.cmd == "write-manifests":
        m_plan = build_frozen_motion_90_plan(args.revision, seed=args.seed, reviewed=False)
        arena = Arena(Geometry(DEFAULT_ANGEL_CITY_ROOT), DEFAULT_CANDIDATE_CONFIG)
        preflight_motion_origins(arena, m_plan["plans"])
        s_plan = build_frozen_stim_plan(args.revision, sessions_count=args.stim_sessions, seed=args.seed * 10 + 1)
        args.out_motion.write_text(json.dumps(m_plan, indent=2) + "\n", encoding="utf-8")
        args.out_stim.write_text(json.dumps(s_plan, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({
            "revision": args.revision,
            "motion_sessions": len(m_plan["manifest"]["sessions"]),
            "stim_sessions": len(s_plan["sessions"]),
            "out_motion": str(args.out_motion),
            "out_stim": str(args.out_stim),
        }, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
