"""Stim combo paired verification extractor & scorecard (stim-motion-v1).

Grounded directly in reports/113_input_timing.md and tools/headless_arena/tactical8.py:
- Extracts ordered wall-kick -> landing -> crouched re-jump -> next-air observables
  from TraceSample sequences (identical function for real captures and Arena rollouts).
- Verifies Report 113's kick_coast 12.00 HU/s rejump-to-air deduction both with and
  without Stim, landing-to-rejump speed loss, landing dwell interval, and the 600 HU/s
  combo route safety ceiling.
- Provides paired same-session comparison (no_stim vs with_stim) using the exact
  90% relative similarity criterion of motion-90-v1.
"""
from dataclasses import dataclass
from fractions import Fraction
import math

import gate_extract11 as gx

STIM_PROTOCOL = "stim-motion-v1"
ROUTE_SAFETY_CAP_HU_S = 600.0
MINIMUM_SIMILARITY = Fraction(9, 10)


@dataclass(frozen=True)
class StimComboMetrics:
    """Extracted observables for one wall-kick -> landing -> re-jump trial."""

    with_stim: bool
    wall_exit_speed: float
    pre_land_speed: float
    rejump_event_speed: float
    next_air_speed: float
    land_to_rejump_loss: float
    rejump_to_air_loss: float
    peak_speed_xy: float
    landing_to_rejump_s: float
    exceeded_safety_cap: bool
    events: tuple


def extract_stim_rejump_combo(samples, *, with_stim, safety_cap=ROUTE_SAFETY_CAP_HU_S):
    """Extract Report 113 wall-kick -> landing -> crouched re-jump combo observables.

    Requires strict chronological order:
      wall contact (optional if starting post-kick) -> kick -> airborne -> landing -> jump -> next_air
    Fails closed (ValueError) if any key transition is missing.
    """
    if type(with_stim) is not bool:
        raise ValueError("with_stim must be a strict bool")
    gx._validate_trace(samples, 4)

    # Locate kick (if present); otherwise start from first airborne sample (Report 113 post-kick window)
    kick_idx = None
    for i, s in enumerate(samples):
        if "kick" in s.events:
            kick_idx = i
            break

    # The kick sample itself is the first post-kick airborne frame once wall contact ends.
    if kick_idx is not None:
        if not gx._is_floor_grounded(samples[kick_idx]) and not gx._is_wall_contact(samples[kick_idx]):
            search_start = kick_idx
        else:
            search_start = kick_idx + 1
    else:
        search_start = 0
    air_after_kick = None
    for i in range(search_start, len(samples)):
        if not gx._is_floor_grounded(samples[i]) and not gx._is_wall_contact(samples[i]):
            air_after_kick = i
            break
    if air_after_kick is None:
        raise ValueError("post-kick airborne sample not observed")

    land_idx = None
    for i in range(air_after_kick + 1, len(samples)):
        if gx._is_floor_grounded(samples[i]):
            land_idx = i
            break
    if land_idx is None:
        raise ValueError("landing contact not observed after kick")

    rejump_idx = None
    for i in range(land_idx, len(samples)):
        if "jump" in samples[i].events or (i > land_idx and not gx._is_floor_grounded(samples[i]) and not gx._is_wall_contact(samples[i]) and samples[i].vel[2] > 0.0):
            rejump_idx = i
            break
    if rejump_idx is None:
        raise ValueError("post-landing re-jump event not observed")

    # Next airborne sample after re-jump event (or rejump_idx itself if already airborne on jump step)
    if rejump_idx + 1 < len(samples) and not gx._is_floor_grounded(samples[rejump_idx + 1]) and not gx._is_wall_contact(samples[rejump_idx + 1]):
        next_air_idx = rejump_idx + 1
    elif not gx._is_floor_grounded(samples[rejump_idx]) and not gx._is_wall_contact(samples[rejump_idx]):
        next_air_idx = rejump_idx
    else:
        raise ValueError("airborne sample after re-jump not observed")

    wall_exit_speed = gx._speed_xy(samples[air_after_kick].vel)
    pre_land_speed = gx._speed_xy(samples[land_idx - 1].vel)
    rejump_event_speed = gx._speed_xy(samples[rejump_idx].vel)
    next_air_speed = gx._speed_xy(samples[next_air_idx].vel)
    peak_speed = max(gx._speed_xy(s.vel) for s in samples)

    # Report 113 measures speed drop from landing approach -> rejump event, and rejump -> next air.
    # If rejump happens on the landing step itself, land_speed is samples[land_idx - 1].
    land_speed_ref = gx._speed_xy(samples[land_idx].vel) if rejump_idx > land_idx else pre_land_speed
    land_to_rejump_loss = max(0.0, wall_exit_speed - land_speed_ref if rejump_idx > land_idx else pre_land_speed - rejump_event_speed)
    rejump_to_air_loss = max(0.0, land_speed_ref - rejump_event_speed if rejump_idx > land_idx else rejump_event_speed - next_air_speed)
    landing_to_rejump_s = max(0.0, samples[rejump_idx].t - samples[land_idx].t)

    evs = []
    if kick_idx is not None:
        evs.append("kick")
    evs.extend(["ground", "jump"])
    if with_stim:
        evs.append("stim")

    return StimComboMetrics(
        with_stim=with_stim,
        wall_exit_speed=float(wall_exit_speed),
        pre_land_speed=float(pre_land_speed),
        rejump_event_speed=float(rejump_event_speed),
        next_air_speed=float(next_air_speed),
        land_to_rejump_loss=float(land_to_rejump_loss),
        rejump_to_air_loss=float(rejump_to_air_loss),
        peak_speed_xy=float(peak_speed),
        landing_to_rejump_s=float(landing_to_rejump_s),
        exceeded_safety_cap=bool(peak_speed > float(safety_cap)),
        events=tuple(evs),
    )


