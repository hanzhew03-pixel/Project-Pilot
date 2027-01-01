"""Candidate 144 Hz substep integration & causal input timing for air steering and wallrunning.

Units: HU, seconds, degrees, feet origin. Purely open-loop and causal:
never reads measured trajectories to steer or adjust simulator state.
Preserves all verified parameters (air_accel=500, projection=60, wall_speed=380,
wall_decay=3.57142857, wall_idle_decay=4, wall_vertical_decay=4, wall_down_speed=60,
level_wall, wall_down_curve, wall_pitch, kick_*).
"""
from dataclasses import dataclass
import math
import numpy as np

import dynamics5
import dynamics6
from series_math import world_axis


def _is_finite_real(value):
    if isinstance(value, (bool, np.bool_)):
        return False
    if not isinstance(value, (int, float, np.floating, np.integer)):
        return False
    return math.isfinite(float(value))


def _positive(value):
    return _is_finite_real(value) and value > 0


def _nonneg(value):
    return _is_finite_real(value) and value >= 0


def validate(cfg):
    """Validate optional air_substep and wall_substep candidate config blocks."""
    if "air_substep" in cfg:
        a = cfg["air_substep"]
        if (type(a) is not dict
                or "series" not in cfg
                or not _positive(a.get("rate"))
                or not _nonneg(a.get("input_delay", 0.0))
                or a.get("yaw_mode", "hold") not in ("linear", "hold")
                or type(a.get("standing_lurch", True)) is not bool):
            raise ValueError("invalid air_substep")
        if "delay_bounds" in a:
            bounds = a["delay_bounds"]
            if (not isinstance(bounds, list) or len(bounds) != 2
                    or not all(_nonneg(x) for x in bounds) or bounds[0] > bounds[1]):
                raise ValueError("invalid air_substep delay_bounds")
    if "wall_substep" in cfg:
        w = cfg["wall_substep"]
        if (type(w) is not dict
                or "wall_vertical_decay" not in cfg
                or not _positive(w.get("rate"))
                or type(w.get("midstep_entry", True)) is not bool
                or w.get("height_rule", "end") not in ("end", "trapezoid")
                or w.get("idle_vertical", "gravity") not in ("gravity", "decay")):
            raise ValueError("invalid wall_substep")


def unwrap_yaw_step(yaw0, yaw1, fraction):
    """Shortest-arc linear interpolation between yaw0 and yaw1 in degrees."""
    if not all(_is_finite_real(x) for x in (yaw0, yaw1, fraction)):
        raise ValueError("nonfinite yaw interpolation")
    diff = math.remainder(yaw1 - yaw0, 360.0)
    return yaw0 + diff * fraction


