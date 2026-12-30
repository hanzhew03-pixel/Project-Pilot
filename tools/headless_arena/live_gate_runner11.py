"""Live loopback collector & causal open-loop Angel City replayer for motion-90-v1 and stim-motion-v1.

Design guarantees (docs/MOTION_GATE.md, AGENTS.md, D-043, D-054):
1. Zero game/Northstar file modifications: telemetry runs purely in-memory via
   dedicated server `script` stdin commands over private loopback 127.0.0.1:37016
   with `+ns_report_server_to_masterserver 0`.
2. Strict causality & zero feedback: open-loop Arena replay consumes ONLY the
   trial's initial state (pos0, vel0, yaw0) and recorded input stream
   (fwd, right, jump, crouch, view_yaw, stim), never real positions/velocities
   after t=0.
3. Symmetric extraction: real and simulated traces pass through the exact same
   TraceSample representation and gate_extract11 / stim_gate11 extractors.
4. No tuning, cherry-picking, or silent dropping of held-out sessions.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import time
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
]

# Each session executes 9 trials covering all 10 motion-90-v1 maneuvers
# (sprint_brake captures sprint acceleration + steady run + release brake cleanly).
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


def build_frozen_motion_90_plan(revision: str, *, seed: int = 20261230, reviewed: bool = False):
    """Build deterministic frozen 46-session motion-90-v1 manifest and per-session trial plans.

    Every session uses a fresh anonymous ID (`m90_s01`..`m90_s46`), shuffled trial order,
    and varied independent start positions, headings, durations, turn sides, and oblique
    collision angles across verified flat/wall Angel City zones.
    """
    rng = random.Random(int(seed))
    sessions = [f"m90_s{i:02d}" for i in range(1, motion_gate.TRIALS + 1)]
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

        # Flat runway (x in [1460..1980], y in [-800..-760], z=128.0313) &
        # Open flat street (x in [2090..2200], y in [-820..-420], z=120.0313)
        use_street = (idx % 2 == 1)
        if use_street:
            run_x = round(2120.0 + rng.uniform(-20.0, 20.0), 2)
            run_y = round(-790.0 + rng.uniform(-15.0, 25.0), 2)
            run_z = 120.0313
            run_yaw = 90.0
        else:
            run_x = round(1470.0 + rng.uniform(0.0, 50.0), 2)
            run_y = round(-780.0 + rng.uniform(-18.0, 18.0), 2)
            run_z = 128.0313
            run_yaw = 0.0

        # Air-turn on wide open street (170 HU wide, 500 HU long, z=120)
        at_dir = 1 if (idx % 2 == 0) else -1
        at_y = round((-790.0 if at_dir > 0 else -440.0) + rng.uniform(-15.0, 15.0), 2)
        at_yaw = 90.0 if at_dir > 0 else -90.0
        at_lurch_key = "a" if ((idx // 2) % 2 == 0) else "d"  # left vs right lurch
        at_x = round(2150.0 + rng.uniform(-10.0, 10.0), 2)

        # Wall run & wall kick along verified x=2296 flat wall (y in [-850..-400])
        wr_sign = 1 if (idx % 2 == 0) else -1
        wr_y = round((-815.0 if wr_sign > 0 else -435.0) + rng.uniform(-8.0, 8.0), 2)
        wr_yaw = 64.0 if wr_sign > 0 else -64.0
        wr_hold_s = round(rng.uniform(0.55, 0.70), 3)

        wk_sign = -wr_sign
        wk_y = round((-815.0 if wk_sign > 0 else -435.0) + rng.uniform(-8.0, 8.0), 2)
        wk_yaw = 64.0 if wk_sign > 0 else -64.0
        wk_wall_s = round(rng.uniform(0.24, 0.34), 3)

        # Oblique wall collision into x=2296 wall
        col_yaw = col_angles[idx % len(col_angles)]
        col_x = round(2182.0 + rng.uniform(-6.0, 10.0), 2)
        col_y = round((-775.0 if col_yaw > 0 else -525.0) + rng.uniform(-20.0, 20.0), 2)

        # Freefall over flat runway or street
        ff_drop = round(rng.uniform(155.0, 205.0), 1)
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
                "lurch_delay_s": round(rng.uniform(0.18, 0.26), 3),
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
                "hold_s": round(rng.uniform(0.85, 1.05), 3),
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
        y0 = round((-815.0 if w_sign > 0 else -435.0) + rng.uniform(-8.0, 8.0), 2)
        yaw = 64.0 if w_sign > 0 else -64.0
        wall_s = round(rng.uniform(0.25, 0.33), 3)
        # Swap pair order across sessions to avoid order bias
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
    """Parse PP_M90 lines from a Northstar server log into structured trials.

    Line grammar:
      PP_M90 T <run_id> <trial_id> <skill> <start|end> <t>
      PP_M90 F <run_id> <trial_id> <seq> <t> <px> <py> <pz> <vx> <vy> <vz>
               <yaw> <pitch> <fwd> <right> <gnd> <wall> <crouch> <slide> <stim> <hj> <hd>
      PP_M90 E <run_id> <trial_id> <kind> <t> <px> <py> <pz> <vx> <vy> <vz>
    """
    trials = {}
    for raw in lines:
        if "PP_M90 " not in raw:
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

    # Validate strict monotonic frame times within each trial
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
    """Return per-frame bool sliding vector for a real trial.

    Uses native CPlayer::IsSliding() whenever available (`sliding_flag in (0, 1)`).
    If unavailable (`sliding_flag == -1`), detects flat-slide strictly from
    crouched ground state entering at slide-boost speed (> 265 HU/s) until
    uncrouching, jumping, or dropping to crouch walk speed (<= 125 HU/s).
    """
    if any(f.sliding_flag in (0, 1) for f in frames):
        return [f.sliding_flag == 1 for f in frames]
    out = []
    in_slide = False
    for i, f in enumerate(frames):
        spd = _speed_xy(f.vel)
        if not in_slide:
            if f.grounded and f.crouched and not f.wall_running and spd > 265.0:
                in_slide = True
        else:
            if not f.grounded or f.wall_running or not f.crouched or spd <= 125.0:
                in_slide = False
        out.append(in_slide)
    return out


def _attach_events_to_frames(frames, events, *, wall_normal_hint=None):
    """Map engine callbacks to their nearest non-earlier frame index."""
    n = len(frames)
    per_frame = [[] for _ in range(n)]
    if n == 0:
        return per_frame
    t_first = frames[0].t
    t_last = frames[-1].t
    for ev in events:
        if ev.t < t_first - 0.025 or ev.t > t_last + 0.025:
            continue
        # Map to first frame at or after ev.t (or nearest within half tick)
        best = 0
        for i, fr in enumerate(frames):
            best = i
            if fr.t >= ev.t - 1e-6:
                break
        label = {
            "jump": "jump",
            "double_jump": "double",
            "land": "ground",
            "wall_start": "wall",
            "wall_end": "wall_end",
        }.get(ev.kind)
        if label and label not in per_frame[best]:
            per_frame[best].append(label)
    # Mark wall_kick explicitly when a jump occurs immediately upon wall_end or wall_running->air
    for i in range(1, n):
        was_wall = frames[i - 1].wall_running or ("wall" in per_frame[i - 1])
        now_air = (not frames[i].wall_running) and (not frames[i].grounded)
        if was_wall and now_air and (
            "jump" in per_frame[i]
            or (frames[i].vel[2] > frames[i - 1].vel[2] + 80.0)
        ):
            if "kick" not in per_frame[i]:
                per_frame[i].append("kick")
    return per_frame


def _frames_to_real_samples(frames, events, *, wall_normal_hint=None, contact_plane=None):
    """Convert a sliced window of real M90Frames into standardized TraceSamples."""
    if len(frames) < 2:
        raise ValueError("real window requires at least 2 frames")
    t0 = frames[0].t
    ev_map = _attach_events_to_frames(frames, events, wall_normal_hint=wall_normal_hint)
    slides = _infer_real_sliding(frames)

    plane = None
    if contact_plane is not None:
        n = np.asarray(contact_plane["normal"], dtype=float)
        n = n / float(np.linalg.norm(n))
        plane = (n, float(contact_plane["offset"]), float(contact_plane.get("half_width", 16.0)), float(contact_plane.get("tol", 0.35)))

    samples = []
    impact_found = False
    for i, f in enumerate(frames):
        wn = tuple(float(x) for x in wall_normal_hint) if (f.wall_running and wall_normal_hint is not None) else None
        evs = list(ev_map[i])
        if slides[i] and "slide" not in evs:
            evs.append("slide")
        if f.wall_running and "wall" not in evs:
            evs.append("wall")

        imp = None
        if plane is not None and not impact_found and i > 0:
            n_hat, d_off, half_w, tol = plane
            prev_p = np.asarray(frames[i - 1].pos, dtype=float)
            cur_p = np.asarray(f.pos, dtype=float)
            # Signed clearance to wall contact surface: -(p · n_hat) vs (-d_off) => p·(-n_hat) + half_w <= d_off
            # Using standard plane x = offset with normal (-1, 0, 0): clearance = (offset - half_w) - x = offset - half_w + p·n_hat
            c_prev = d_off - half_w + float(prev_p @ n_hat)
            c_cur = d_off - half_w + float(cur_p @ n_hat)
            v_prev = np.asarray(frames[i - 1].vel, dtype=float)
            v_cur = np.asarray(f.vel, dtype=float)
            approaching = float(v_prev @ n_hat) < -10.0
            if approaching and c_prev > tol and c_cur <= tol:
                dt_step = f.t - frames[i - 1].t
                frac = max(0.0, min(1.0, (c_prev - tol) / max(1e-9, c_prev - c_cur)))
                hit_pos = prev_p + frac * (cur_p - prev_p)
                tang_vec = v_cur - float(v_cur @ n_hat) * n_hat
                tang_vec[2] = 0.0
                imp = {
                    "time": float(frac * dt_step),
                    "normal": tuple(float(x) for x in n_hat),
                    "at": tuple(float(x) for x in hit_pos),
                    "approach": tuple(float(x) for x in v_prev),
                    "tangent": tuple(float(x) for x in tang_vec),
                }
                if "impact" not in evs:
                    evs.append("impact")
                impact_found = True

        samples.append(gx.TraceSample(
            t=float(f.t - t0),
            pos=f.pos,
            vel=f.vel,
            grounded=bool(f.grounded),
            crouched=bool(f.crouched),
            sliding=bool(slides[i]),
            wall_normal=wn,
            events=tuple(evs),
            impact=imp,
        ))
    return samples


def _causal_sim_rollout(arena, frames, *, wall_side=None, lock_yaw_to_initial=False,
                        fixed_pitch=None, use_tactical=False, symmetric_impact_vel=True):
    """Pure causal zero-feedback open-loop replay of recorded inputs into Arena.

    Consumes ONLY frames[0].pos, frames[0].vel, frames[0].crouched as initial state,
    and per-step input signals (fwd, right, held_jump, held_duck, yaw, stim).
    NEVER reads frames[k].pos or frames[k].vel for k >= 1.
    """
    if len(frames) < 2:
        raise ValueError("sim rollout requires at least 2 frames")
    arena.reset(frames[0].pos, crouch=bool(frames[0].crouched))
    arena.vel[:] = np.asarray(frames[0].vel, dtype=float)
    dt = 1.0 / float(arena.cfg["hz"])
    yaw0 = float(frames[0].yaw)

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
    for k in range(1, len(frames)):
        f = frames[k]
        prev = frames[k - 1]
        vyaw = yaw0 if lock_yaw_to_initial else float(f.yaw)
        vyaw_start = yaw0 if lock_yaw_to_initial else float(prev.yaw)
        # world_axis(yaw, f, r) in motion.py uses (+fwd, +right), matching
        # Titanfall 2's GetInputAxisForward() and GetInputAxisRight() directly.
        local_dir = (float(f.fwd), float(f.right))
        sprint_flag = (abs(f.fwd) > 0.05 or abs(f.right) > 0.05) and not f.held_duck
        trig_tact = False
        if use_tactical and not tactical_fired and (f.stim_active or k == 1):
            trig_tact = True
            tactical_fired = True
        arena.step(
            direction=local_dir,
            sprint=sprint_flag,
            crouch=bool(f.held_duck),
            jump=bool(f.held_jump),
            wall_side=wall_side,
            view_yaw=vyaw,
            view_yaw_start=vyaw_start,
            view_pitch=fixed_pitch,
            tactical=trig_tact,
        )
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
        # Keep ground_transition=None symmetrically with real 60 Hz frames so
        # extract_sprint and extract_brake measure both real and sim identically.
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


def slice_and_replay_maneuver(arena, skill, frames, events, *, wall_plane=DEFAULT_WALL_PLANE):
    """Slice the exact active window for `skill` from a recorded trial and run causal replay.

    Returns (real_samples, sim_samples). Both start at the identical initial frame and
    step over the identical duration using recorded causal inputs only.
    """
    if len(frames) < 3:
        raise ValueError(f"{skill}: trial has fewer than 3 frames")

    if skill == "sprint":
        # Start at last stationary frame before fwd > 0; end at last full-fwd frame before release
        i0 = next((i - 1 for i in range(1, len(frames)) if frames[i].fwd > 0.1), None)
        if i0 is None:
            raise ValueError("sprint: forward input rise not found")
        i1 = i0 + 1
        while i1 + 1 < len(frames) and frames[i1 + 1].fwd > 0.5:
            i1 += 1
        win = frames[i0:i1 + 1]
        return (
            _frames_to_real_samples(win, events),
            _causal_sim_rollout(arena, win),
        )

    if skill == "brake":
        # Start at last full-speed held-fwd frame right before fwd drops to 0
        i0 = None
        for i in range(1, len(frames)):
            if frames[i - 1].fwd > 0.5 and frames[i].fwd <= 0.1 and _speed_xy(frames[i - 1].vel) > 150.0:
                i0 = i - 1
                break
        if i0 is None:
            raise ValueError("brake: forward input release not found")
        # Run until 4 frames past stop
        i1 = len(frames) - 1
        for i in range(i0 + 1, len(frames)):
            if _speed_xy(frames[i].vel) <= 1e-2:
                i1 = min(len(frames) - 1, i + 2)
                break
        win = frames[i0:i1 + 1]
        return (
            _frames_to_real_samples(win, events),
            _causal_sim_rollout(arena, win),
        )

    if skill == "freefall":
        # First airborne frame with vz <= 0 until 2 frames after floor landing
        i0 = next((i for i, f in enumerate(frames) if not f.grounded and not f.wall_running), None)
        if i0 is None:
            raise ValueError("freefall: airborne start not found")
        i_land = next((i for i in range(i0 + 1, len(frames)) if frames[i].grounded), None)
        if i_land is None:
            raise ValueError("freefall: landing not found")
        win = frames[i0:min(len(frames), i_land + 3)]
        return (
            _frames_to_real_samples(win, events),
            _causal_sim_rollout(arena, win),
        )

    if skill in ("jump", "double_jump"):
        # Grounded frame immediately preceding first jump takeoff until 2 frames past landing
        i_air = next((i for i in range(1, len(frames)) if frames[i - 1].grounded and not frames[i].grounded and frames[i].vel[2] > 50.0), None)
        if i_air is None:
            raise ValueError(f"{skill}: jump takeoff not found")
        i0 = i_air - 1
        i_land = next((i for i in range(i_air + 2, len(frames)) if frames[i].grounded), None)
        if i_land is None:
            raise ValueError(f"{skill}: landing not found")
        win = frames[i0:min(len(frames), i_land + 3)]
        return (
            _frames_to_real_samples(win, events),
            _causal_sim_rollout(arena, win),
        )

    if skill == "air_turn":
        # Replay from grounded takeoff frame (i_air - 1) so Arena's air_age clock matches
        # takeoff exactly, then slice the strictly airborne window symmetrically [1:] for both.
        i_air = next((i for i in range(1, len(frames)) if frames[i - 1].grounded and not frames[i].grounded and frames[i].vel[2] > 50.0), None)
        if i_air is None:
            raise ValueError("air_turn: takeoff not found")
        i_land = next((i for i in range(i_air + 2, len(frames)) if frames[i].grounded), len(frames) - 1)
        i1 = max(i_air + 2, i_land - 2)
        win = frames[i_air - 1:i1 + 1]
        r_full = _frames_to_real_samples(win, events)
        s_full = _causal_sim_rollout(arena, win)
        # Re-zero timestamps to first airborne frame symmetrically
        r_air = [gx.TraceSample(
            t=s.t - r_full[1].t, pos=s.pos, vel=s.vel, grounded=s.grounded,
            crouched=s.crouched, sliding=s.sliding, wall_normal=s.wall_normal,
            events=s.events, ground_transition=s.ground_transition, impact=s.impact,
        ) for s in r_full[1:]]
        s_air = [gx.TraceSample(
            t=s.t - s_full[1].t, pos=s.pos, vel=s.vel, grounded=s.grounded,
            crouched=s.crouched, sliding=s.sliding, wall_normal=s.wall_normal,
            events=s.events, ground_transition=s.ground_transition, impact=s.impact,
        ) for s in s_full[1:]]
        return r_air, s_air

    if skill == "slide":
        slides = _infer_real_sliding(frames)
        i_s = next((i for i, flag in enumerate(slides) if flag), None)
        if i_s is None or i_s == 0:
            raise ValueError("slide: slide entry not found")
        i_e = next((i for i in range(i_s + 1, len(frames)) if not slides[i]), len(frames) - 1)
        win = frames[i_s - 1:min(len(frames), i_e + 2)]
        return (
            _frames_to_real_samples(win, events),
            _causal_sim_rollout(arena, win),
        )

    if skill == "wall_run":
        i_w0 = next((i for i, f in enumerate(frames) if f.wall_running), None)
        if i_w0 is None:
            raise ValueError("wall_run: wall attachment not found")
        # Include 2 airborne approach frames before wall_running if available for exact midstep entry
        i0 = max(0, i_w0 - 2)
        i_w1 = i_w0
        while i_w1 + 1 < len(frames) and frames[i_w1 + 1].wall_running:
            i_w1 += 1
        win = frames[i0:i_w1 + 1]
        n_hint = tuple(float(x) for x in wall_plane["normal"])
        w_side = tuple(-float(x) for x in n_hint)
        return (
            _frames_to_real_samples(win, events, wall_normal_hint=n_hint),
            _causal_sim_rollout(arena, win, wall_side=w_side, lock_yaw_to_initial=True, fixed_pitch=0.0),
        )

    if skill == "wall_kick":
        i_w0 = next((i for i, f in enumerate(frames) if f.wall_running), None)
        if i_w0 is None:
            raise ValueError("wall_kick: wall attachment not found")
        i0 = max(0, i_w0 - 2)
        # Find wall end then floor landing
        i_we = next((i for i in range(i_w0 + 1, len(frames)) if not frames[i].wall_running), None)
        if i_we is None:
            raise ValueError("wall_kick: wall detach/kick not found")
        i_land = next((i for i in range(i_we + 1, len(frames)) if frames[i].grounded), len(frames) - 1)
        win = frames[i0:min(len(frames), i_land + 2)]
        n_hint = tuple(float(x) for x in wall_plane["normal"])
        w_side = tuple(-float(x) for x in n_hint)
        return (
            _frames_to_real_samples(win, events, wall_normal_hint=n_hint),
            _causal_sim_rollout(arena, win, wall_side=w_side, lock_yaw_to_initial=True, fixed_pitch=0.0),
        )

    if skill == "collision":
        i0 = next((i - 1 for i in range(1, len(frames)) if frames[i].fwd > 0.1), 0)
        win = frames[i0:]
        return (
            _frames_to_real_samples(win, events, contact_plane=wall_plane),
            _causal_sim_rollout(arena, win, lock_yaw_to_initial=True, symmetric_impact_vel=True),
        )

    raise ValueError(f"unknown skill: {skill}")


def slice_and_replay_stim_trial(arena, frames, events, *, with_stim: bool, wall_plane=DEFAULT_WALL_PLANE):
    """Slice wall-kick -> landing -> crouched re-jump -> next-air window and replay causally."""
    i_w0 = next((i for i, f in enumerate(frames) if f.wall_running), None)
    if i_w0 is None:
        raise ValueError("stim trial: wall attachment not found")
    i0 = max(0, i_w0 - 2)
    win = frames[i0:]
    n_hint = tuple(float(x) for x in wall_plane["normal"])
    w_side = tuple(-float(x) for x in n_hint)
    real_s = _frames_to_real_samples(win, events, wall_normal_hint=n_hint)
    sim_s = _causal_sim_rollout(
        arena, win, wall_side=w_side, lock_yaw_to_initial=True,
        fixed_pitch=0.0, use_tactical=bool(with_stim),
    )
    return real_s, sim_s


def evaluate_motion_90_bundle(manifest, session_bundles, arena, *, wall_plane=DEFAULT_WALL_PLANE):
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
            origin="heldout_real", independent=True,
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
    """Return compact Northstar server `script` stdin lines defining the in-memory 60 Hz probe.

    Zero files are written anywhere inside Titanfall2 / R2Northstar.
    """
    return [
        (
            f'script getroottable().PP_M90_RUN <- "{run_id}"; '
            'getroottable().PP_M90_TID <- "idle"; '
            'getroottable().PP_M90_ACT <- false; '
            'getroottable().PP_M90_SEQ <- 0; '
            'getroottable().PP_M90_HOOKED <- false'
        ),
        (
            'script getroottable().PP_M90_EV <- function(kind, p) { '
            'if (!getroottable().PP_M90_ACT || p == null || !IsValid(p)) return; '
            'local o = p.GetOrigin(); local v = p.GetVelocity(); '
            'printl(format("PP_M90 E %s %s %s %.6f %.4f %.4f %.4f %.4f %.4f %.4f", '
            'getroottable().PP_M90_RUN, getroottable().PP_M90_TID, kind, Time(), '
            'o.x, o.y, o.z, v.x, v.y, v.z)) }'
        ),
        (
            'script getroottable().PP_M90_HOOK1 <- function(p) { local R = getroottable(); '
            'try { AddPlayerMovementEventCallback(p, ePlayerMovementEvents.JUMP, void function(pl){ R.PP_M90_EV("jump", pl) }) } catch(e){} '
            'try { AddPlayerMovementEventCallback(p, ePlayerMovementEvents.DOUBLE_JUMP, void function(pl){ R.PP_M90_EV("double_jump", pl) }) } catch(e){} '
            'try { AddPlayerMovementEventCallback(p, ePlayerMovementEvents.TOUCH_GROUND, void function(pl){ R.PP_M90_EV("land", pl) }) } catch(e){} }'
        ),
        (
            'script getroottable().PP_M90_HOOK <- function(p) { local R = getroottable(); '
            'if (R.PP_M90_HOOKED) return; R.PP_M90_HOOKED = true; R.PP_M90_HOOK1(p); '
            'try { AddPlayerMovementEventCallback(p, ePlayerMovementEvents.BEGIN_WALLRUN, void function(pl){ R.PP_M90_EV("wall_start", pl) }) } catch(e){} '
            'try { AddPlayerMovementEventCallback(p, ePlayerMovementEvents.END_WALLRUN, void function(pl){ R.PP_M90_EV("wall_end", pl) }) } catch(e){} }'
        ),
        (
            'script getroottable().PP_M90_F1 <- function(p) { '
            'local sl = -1; try { sl = p.IsSliding() ? 1 : 0 } catch(e){} '
            'local st = 0; try { st = StatusEffect_GetSeverity(p, eStatusEffect.speed_boost) > 0.05 ? 1 : 0 } catch(e){} '
            'return format("%d %d %d %d %d", p.IsOnGround()?1:0, p.IsWallRunning()?1:0, p.IsCrouched()?1:0, sl, st) }'
        ),
        (
            'script getroottable().PP_M90_F2 <- function(p) { '
            'local hj = 0; try { hj = p.IsInputCommandHeld(IN_JUMP) ? 1 : 0 } catch(e){} '
            'local hd = 0; try { hd = (p.IsInputCommandHeld(IN_DUCK) || p.IsInputCommandHeld(IN_DUCKTOGGLE)) ? 1 : 0 } catch(e){} '
            'return format("%d %d", hj, hd) }'
        ),
        (
            'script getroottable().PP_M90_FRAME <- function(p) { '
            'local R = getroottable(); local o = p.GetOrigin(); local v = p.GetVelocity(); local a = p.EyeAngles(); R.PP_M90_SEQ++; '
            'printl(format("PP_M90 F %s %s %d %.6f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %s %s", '
            'R.PP_M90_RUN, R.PP_M90_TID, R.PP_M90_SEQ, Time(), o.x, o.y, o.z, v.x, v.y, v.z, '
            'a.y, a.x, p.GetInputAxisForward(), p.GetInputAxisRight(), R.PP_M90_F1(p), R.PP_M90_F2(p))) }'
        ),
        (
            'script getroottable().PP_M90_LOOP <- function(p, tid, skill, dur) { '
            'local R = getroottable(); R.PP_M90_TID = tid; R.PP_M90_SEQ = 0; R.PP_M90_ACT = true; local t0 = Time(); '
            'printl(format("PP_M90 T %s %s %s start %.6f", R.PP_M90_RUN, tid, skill, t0)); '
            'while (R.PP_M90_ACT && IsValid(p) && (Time() - t0) < dur) { R.PP_M90_FRAME(p); WaitFrame() } '
            'R.PP_M90_ACT = false; printl(format("PP_M90 T %s %s %s end %.6f", R.PP_M90_RUN, tid, skill, Time())) }'
        ),
        (
            'script getroottable().PP_M90_REC <- function(tid, skill, dur) { '
            'local R = getroottable(); local ps = GetPlayerArray(); if (ps.len() < 1) return; '
            'R.PP_M90_HOOK(ps[0]); thread R.PP_M90_LOOP(ps[0], tid, skill, dur) }'
        ),
        (
            'script getroottable().PP_M90_PREP <- function(x, y, z, yaw, vx, vy, vz, stim) { '
            'local ps = GetPlayerArray(); if (ps.len() < 1) return; local p = ps[0]; '
            'try { StatusEffect_StopAll(p, eStatusEffect.speed_boost) } catch(e){} '
            'try { StatusEffect_StopAll(p, eStatusEffect.stim_visual_effect) } catch(e){} '
            'p.SetOrigin(Vector(x, y, z)); p.SetAngles(Vector(0, yaw, 0)); p.SetVelocity(Vector(vx, vy, vz)); '
            'if (stim) { try { StimPlayer(p, 3.0) } catch(e){} } }'
        ),
    ]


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