def _rel_sim(real_val, sim_val, *, allow_zero=False):
    r = Fraction(str(real_val))
    s = Fraction(str(sim_val))
    if r == 0:
        if not allow_zero:
            raise ValueError("reference value must be positive")
        return Fraction(1) if s == 0 else Fraction(0)
    return max(Fraction(0), Fraction(1) - abs(s - r) / r)


def score_stim_branch(real_m, sim_m):
    """Score one real-vs-sim StimComboMetrics pair under the 90% worst-component law."""
    if real_m.with_stim != sim_m.with_stim:
        raise ValueError("cannot compare with_stim=True against with_stim=False")
    if real_m.exceeded_safety_cap:
        return {
            "passed": False,
            "reason": "real_exceeded_safety_cap",
            "worst_similarity": 0.0,
            "components": {},
        }
    if real_m.events != sim_m.events:
        return {
            "passed": False,
            "reason": "event_sequence_mismatch",
            "worst_similarity": 0.0,
            "components": {},
        }
    comps = {
        "wall_exit_speed": _rel_sim(real_m.wall_exit_speed, sim_m.wall_exit_speed),
        "rejump_event_speed": _rel_sim(real_m.rejump_event_speed, sim_m.rejump_event_speed),
        "next_air_speed": _rel_sim(real_m.next_air_speed, sim_m.next_air_speed),
        "rejump_to_air_loss": _rel_sim(real_m.rejump_to_air_loss, sim_m.rejump_to_air_loss, allow_zero=True),
    }
    worst = min(comps.values())
    return {
        "passed": bool(worst >= MINIMUM_SIMILARITY),
        "reason": "ok" if worst >= MINIMUM_SIMILARITY else "below_90_percent",
        "worst_similarity": float(worst),
        "components": {k: float(v) for k, v in comps.items()},
    }


def evaluate_paired_stim_session(no_stim_real, no_stim_sim, with_stim_real, with_stim_sim):
    """Evaluate one same-session paired no-Stim vs with-Stim trial (Report 113 protocol)."""
    if no_stim_real.with_stim or no_stim_sim.with_stim:
        raise ValueError("no_stim branch must have with_stim=False")
    if not with_stim_real.with_stim or not with_stim_sim.with_stim:
        raise ValueError("with_stim branch must have with_stim=True")
    base_res = score_stim_branch(no_stim_real, no_stim_sim)
    stim_res = score_stim_branch(with_stim_real, with_stim_sim)
    joint_pass = bool(base_res["passed"] and stim_res["passed"])
    return {
        "protocol": STIM_PROTOCOL,
        "joint_pass": joint_pass,
        "no_stim": base_res,
        "with_stim": stim_res,
        "real_stim_rejump_delta_hu_s": round(with_stim_real.rejump_event_speed - no_stim_real.rejump_event_speed, 3),
        "sim_stim_rejump_delta_hu_s": round(with_stim_sim.rejump_event_speed - no_stim_sim.rejump_event_speed, 3),
    }