class CausalInputSchedule:
    """Strictly causal timestamped observation stream with optional response delay.

    Given timestamped input observations (t_k, direction_k, view_yaw_k) with
    nondecreasing t_k and configured delay >= 0:
    - yaw_mode='hold' (default): strictly effective-time causal; sample(t) uses
      ONLY observations with t_k <= t - delay.
    - yaw_mode='linear': strictly wall-clock causal; interpolates across [t0, t1]
      ONLY when BOTH t0 <= t - delay AND t1 <= t (both endpoints already observed
      at wall-clock time t). Whenever t1 > t (including delay == 0 or sparse
      streams where the right endpoint lies in the future), holds y0 with zero
      future leak.

    For pre-given full-step command ramps whose right endpoint is a known planned
    target (not an unobserved future sample), use PlannedInputSchedule instead.
    Never inspects simulator or measured trajectories.
    """

    def __init__(self, samples, *, delay=0.0, yaw_mode="hold",
                 pre_direction=(0.0, 0.0), pre_yaw=None):
        if not _nonneg(delay):
            raise ValueError("delay must be a finite nonnegative number")
        if yaw_mode not in ("linear", "hold"):
            raise ValueError("yaw_mode must be 'linear' or 'hold'")
        if not isinstance(samples, (list, tuple)) or not samples:
            raise ValueError("samples must be a nonempty sequence")
        parsed = []
        last_t = None
        for item in samples:
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                raise ValueError("each sample must be (t, direction, view_yaw)")
            t, direction, yaw = item
            if not _is_finite_real(t) or not _is_finite_real(yaw):
                raise ValueError("nonfinite sample time or yaw")
            if last_t is not None and t < last_t:
                raise ValueError("sample timestamps must be nondecreasing")
            if (not isinstance(direction, (list, tuple, np.ndarray))
                    or len(direction) != 2
                    or not all(_is_finite_real(float(x)) for x in direction)):
                raise ValueError("direction must be a finite 2-vector")
            parsed.append((float(t), (float(direction[0]), float(direction[1])), float(yaw)))
            last_t = float(t)
        if (not isinstance(pre_direction, (list, tuple, np.ndarray))
                or len(pre_direction) != 2
                or not all(_is_finite_real(float(x)) for x in pre_direction)):
            raise ValueError("pre_direction must be a finite 2-vector")
        if pre_yaw is not None and not _is_finite_real(pre_yaw):
            raise ValueError("pre_yaw must be finite or None")
        self.delay = float(delay)
        self.yaw_mode = yaw_mode
        self._samples = parsed
        self._pre_dir = (float(pre_direction[0]), float(pre_direction[1]))
        self._pre_yaw = parsed[0][2] if pre_yaw is None else float(pre_yaw)

    @property
    def start_time(self):
        return self._samples[0][0]

    def _locate(self, t_eff):
        s = self._samples
        lo, hi = 0, len(s) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if s[mid][0] <= t_eff:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def sample(self, t):
        """Return (direction, view_yaw) strictly causally at simulation time t."""
        if not _is_finite_real(t):
            raise ValueError("t must be finite")
        t_now = float(t)
        t_eff = t_now - self.delay
        s = self._samples
        if t_eff < s[0][0]:
            return self._pre_dir, self._pre_yaw
        if t_eff >= s[-1][0]:
            return s[-1][1], s[-1][2]
        lo = self._locate(t_eff)
        t0, d0, y0 = s[lo]
        if self.yaw_mode == "hold" or lo + 1 >= len(s):
            return d0, y0
        t1, _, y1 = s[lo + 1]
        # Never peek at an endpoint that has not yet been observed at wall-clock t.
        if t1 > t_now:
            return d0, y0
        if t1 <= t0:
            return d0, y1
        frac = (t_eff - t0) / (t1 - t0)
        return d0, unwrap_yaw_step(y0, y1, frac)


class PlannedInputSchedule(CausalInputSchedule):
    """Pre-given full-step / planned command trajectory (separate from observation streams).

    Use ONLY when segment endpoints [t_k, t_{k+1}] represent pre-specified command
    targets known before integrating the step (for example Arena.step(...,
    view_yaw=y_end, view_yaw_start=y_start) or synthetic analytical ramp tests).
    Must NOT be used to linearly interpolate unobserved future recorded samples.
    """

    def __init__(self, samples, *, delay=0.0, yaw_mode="linear",
                 pre_direction=(0.0, 0.0), pre_yaw=None):
        super().__init__(
            samples, delay=delay, yaw_mode=yaw_mode,
            pre_direction=pre_direction, pre_yaw=pre_yaw,
        )

    def sample(self, t):
        """Return (direction, view_yaw) along the pre-given command ramp at t - delay."""
        if not _is_finite_real(t):
            raise ValueError("t must be finite")
        t_eff = float(t) - self.delay
        s = self._samples
        if t_eff < s[0][0]:
            return self._pre_dir, self._pre_yaw
        if t_eff >= s[-1][0]:
            return s[-1][1], s[-1][2]
        lo = self._locate(t_eff)
        t0, d0, y0 = s[lo]
        if self.yaw_mode == "hold" or lo + 1 >= len(s):
            return d0, y0
        t1, _, y1 = s[lo + 1]
        if t1 <= t0:
            return d0, y1
        frac = (t_eff - t0) / (t1 - t0)
        return d0, unwrap_yaw_step(y0, y1, frac)


