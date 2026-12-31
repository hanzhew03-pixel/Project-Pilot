"""Symmetric 10-maneuver trajectory extractor for motion-90-v1 (docs/MOTION_GATE.md).

Both held-out real game traces and headless_arena.Arena rollouts pass through
the exact same TraceSample representation and extraction functions, preventing
asymmetric measurement definitions between real and sim.

Enforces docs/MOTION_GATE.md Rules 2 & 3:
- Rejects missing contacts, missing key transition frames, or non-increasing times
  (never fabricates or substitutes simulated values).
- Tracks discrete direction/sign invariants independently of non-negative
  magnitudes so opposite-direction motion can never pass as a magnitude match.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import numpy as np

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import motion_gate  # noqa: E402


def _finite_real(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_)) and math.isfinite(float(x))


def _vec3(v, name):
    arr = np.asarray(v, dtype=float)
    if arr.shape != (3,) or not np.isfinite(arr).all():
        raise ValueError(f"{name} must be a finite 3-vector")
    return arr


@dataclass(frozen=True)
class TraceSample:
    """One time-stamped pilot kinematics sample (shared by real and sim traces)."""

    t: float
    pos: tuple
    vel: tuple
    grounded: bool
    crouched: bool = False
    sliding: bool = False
    wall_normal: tuple = None
    events: tuple = ()
    ground_transition: tuple = None  # optional (label, sub_t) where label in ('target', 'stop')
    impact: dict = None  # optional {'time': float, 'normal': (nx,ny,nz), 'at': (x,y,z), 'approach': ..., 'tangent': ...}

    def __post_init__(self):
        if not _finite_real(self.t) or float(self.t) < 0.0:
            raise ValueError("t must be a finite non-negative real")
        p = tuple(float(x) for x in _vec3(self.pos, "pos"))
        v = tuple(float(x) for x in _vec3(self.vel, "vel"))
        if type(self.grounded) is not bool or type(self.crouched) is not bool or type(self.sliding) is not bool:
            raise ValueError("grounded, crouched, sliding must be strict bools")
        if self.ground_transition is not None:
            if (not isinstance(self.ground_transition, (tuple, list))
                    or len(self.ground_transition) != 2
                    or self.ground_transition[0] not in ("target", "stop")
                    or not _finite_real(self.ground_transition[1])
                    or float(self.ground_transition[1]) < 0.0):
                raise ValueError("ground_transition must be ('target'|'stop', finite_nonneg_sub_t)")
            gt = (str(self.ground_transition[0]), float(self.ground_transition[1]))
        else:
            gt = None
        if self.impact is not None:
            if not isinstance(self.impact, dict) or not _finite_real(self.impact.get("time")) or float(self.impact["time"]) < 0.0:
                raise ValueError("impact must be a dict with finite non-negative 'time'")
        wn = None
        if self.wall_normal is not None:
            wn = tuple(float(x) for x in _vec3(self.wall_normal, "wall_normal"))
        evs = tuple(str(e) for e in self.events)
        object.__setattr__(self, "t", float(self.t))
        object.__setattr__(self, "pos", p)
        object.__setattr__(self, "vel", v)
        object.__setattr__(self, "wall_normal", wn)
        object.__setattr__(self, "events", evs)
        object.__setattr__(self, "ground_transition", gt)


@dataclass(frozen=True)
class ExtractedManeuver:
    """motion-90-v1 scalar record paired with independent discrete direction invariants."""

    skill: str
    record: dict
    direction: dict


def _is_wall_contact(sample):
    """True when sample is on a wall or represents a wall_touch contact callback."""
    return (
        sample.wall_normal is not None
        or "wall" in sample.events
        or "wall_touch" in sample.events
    )


def _is_floor_grounded(sample):
    """True ONLY for floor contact; excludes wallrun/wall_touch where engine sets grounded=True."""
    return bool(sample.grounded and not _is_wall_contact(sample))


def classify_callback_order(samples):
    """Inspect timestamp ordering without mutating or auto-reordering raw samples."""
    if not isinstance(samples, (list, tuple)):
        raise ValueError("samples must be a list or tuple")
    reversed_indices = []
    duplicate_indices = []
    prev_t = None
    for i, s in enumerate(samples):
        if not isinstance(s, TraceSample):
            raise TypeError("all samples must be TraceSample instances")
        if prev_t is not None:
            if s.t < prev_t:
                reversed_indices.append(i)
            elif s.t == prev_t:
                duplicate_indices.append(i)
        prev_t = s.t
    return {
        "monotonic": not reversed_indices and not duplicate_indices,
        "reversed_indices": reversed_indices,
        "duplicate_indices": duplicate_indices,
    }


def _validate_trace(samples, min_len=2):
    if not isinstance(samples, (list, tuple)) or len(samples) < min_len:
        raise ValueError(f"trace requires at least {min_len} samples")
    prev_t = -1.0
    for i, s in enumerate(samples):
        if not isinstance(s, TraceSample):
            raise TypeError("all samples must be TraceSample instances")
        if s.t < prev_t:
            raise ValueError(f"reversed callback/sample timestamp at index {i}: {s.t} < {prev_t}")
        if s.t == prev_t:
            raise ValueError(f"duplicate timestamp at index {i}: {s.t}")
        prev_t = s.t
    return samples


def _speed_xy(v):
    return math.hypot(v[0], v[1])


def _dist_xy(p0, p1):
    return math.hypot(p1[0] - p0[0], p1[1] - p0[1])


def _sign_with_tol(val, tol=1e-6):
    if val > tol:
        return 1
    if val < -tol:
        return -1
    return 0


def _unit_xy(v):
    n = _speed_xy(v)
    if n <= 1e-9:
        raise ValueError("zero horizontal vector")
    return (v[0] / n, v[1] / n)


def _normalize_events(raw_events):
    out = []
    for e in raw_events:
        if e in motion_gate.LABELS and (not out or out[-1] != e):
            out.append(e)
    return out


def extract_sprint(samples, *, target_speed=None, target_frac=0.99, require_start_timing=False):
    """Extract sprint: speed, accel_time, distance, events=['run']."""
    _validate_trace(samples, 2)
    if not _is_floor_grounded(samples[0]):
        raise ValueError("sprint must start floor-grounded")
    speeds = [_speed_xy(s.vel) for s in samples]
    peak = max(speeds)
    if peak <= 1e-6:
        raise ValueError("sprint trace shows zero horizontal motion")
    ref = float(target_speed) if target_speed is not None else peak

    # Prefer exact sub-step ground_transition=('target', dt_in_step) if recorded.
    accel_time = None
    has_explicit_timing = False
    for i in range(1, len(samples)):
        gt = samples[i].ground_transition
        if gt is not None and gt[0] == "target":
            accel_time = (samples[i - 1].t - samples[0].t) + float(gt[1])
            has_explicit_timing = True
            break
    if require_start_timing and not has_explicit_timing:
        if not any(("axis_rise" in s.events or "button_down" in s.events or "run" in s.events) for s in samples):
            raise ValueError("missing sprint button/start transition timing")
    if accel_time is None:
        thresh = ref * float(target_frac)
        for i in range(1, len(samples)):
            if speeds[i] >= thresh:
                if speeds[i] > speeds[i - 1] + 1e-12:
                    frac = max(0.0, min(1.0, (thresh - speeds[i - 1]) / (speeds[i] - speeds[i - 1])))
                    t_hit = samples[i - 1].t + frac * (samples[i].t - samples[i - 1].t)
                else:
                    t_hit = samples[i].t
                accel_time = t_hit - samples[0].t
                break
    if accel_time is None or accel_time <= 0.0:
        raise ValueError("sprint target speed transition not observed")

    disp_xy = (samples[-1].pos[0] - samples[0].pos[0], samples[-1].pos[1] - samples[0].pos[1])
    dist = math.hypot(disp_xy[0], disp_xy[1])
    if dist <= 1e-6:
        raise ValueError("sprint distance must be positive")
    heading = _unit_xy(samples[-1].vel)
    forward_dot = disp_xy[0] * heading[0] + disp_xy[1] * heading[1]
    rec = {
        "speed": float(speeds[-1]),
        "accel_time": float(accel_time),
        "distance": float(dist),
        "events": ["run"],
    }
    return ExtractedManeuver(
        "sprint",
        rec,
        {"forward_sign": _sign_with_tol(forward_dot), "heading_quadrant": (_sign_with_tol(heading[0], 0.1), _sign_with_tol(heading[1], 0.1))},
    )


def extract_brake(samples, *, stop_eps=1e-3):
    """Extract brake: stop_time, stop_distance, events=['stop']."""
    _validate_trace(samples, 2)
    v0 = _speed_xy(samples[0].vel)
    if v0 <= stop_eps:
        raise ValueError("brake must start with positive speed")
    dir0 = _unit_xy(samples[0].vel)

    stop_idx = None
    stop_time = None
    for i in range(1, len(samples)):
        gt = samples[i].ground_transition
        if gt is not None and gt[0] == "stop":
            stop_idx = i
            stop_time = (samples[i - 1].t - samples[0].t) + float(gt[1])
            break
        if _speed_xy(samples[i].vel) <= stop_eps:
            stop_idx = i
            v_prev = _speed_xy(samples[i - 1].vel)
            v_cur = _speed_xy(samples[i].vel)
            if v_prev > v_cur + 1e-12:
                frac = max(0.0, min(1.0, (v_prev - stop_eps) / (v_prev - v_cur)))
                stop_time = (samples[i - 1].t - samples[0].t) + frac * (samples[i].t - samples[i - 1].t)
            else:
                stop_time = samples[i].t - samples[0].t
            break
    if stop_idx is None or stop_time is None or stop_time <= 0.0:
        raise ValueError("brake stop transition not observed")

    disp = (samples[stop_idx].pos[0] - samples[0].pos[0], samples[stop_idx].pos[1] - samples[0].pos[1])
    stop_dist = math.hypot(disp[0], disp[1])
    along = disp[0] * dir0[0] + disp[1] * dir0[1]
    rec = {
        "stop_time": float(stop_time),
        "stop_distance": float(stop_dist),
        "events": ["stop"],
    }
    return ExtractedManeuver("brake", rec, {"along_sign": _sign_with_tol(along)})


def extract_freefall(samples):
    """Extract freefall: gravity, duration, impact_speed, events=['fall', 'impact']."""
    _validate_trace(samples, 3)
    if _is_floor_grounded(samples[0]) or _is_wall_contact(samples[0]):
        raise ValueError("freefall must start airborne")
    land_idx = None
    for i in range(1, len(samples)):
        if _is_wall_contact(samples[i]):
            raise ValueError("freefall interrupted by wall contact (wall_touch is not floor landing)")
        if _is_floor_grounded(samples[i]):
            land_idx = i
            break
    if land_idx is None:
        raise ValueError("freefall landing contact not observed")
    pre = samples[land_idx - 1]
    land = samples[land_idx]
    duration = land.t - samples[0].t
    if duration <= 0.0:
        raise ValueError("invalid freefall duration")

    # Estimate pre-impact vertical speed: if pre-landing sample is falling, extrapolate
    # by last airborne acceleration step if available, otherwise use pre.vel[2].
    if land_idx >= 2 and not _is_floor_grounded(samples[land_idx - 2]) and not _is_wall_contact(samples[land_idx - 2]):
        dt_prev = pre.t - samples[land_idx - 2].t
        g_local = (samples[land_idx - 2].vel[2] - pre.vel[2]) / dt_prev
        vz_impact = pre.vel[2] - g_local * (land.t - pre.t)
    else:
        vz_impact = pre.vel[2]
    impact_speed = abs(vz_impact)
    dv_z = samples[0].vel[2] - vz_impact
    gravity = dv_z / duration
    if gravity <= 0.0 or impact_speed <= 0.0:
        raise ValueError("freefall failed to show downward acceleration")

    rec = {
        "gravity": float(gravity),
        "duration": float(duration),
        "impact_speed": float(impact_speed),
        "events": ["fall", "impact"],
    }
    return ExtractedManeuver(
        "freefall",
        rec,
        {"drop_sign": _sign_with_tol(land.pos[2] - samples[0].pos[2]), "impact_vz_sign": _sign_with_tol(vz_impact)},
    )


def extract_jump(samples):
    """Extract single jump: launch_speed, apex, duration, events=['jump']."""
    _validate_trace(samples, 3)
    takeoff_idx = None
    for i in range(len(samples)):
        if "jump" in samples[i].events or (i > 0 and _is_floor_grounded(samples[i - 1]) and not _is_floor_grounded(samples[i]) and not _is_wall_contact(samples[i]) and samples[i].vel[2] > 0.0):
            takeoff_idx = i
            break
    if takeoff_idx is None:
        raise ValueError("jump takeoff event not observed")
    z0 = samples[max(0, takeoff_idx - 1)].pos[2] if _is_floor_grounded(samples[max(0, takeoff_idx - 1)]) else samples[takeoff_idx].pos[2]
    t0 = samples[max(0, takeoff_idx - 1)].t if takeoff_idx > 0 and _is_floor_grounded(samples[takeoff_idx - 1]) else samples[takeoff_idx].t
    land_idx = None
    for i in range(takeoff_idx + 1, len(samples)):
        if _is_wall_contact(samples[i]):
            raise ValueError("jump interrupted by wall contact (wall_touch is not floor landing)")
        if _is_floor_grounded(samples[i]):
            land_idx = i
            break
    if land_idx is None:
        raise ValueError("jump landing contact not observed")

    # Estimate launch speed right at takeoff (undo half-step gravity if sample was post-step).
    if takeoff_idx + 1 < land_idx:
        dt_step = samples[takeoff_idx + 1].t - samples[takeoff_idx].t
        g_est = max(0.0, (samples[takeoff_idx].vel[2] - samples[takeoff_idx + 1].vel[2]) / dt_step)
        launch_speed = samples[takeoff_idx].vel[2] + g_est * (samples[takeoff_idx].t - t0)
    else:
        launch_speed = samples[takeoff_idx].vel[2]
    apex = max(s.pos[2] for s in samples[takeoff_idx:land_idx + 1]) - z0
    duration = samples[land_idx].t - t0
    if launch_speed <= 0.0 or apex <= 0.0 or duration <= 0.0:
        raise ValueError("jump lacks positive upward displacement or duration")
    rec = {
        "launch_speed": float(launch_speed),
        "apex": float(apex),
        "duration": float(duration),
        "events": ["jump"],
    }
    return ExtractedManeuver("jump", rec, {"launch_sign": _sign_with_tol(launch_speed), "apex_sign": _sign_with_tol(apex)})


def extract_double_jump(samples):
    """Extract double_jump: second_impulse, apex, duration, events=['jump', 'double']."""
    _validate_trace(samples, 4)
    takeoff_idx = None
    double_idx = None
    for i, s in enumerate(samples):
        if takeoff_idx is None and ("jump" in s.events or (i > 0 and _is_floor_grounded(samples[i - 1]) and not _is_floor_grounded(s) and not _is_wall_contact(s) and s.vel[2] > 0.0)):
            takeoff_idx = i
        elif takeoff_idx is not None and double_idx is None and ("double" in s.events or (i > takeoff_idx and not _is_floor_grounded(s) and not _is_wall_contact(s) and s.vel[2] > samples[i - 1].vel[2] + 50.0)):
            double_idx = i
    if takeoff_idx is None or double_idx is None:
        raise ValueError("double_jump requires both jump and double events")
    land_idx = None
    for i in range(double_idx + 1, len(samples)):
        if _is_wall_contact(samples[i]):
            raise ValueError("double_jump interrupted by wall contact (wall_touch is not floor landing)")
        if _is_floor_grounded(samples[i]):
            land_idx = i
            break
    if land_idx is None:
        raise ValueError("double_jump landing contact not observed")

    z0 = samples[max(0, takeoff_idx - 1)].pos[2] if _is_floor_grounded(samples[max(0, takeoff_idx - 1)]) else samples[takeoff_idx].pos[2]
    t0 = samples[max(0, takeoff_idx - 1)].t if takeoff_idx > 0 and _is_floor_grounded(samples[takeoff_idx - 1]) else samples[takeoff_idx].t
    vz_before = samples[double_idx - 1].vel[2]
    vz_after = samples[double_idx].vel[2]
    # Add back step gravity if post-step sample available so second_impulse reflects true jump impulse.
    if double_idx + 1 < land_idx:
        dt_s = samples[double_idx + 1].t - samples[double_idx].t
        g_est = max(0.0, (samples[double_idx].vel[2] - samples[double_idx + 1].vel[2]) / dt_s)
        vz_after_impulse = vz_after + g_est * (samples[double_idx].t - samples[double_idx - 1].t)
    else:
        vz_after_impulse = vz_after
    second_impulse = vz_after_impulse - vz_before
    apex = max(s.pos[2] for s in samples[takeoff_idx:land_idx + 1]) - z0
    duration = samples[land_idx].t - t0
    if second_impulse <= 0.0 or apex <= 0.0 or duration <= 0.0:
        raise ValueError("double_jump lacks positive second impulse or apex")

    rec = {
        "second_impulse": float(second_impulse),
        "apex": float(apex),
        "duration": float(duration),
        "events": ["jump", "double"],
    }
    return ExtractedManeuver(
        "double_jump",
        rec,
        {"impulse_sign": _sign_with_tol(second_impulse), "vz_after_sign": _sign_with_tol(vz_after_impulse)},
    )


def extract_air_turn(samples):
    """Extract air_turn: turn_degrees, lateral_distance, exit_speed, events=['turn']."""
    _validate_trace(samples, 2)
    if any(_is_floor_grounded(s) or _is_wall_contact(s) for s in samples):
        raise ValueError("air_turn window must remain airborne without floor or wall contact")
    v0_hat = _unit_xy(samples[0].vel)
    v1_hat = _unit_xy(samples[-1].vel)
    cross = v0_hat[0] * v1_hat[1] - v0_hat[1] * v1_hat[0]
    dot = max(-1.0, min(1.0, v0_hat[0] * v1_hat[0] + v0_hat[1] * v1_hat[1]))
    signed_deg = math.degrees(math.atan2(cross, dot))
    left_hat = (-v0_hat[1], v0_hat[0])
    disp_xy = (samples[-1].pos[0] - samples[0].pos[0], samples[-1].pos[1] - samples[0].pos[1])
    signed_lat = disp_xy[0] * left_hat[0] + disp_xy[1] * left_hat[1]
    exit_speed = _speed_xy(samples[-1].vel)
    if abs(signed_deg) <= 1e-6 or abs(signed_lat) <= 1e-6:
        raise ValueError("air_turn shows no measurable lateral turn")

    rec = {
        "turn_degrees": float(abs(signed_deg)),
        "lateral_distance": float(abs(signed_lat)),
        "exit_speed": float(exit_speed),
        "events": ["turn"],
    }
    return ExtractedManeuver(
        "air_turn",
        rec,
        {"turn_sign": _sign_with_tol(signed_deg), "lateral_sign": _sign_with_tol(signed_lat)},
    )


def extract_slide(samples):
    """Extract slide: entry_speed, distance, duration, events=['slide']."""
    _validate_trace(samples, 2)
    start_idx = None
    for i, s in enumerate(samples):
        if s.sliding or "slide" in s.events:
            start_idx = i
            break
    if start_idx is None:
        raise ValueError("slide entry not observed")
    end_idx = start_idx
    for i in range(start_idx + 1, len(samples)):
        end_idx = i
        if not samples[i].sliding and "slide" not in samples[i].events:
            break
    if end_idx <= start_idx:
        raise ValueError("slide duration requires at least two samples")

    entry_ref = samples[max(0, start_idx - 1)] if start_idx > 0 and _speed_xy(samples[start_idx - 1].vel) > 1e-6 else samples[start_idx]
    entry_speed = _speed_xy(entry_ref.vel)
    dir0 = _unit_xy(entry_ref.vel)
    p_start = samples[max(0, start_idx - 1)].pos if start_idx > 0 else samples[start_idx].pos
    t_start = samples[max(0, start_idx - 1)].t if start_idx > 0 else samples[start_idx].t
    disp = (samples[end_idx].pos[0] - p_start[0], samples[end_idx].pos[1] - p_start[1])
    dist = math.hypot(disp[0], disp[1])
    duration = samples[end_idx].t - t_start
    if entry_speed <= 0.0 or dist <= 0.0 or duration <= 0.0:
        raise ValueError("invalid slide observables")

    rec = {
        "entry_speed": float(entry_speed),
        "distance": float(dist),
        "duration": float(duration),
        "events": ["slide"],
    }
    return ExtractedManeuver("slide", rec, {"along_sign": _sign_with_tol(disp[0] * dir0[0] + disp[1] * dir0[1])})


def extract_wall_run(samples):
    """Extract wall_run: distance, duration, height_change, events=['wall']."""
    _validate_trace(samples, 2)
    on_wall = [i for i, s in enumerate(samples) if s.wall_normal is not None or "wall" in s.events]
    if len(on_wall) < 2:
        raise ValueError("wall_run requires sustained wall contact (>= 2 samples)")
    i0, i1 = on_wall[0], on_wall[-1]
    n_wall = samples[i0].wall_normal
    if n_wall is None:
        raise ValueError("wall_run missing wall_normal")
    # Horizontal wall tangent right-hand orthogonal to wall normal
    tang = _unit_xy((-n_wall[1], n_wall[0], 0.0))
    disp = (samples[i1].pos[0] - samples[i0].pos[0], samples[i1].pos[1] - samples[i0].pos[1])
    dist = math.hypot(disp[0], disp[1])
    duration = samples[i1].t - samples[i0].t
    dz = samples[i1].pos[2] - samples[i0].pos[2]
    if dist <= 0.0 or duration <= 0.0:
        raise ValueError("wall_run lacks positive distance or duration")
    along = disp[0] * tang[0] + disp[1] * tang[1]
    rec = {
        "distance": float(dist),
        "duration": float(duration),
        "height_change": float(abs(dz)),
        "events": ["wall"],
    }
    return ExtractedManeuver(
        "wall_run",
        rec,
        {"tangent_sign": _sign_with_tol(along), "height_sign": _sign_with_tol(dz, tol=1e-3)},
    )


def extract_wall_kick(samples):
    """Extract wall_kick: outward_speed, upward_speed, range, events=['wall', 'kick']."""
    _validate_trace(samples, 3)
    wall_idx = None
    kick_idx = None
    for i, s in enumerate(samples):
        if s.wall_normal is not None and wall_idx is None:
            wall_idx = i
        if "kick" in s.events:
            kick_idx = i
            break
    if wall_idx is None or kick_idx is None or kick_idx == 0:
        raise ValueError("wall_kick requires wall contact followed by kick event")
    # Last wall normal before kick
    n_wall = None
    for i in range(kick_idx - 1, -1, -1):
        if samples[i].wall_normal is not None:
            n_wall = samples[i].wall_normal
            break
    if n_wall is None:
        raise ValueError("wall_kick missing pre-kick wall normal")
    n_xy = _unit_xy(n_wall)

    end_idx = len(samples) - 1
    for i in range(kick_idx + 1, len(samples)):
        if _is_floor_grounded(samples[i]):
            end_idx = i
            break

    v_kick = samples[kick_idx].vel
    outward_signed = v_kick[0] * n_xy[0] + v_kick[1] * n_xy[1]
    # Add back step gravity if airborne on next sample to recover launch upward speed
    if kick_idx + 1 < len(samples) and not _is_floor_grounded(samples[kick_idx + 1]) and not _is_wall_contact(samples[kick_idx + 1]):
        dt_k = samples[kick_idx + 1].t - samples[kick_idx].t
        g_est = max(0.0, (samples[kick_idx].vel[2] - samples[kick_idx + 1].vel[2]) / dt_k)
        upward_signed = v_kick[2] + g_est * (samples[kick_idx].t - samples[kick_idx - 1].t)
    else:
        upward_signed = v_kick[2]

    kick_range = _dist_xy(samples[kick_idx - 1].pos, samples[end_idx].pos)
    if outward_signed <= 0.0 or upward_signed <= 0.0 or kick_range <= 0.0:
        raise ValueError("wall_kick must push outward and upward with positive range")

    rec = {
        "outward_speed": float(outward_signed),
        "upward_speed": float(upward_signed),
        "range": float(kick_range),
        "events": ["wall", "kick"],
    }
    return ExtractedManeuver(
        "wall_kick",
        rec,
        {"outward_sign": _sign_with_tol(outward_signed), "upward_sign": _sign_with_tol(upward_signed)},
    )


def extract_collision(samples):
    """Extract collision: contact_time, travel, tangential_speed, events=['impact']."""
    _validate_trace(samples, 2)
    imp_idx = None
    for i in range(1, len(samples)):
        if samples[i].impact is not None or "impact" in samples[i].events:
            imp_idx = i
            break
    if imp_idx is None:
        raise ValueError("collision impact event not observed")

    imp = samples[imp_idx].impact
    if imp is not None:
        contact_time = (samples[imp_idx - 1].t - samples[0].t) + float(imp["time"])
        hit_pos = tuple(float(x) for x in imp["at"])
        n_wall = tuple(float(x) for x in imp["normal"])
        approach = tuple(float(x) for x in imp["approach"])
        tangent_vec = tuple(float(x) for x in imp["tangent"])
        tang_speed = _speed_xy(tangent_vec)
    else:
        contact_time = samples[imp_idx].t - samples[0].t
        hit_pos = samples[imp_idx].pos
        approach = samples[imp_idx - 1].vel
        v_post = samples[imp_idx].vel
        dv = (v_post[0] - approach[0], v_post[1] - approach[1], 0.0)
        n_xy = _unit_xy(dv)
        n_wall = (n_xy[0], n_xy[1], 0.0)
        tangent_vec = (v_post[0], v_post[1], 0.0)
        tang_speed = _speed_xy(v_post)

    travel = _dist_xy(samples[0].pos, hit_pos)
    if contact_time <= 0.0 or travel <= 0.0:
        raise ValueError("collision requires positive contact_time and travel")
    n_xy = _unit_xy(n_wall)
    approach_dot = approach[0] * n_xy[0] + approach[1] * n_xy[1]
    t_hat = (-n_xy[1], n_xy[0])
    tang_signed = tangent_vec[0] * t_hat[0] + tangent_vec[1] * t_hat[1]
    # Snap tiny floating noise to exact 0.0 for head-on collision rule in motion_gate.py
    if tang_speed < 1e-6:
        tang_speed = 0.0
        tang_signed = 0.0

    rec = {
        "contact_time": float(contact_time),
        "travel": float(travel),
        "tangential_speed": float(tang_speed),
        "events": ["impact"],
    }
    return ExtractedManeuver(
        "collision",
        rec,
        {"approach_into_wall_sign": _sign_with_tol(approach_dot), "tangential_sign": _sign_with_tol(tang_signed, tol=1e-4)},
    )


EXTRACTORS = {
    "sprint": extract_sprint,
    "brake": extract_brake,
    "freefall": extract_freefall,
    "jump": extract_jump,
    "double_jump": extract_double_jump,
    "air_turn": extract_air_turn,
    "slide": extract_slide,
    "wall_run": extract_wall_run,
    "wall_kick": extract_wall_kick,
    "collision": extract_collision,
}


def pair_with_direction_check(real_ext, sim_ext):
    """Compare real vs sim ExtractedManeuver enforcing docs/MOTION_GATE.md Rule 3.

    Returns dict with score, event_match, direction_ok, and motion_gate pair payload.
    Opposite discrete directions yield direction_ok=False even if scalar magnitudes match.
    """
    if not isinstance(real_ext, ExtractedManeuver) or not isinstance(sim_ext, ExtractedManeuver):
        raise TypeError("expected ExtractedManeuver instances")
    if real_ext.skill != sim_ext.skill:
        raise ValueError(f"skill mismatch: {real_ext.skill} vs {sim_ext.skill}")
    score, event_match = motion_gate.trial_score(real_ext.skill, real_ext.record, sim_ext.record)
    direction_ok = real_ext.direction == sim_ext.direction
    return {
        "skill": real_ext.skill,
        "score": float(score) if direction_ok else 0.0,
        "raw_magnitude_score": float(score),
        "event_match": bool(event_match),
        "direction_ok": bool(direction_ok),
        "real_direction": dict(real_ext.direction),
        "sim_direction": dict(sim_ext.direction),
        "pair": {"real": dict(real_ext.record), "sim": dict(sim_ext.record)},
    }


def build_session_row(session_id, source_id, revision, real_traces, sim_traces,
                      *, origin="heldout_real", independent=True, observation="original"):
    """Extract all 10 maneuvers for one session and emit a motion_gate row + direction audit.

    Raises ValueError if any of the 10 maneuvers is missing or lacks valid transitions.
    Never masks direction mismatches: returns (row, audit) where audit['all_directions_ok']
    must be checked alongside motion_gate.evaluate().
    """
    if observation not in ("original","observation22"):
        raise ValueError("unknown observation protocol")
    required_skills = set(EXTRACTORS.keys())
    if set(real_traces.keys()) != required_skills or set(sim_traces.keys()) != required_skills:
        raise ValueError("real_traces and sim_traces must contain all 10 motion-90-v1 maneuvers")
    pairs = {}
    audit = {"session": str(session_id), "direction_failures": [], "per_skill": {}}
    for skill, fn in EXTRACTORS.items():
        if observation == "observation22":
            from observation22 import paired
            r_ext, s_ext, method = paired(skill, real_traces[skill], sim_traces[skill])
        else:
            method = "original"
            r_ext = fn(real_traces[skill])
            s_ext = fn(sim_traces[skill])
        compared = pair_with_direction_check(r_ext, s_ext)
        if not compared["direction_ok"]:
            audit["direction_failures"].append(skill)
        audit["per_skill"][skill] = {
            "method": method,
            "score": compared["score"],
            "raw_magnitude_score": compared["raw_magnitude_score"],
            "event_match": compared["event_match"],
            "direction_ok": compared["direction_ok"],
        }
        pairs[skill] = compared["pair"]
    audit["all_directions_ok"] = len(audit["direction_failures"]) == 0
    row = {
        "session": str(session_id),
        "source_id": str(source_id),
        "origin": str(origin),
        "independent": bool(independent),
        "revision": str(revision),
        "pairs": pairs,
    }
    return row, audit


def _arena_grounded(arena):
    c = arena.cfg
    h = arena.half(arena.hull_low)
    skin = c["skin"]
    floor = arena.geo.trace(
        arena.feet + np.array([0.0, 0.0, h[2]]),
        np.array([0.0, 0.0, -skin * 4.0]),
        h - skin,
        arena.mode,
    )
    return bool(floor and floor[1][2] >= c["floor_z"] and arena.vel[2] <= 0.0)


def record_arena_rollout(arena, step_specs, *, start_feet, start_vel=(0.0, 0.0, 0.0), start_crouch=False):
    """Run headless_arena.Arena through step_specs and emit standardized TraceSamples."""
    arena.reset(start_feet, crouch=start_crouch)
    arena.vel[:] = np.asarray(start_vel, dtype=float)
    dt = 1.0 / float(arena.cfg["hz"])
    samples = [
        TraceSample(
            t=0.0,
            pos=tuple(float(x) for x in arena.feet),
            vel=tuple(float(x) for x in arena.vel),
            grounded=_arena_grounded(arena),
            crouched=bool(arena.crouched),
            sliding=bool(arena.in_slide),
            wall_normal=None if arena.wall_normal is None else tuple(float(x) for x in arena.wall_normal),
            events=(),
        )
    ]
    for i, kwargs in enumerate(step_specs, start=1):
        arena.step(**kwargs)
        imp = None
        if arena.last_impact is not None:
            imp = {
                "time": float(arena.last_impact["time"]),
                "normal": tuple(float(x) for x in arena.last_impact["normal"]),
                "at": tuple(float(x) for x in arena.last_impact["at"]),
                "approach": tuple(float(x) for x in arena.last_impact["approach"]),
                "tangent": tuple(float(x) for x in arena.last_impact["tangent"]),
            }
        gt = None if arena.ground_transition is None else (str(arena.ground_transition[0]), float(arena.ground_transition[1]))
        samples.append(
            TraceSample(
                t=i * dt,
                pos=tuple(float(x) for x in arena.feet),
                vel=tuple(float(x) for x in arena.vel),
                grounded=_arena_grounded(arena),
                crouched=bool(arena.crouched),
                sliding=bool(arena.in_slide),
                wall_normal=None if arena.wall_normal is None else tuple(float(x) for x in arena.wall_normal),
                events=tuple(arena.events),
                ground_transition=gt,
                impact=imp,
            )
        )
    return samples