def standing_air_lurch(v, wish, cfg, air_age):
    """Standing side-edge lurch via clamped-chord vector blend using verified turn_curve.

    Zero new fitted parameters: derives both the 90-deg desired rotation angle
    phi90(air_age) and the chord impulse cap max_dv directly from the verified
    air_response.turn_curve knots and sprint speed:
        max_dv   = ||(along_0 - sprint, across_0)||            (~185.00 HU/s)
        phi90_k  = 2 * atan2(sprint - along_k, across_k)       if ||(along_k, across_k)|| < sprint - 1
                   atan2(across_k, along_k)                    otherwise
        k        = tan(phi90(air_age)),   f = k / (1 + k)
        v_blend  = (1 - f) * v_hat + f * w_hat
        v_target = speed * normalize(v_blend)
        dv       = clamp(v_target - v, max_dv)
        v_new    = v + dv

    Properties:
    - Exact identity at w_hat == +v_hat (returns None; zero drag).
    - Reproduces verified dynamics4 turn_curve at 90 deg across both the
      clamped early plateau (|v| = 221.7, |dv| = 185.0) and unclamped late
      decay (|v| = 260.0, |dv| < 185.0).
    - No norm(perp) branch cutoff at 180 deg: continuous between 179.999 deg
      and 180 deg everywhere away from the single antiparallel cancellation
      point f == 0.5 (which remains unmeasured by real 180-deg reverse trials).

    Returns updated 2D velocity array when triggered, else None.
    """
    a = cfg.get("air_response")
    v_arr = np.asarray(v, dtype=float)
    w_arr = np.asarray(wish, dtype=float)
    speed = float(np.linalg.norm(v_arr))
    w_norm = float(np.linalg.norm(w_arr))
    if a is None or air_age is None or speed <= 1e-12 or w_norm <= 1e-12:
        return None
    sprint = float(cfg["sprint"])
    if abs(speed - sprint) > float(a["speed_margin"]):
        return None
    knots = np.asarray(a["turn_curve"], dtype=float)
    if float(air_age) > float(knots[-1, 0]) + 0.5 / float(cfg["hz"]):
        return None
    v_hat = v_arr / speed
    w_hat = w_arr / w_norm
    if float(v_hat @ w_hat) >= 1.0 - 1e-9:
        return None
    max_dv = math.hypot(float(knots[0, 1]) - sprint, float(knots[0, 2]))
    phis = [
        2.0 * math.atan2(sprint - float(al), float(ac))
        if math.hypot(float(al), float(ac)) < sprint - 1.0
        else math.atan2(float(ac), float(al))
        for al, ac in knots[:, 1:]
    ]
    phi90 = float(np.interp(float(air_age), knots[:, 0], phis))
    k = math.tan(phi90)
    f = k / (1.0 + k)
    v_blend = (1.0 - f) * v_hat + f * w_hat
    n_blend = float(np.linalg.norm(v_blend))
    if n_blend <= 1e-9:
        v_target = -v_arr
    else:
        v_target = speed * (v_blend / n_blend)
    dv = v_target - v_arr
    dv_norm = float(np.linalg.norm(dv))
    if dv_norm > max_dv:
        dv = dv * (max_dv / dv_norm)
    return v_arr + dv


@dataclass(frozen=True)
class AirSubstepState:
    """Carried 144 Hz substep state across coarse 60 Hz steps."""

    v_sub: tuple
    rem: float
    t_grid: float


def air_steer_substep(v, dt, cfg, sampler, t0, state=None, *, rate=None):
    """Integrate continuous air steering on a carried high-rate (e.g. 144 Hz) grid.

    Uses verified dynamics5.steer (air_accel=500, projection=60) at each 1/rate
    boundary using ONLY causal inputs from sampler(t_grid_start).
    Over any common multiple of 1/hz and 1/rate (e.g. 5 ticks @ 60 Hz = 12 @ 144 Hz),
    matches native 144 Hz post-step integration to floating-point precision.
    """
    if not _positive(dt) or not _is_finite_real(t0):
        raise ValueError("invalid dt or t0")
    s5 = cfg["series"]
    if rate is None:
        rate = cfg.get("air_substep", {}).get("rate", cfg.get("start_hz", 144))
    if not _positive(rate):
        raise ValueError("invalid air substep rate")
    dt_sub = 1.0 / float(rate)

    if state is None:
        v_sub = np.asarray(v, dtype=float).copy()
        rem = 0.0
        t_grid = float(t0)
    else:
        v_sub = np.asarray(state.v_sub, dtype=float).copy()
        rem = float(state.rem)
        t_grid = float(state.t_grid)
        # If external velocity changed (e.g. impact/reset), resynchronize cleanly.
        if np.linalg.norm(np.asarray(v, dtype=float) - v_sub) > 1e-6:
            v_sub = np.asarray(v, dtype=float).copy()
            rem = 0.0
            t_grid = float(t0)

    disp = np.zeros(2, dtype=float)
    turned = False
    left = float(dt)
    eps = 1e-12
    while left > eps:
        if rem <= eps:
            direction, yaw = sampler(t_grid)
            wish = np.asarray(world_axis(yaw, direction[0], direction[1]), dtype=float)
            v_next = dynamics5.steer(v_sub, wish, dt_sub, s5)
            if np.linalg.norm(v_next - v_sub) > 1e-6:
                turned = True
            v_sub = v_next
            rem = dt_sub
            t_grid += dt_sub
        use = min(left, rem)
        disp += v_sub * use
        left -= use
        rem -= use
        if rem <= eps:
            rem = 0.0
    next_state = AirSubstepState(v_sub=(float(v_sub[0]), float(v_sub[1])),
                                 rem=rem, t_grid=t_grid)
    return disp, v_sub.copy(), turned, next_state


def simulate_air_turn(v0, duration, cfg, schedule, *, rate=None, coarse_hz=None):
    """Open-loop air-turn rollout returning motion-90-v1 air_turn quantities.

    Lateral distance is measured perpendicular to the initial velocity heading v0.
    """
    v_init = np.asarray(v0, dtype=float)
    if v_init.shape != (2,) or not np.isfinite(v_init).all():
        raise ValueError("v0 must be a finite 2-vector")
    speed0 = float(np.linalg.norm(v_init))
    if speed0 <= 0:
        raise ValueError("v0 must be nonzero")
    if not _positive(duration):
        raise ValueError("duration must be positive")
    if coarse_hz is None:
        coarse_hz = cfg["hz"]
    if not _positive(coarse_hz):
        raise ValueError("coarse_hz must be positive")
    fwd = v_init / speed0
    left_axis = np.array([-fwd[1], fwd[0]], dtype=float)

    dt = 1.0 / float(coarse_hz)
    pos = np.zeros(2, dtype=float)
    vel = v_init.copy()
    state = None
    t = 0.0
    turned = False
    while t < duration - 1e-12:
        step_dt = min(dt, duration - t)
        disp, vel, step_turned, state = air_steer_substep(
            vel, step_dt, cfg, schedule.sample, t, state=state, rate=rate
        )
        pos += disp
        turned = turned or step_turned
        t += step_dt

    exit_speed = float(np.linalg.norm(vel))
    cos_ang = max(-1.0, min(1.0, float((vel @ fwd) / max(exit_speed, 1e-12))))
    signed_turn = math.degrees(math.atan2(float(vel @ left_axis), float(vel @ fwd)))
    return {
        "forward_distance": float(pos @ fwd),
        "lateral_signed": float(pos @ left_axis),
        "lateral_distance": abs(float(pos @ left_axis)),
        "turn_signed_degrees": signed_turn,
        "turn_degrees": abs(signed_turn),
        "exit_speed": exit_speed,
        "final_pos": pos,
        "final_vel": vel,
        "turned": turned,
        "cos_turn": cos_ang,
    }


def delay_envelope(sim_fn, delay_bounds=(0.014, 0.056), nominal_delay=None, samples=9):
    """Evaluate open-loop sensitivity band across a measured causal delay range.

    sim_fn(delay) -> dict of numeric metrics (e.g. lateral_distance, turn_degrees,
    exit_speed). Never reads real trajectories or fits parameters.
    """
    if not callable(sim_fn):
        raise ValueError("sim_fn must be callable")
    if (not isinstance(delay_bounds, (list, tuple)) or len(delay_bounds) != 2
            or not all(_nonneg(x) for x in delay_bounds) or delay_bounds[0] > delay_bounds[1]):
        raise ValueError("invalid delay_bounds")
    if type(samples) is not int or samples < 2:
        raise ValueError("samples must be an int >= 2")
    lo, hi = float(delay_bounds[0]), float(delay_bounds[1])
    nom = 0.5 * (lo + hi) if nominal_delay is None else float(nominal_delay)
    if not (lo <= nom <= hi):
        raise ValueError("nominal_delay must lie within delay_bounds")

    grid = [lo + (hi - lo) * i / (samples - 1) for i in range(samples)]
    if all(abs(d - nom) > 1e-12 for d in grid):
        grid.append(nom)
    grid.sort()

    runs = [(d, sim_fn(d)) for d in grid]
    nom_metrics = sim_fn(nom)
    keys = [k for k, v in nom_metrics.items() if _is_finite_real(v)]
    summary = {}
    for key in keys:
        vals = [float(r[key]) for _, r in runs]
        vmin, vmax = min(vals), max(vals)
        vnom = float(nom_metrics[key])
        half_span = 0.5 * (vmax - vmin)
        rel_half = half_span / abs(vnom) if abs(vnom) > 1e-12 else math.inf
        summary[key] = {
            "min": vmin,
            "nominal": vnom,
            "max": vmax,
            "half_span": half_span,
            "relative_half_span": rel_half,
        }
    return {
        "delay_bounds": (lo, hi),
        "nominal_delay": nom,
        "samples": len(grid),
        "metrics": summary,
    }


def _wall_tangential_step(v_tan, target, dt, cfg):
    decay = cfg["wall_decay"] if target else cfg.get("wall_idle_decay", cfg["wall_decay"])
    return target + (v_tan - target) * math.exp(-decay * dt)


def wall_vertical_exact_step(vz, dt, base_rate, sink, rise_cutoff=None, rise_decay=None):
    """Advance wall vertical velocity over dt with exact rise_cutoff crossing.

    Preserves the verified piecewise exponential vertical decay law.
    """
    if not all(_is_finite_real(x) for x in (vz, dt, base_rate, sink)):
        raise ValueError("nonfinite wall vertical parameters")
    if dt < 0 or base_rate <= 0 or sink <= 0:
        raise ValueError("invalid wall vertical step")
    if dt == 0.0:
        return float(vz)
    if rise_cutoff is not None and rise_decay is not None and vz > rise_cutoff:
        end = (vz + sink) * math.exp(-rise_decay * dt) - sink
        if end < rise_cutoff:
            t_cross = math.log((vz + sink) / (rise_cutoff + sink)) / rise_decay
            rem = max(0.0, dt - t_cross)
            return (rise_cutoff + sink) * math.exp(-base_rate * rem) - sink
        return end
    return (vz + sink) * math.exp(-base_rate * dt) - sink


@dataclass(frozen=True)
class WallSubstepState:
    """Carried 144 Hz wallrun substep state across coarse 60 Hz steps."""

    v_tan: float
    vz: float
    rem: float
    start_vz: float | None = None


def wall_step_substep(v_tan, vz, target, dt, cfg, *, wall_age=0.0, level=None,
                      pitched=False, view_pitch=None, turning=False,
                      vertical_wall=True, state=None, rate=None,
                       idle_vertical=None, release_at_end=False):
    """Integrate wallrun tangential & vertical motion on a carried 144 Hz grid.

    Preserves all verified wallrun exponential laws and wall_pitch envelope.
    Handles exact rise_cutoff crossing and exact mid-step wall_limit expiry.
    Returns (tan_disp, z_disp, v_tan_end, vz_end, used_dt, hit_limit, next_state).
    """
    if type(release_at_end) is not bool:
        raise ValueError("release_at_end must be boolean")
    if not all(_is_finite_real(x) for x in (v_tan, vz, target, dt, wall_age)):
        raise ValueError("nonfinite wall step input")
    if dt <= 0 or wall_age < 0:
        raise ValueError("invalid dt or wall_age")
    wcfg = cfg.get("wall_substep", {})
    if rate is None:
        rate = wcfg.get("rate", cfg.get("start_hz", 144))
    if not _positive(rate):
        raise ValueError("invalid wall substep rate")
    if idle_vertical is None:
        idle_vertical = wcfg.get("idle_vertical", "gravity")
    if idle_vertical not in ("gravity", "decay"):
        raise ValueError("invalid idle_vertical mode")

    avail = max(0.0, float(cfg["wall_limit"]) - float(wall_age))
    used_dt = min(float(dt), avail)
    hit_limit = used_dt < float(dt) - 1e-12
    if used_dt <= 1e-12:
        return 0.0, 0.0, float(v_tan), float(vz), 0.0, True, None

    dt_sub = 1.0 / float(rate)
    if state is None:
        vt = float(v_tan)
        vz_cur = float(vz)
        rem = 0.0
    else:
        vt = float(state.v_tan)
        vz_cur = float(state.vz)
        rem = float(state.rem)
        if abs(float(v_tan) - vt) > 1e-5 or abs(float(vz) - vz_cur) > 1e-5:
            vt = float(v_tan)
            vz_cur = float(vz)
            rem = 0.0

    use_level = bool(level and not turning and vertical_wall)
    base_rate = float(cfg["wall_vertical_decay"])
    sink = float(level["sink"]) if use_level else float(cfg["wall_down_speed"])
    rise_cutoff = float(level["rise_cutoff"]) if use_level else None
    rise_decay = float(level["rise_decay"]) if use_level else None
    apply_cap = bool(pitched and use_level)
    driving = abs(float(target)) > 1e-6
    gravity = float(cfg["gravity"])

    tan_disp = 0.0
    z_disp = 0.0
    start_vz = state.start_vz if state and rem > 0 and state.start_vz is not None else vz_cur
    trapezoid = wcfg.get("height_rule") == "trapezoid"
    left = used_dt
    eps = 1e-12
    while left > eps:
        if rem <= eps:
            start_vz = vz_cur
            # A recorded release at this tick boundary replaces the last
            # newly started native substep. Never rewind a carried remainder.
            idle_edge = release_at_end and avail > dt + eps and left <= dt_sub + eps
            active = driving and not idle_edge
            vt = _wall_tangential_step(vt, 0. if idle_edge else float(target), dt_sub, cfg)
            if active or idle_vertical == "decay":
                vz_cur = wall_vertical_exact_step(
                    vz_cur, dt_sub, base_rate, sink, rise_cutoff, rise_decay
                )
                if active and apply_cap:
                    vt, vz_cur = dynamics6.cap(cfg, view_pitch, vt, vz_cur)
            else:
                vz_cur = vz_cur - gravity * dt_sub
            rem = dt_sub
        use = min(left, rem)
        tan_disp += vt * use
        if trapezoid:
            z_disp += (vz_cur + (start_vz-vz_cur)*(rem-.5*use)/dt_sub)*use
        else:
            z_disp += vz_cur * use
        left -= use
        rem -= use
        if rem <= eps:
            rem = 0.0

    next_state = None if hit_limit else WallSubstepState(v_tan=vt, vz=vz_cur, rem=rem, start_vz=start_vz)
    return tan_disp, z_disp, vt, vz_cur, used_dt, hit_limit, next_state


def analyze_wall_segments(events):
    """Analyze chronological wallrun event records across entry, release, and detach.

    Expects a list of dicts with keys: kind in {'wall_start','key_release',
    'wall_detach','wall_kick'}, t, pos (3,), vel (3,). Validates chronological
    ordering and computes per-segment duration, height change, horizontal travel,
    and velocity deltas for entry->release, release->detach, and entry->detach.
    """
    valid_kinds = {"wall_start", "key_release", "wall_detach", "wall_kick"}
    if not isinstance(events, list) or len(events) < 2:
        raise ValueError("events must be a list with at least start and end")
    by_kind = {}
    last_t = None
    for row in events:
        if not isinstance(row, dict):
            raise ValueError("each event must be a dict")
        kind = row.get("kind")
        if kind not in valid_kinds:
            raise ValueError(f"unknown wall event kind: {kind!r}")
        if kind in by_kind:
            raise ValueError(f"duplicate wall event kind: {kind}")
        t = row.get("t")
        if not _is_finite_real(t):
            raise ValueError("event time must be finite")
        if last_t is not None and t < last_t:
            raise ValueError("events must be chronologically nondecreasing")
        pos = np.asarray(row.get("pos"), dtype=float)
        vel = np.asarray(row.get("vel"), dtype=float)
        if pos.shape != (3,) or vel.shape != (3,) or not (np.isfinite(pos).all() and np.isfinite(vel).all()):
            raise ValueError("pos and vel must be finite 3-vectors")
        by_kind[kind] = {"t": float(t), "pos": pos, "vel": vel}
        last_t = float(t)

    if "wall_start" not in by_kind:
        raise ValueError("missing wall_start event")
    end_kind = "wall_kick" if "wall_kick" in by_kind else "wall_detach"
    if end_kind not in by_kind or ("wall_kick" in by_kind and "wall_detach" in by_kind):
        raise ValueError("must have exactly one terminal event (wall_detach or wall_kick)")

    def _seg(a, b):
        dpos = b["pos"] - a["pos"]
        return {
            "duration": b["t"] - a["t"],
            "height_change": float(dpos[2]),
            "horizontal_chord": float(np.linalg.norm(dpos[:2])),
            "vz_start": float(a["vel"][2]),
            "vz_end": float(b["vel"][2]),
            "v_horiz_start": float(np.linalg.norm(a["vel"][:2])),
            "v_horiz_end": float(np.linalg.norm(b["vel"][:2])),
        }

    start = by_kind["wall_start"]
    end = by_kind[end_kind]
    out = {
        "terminal_kind": end_kind,
        "total": _seg(start, end),
    }
    if "key_release" in by_kind:
        rel = by_kind["key_release"]
        if not (start["t"] <= rel["t"] <= end["t"]):
            raise ValueError("key_release must lie between wall_start and terminal event")
        out["entry_to_release"] = _seg(start, rel)
        out["release_to_end"] = _seg(rel, end)
    return out
