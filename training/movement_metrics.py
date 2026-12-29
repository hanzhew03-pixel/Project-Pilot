"""D-024 / D-026 / D-029 rich movement retention, slide-hop, and bunny-hop diagnostics.

Implements exact measurement formulas from docs/SPEED_RETENTION.md and
docs/DUEL_METRICS.md on standardized decision-step or physics-step histories:
- Gap-aware (> 125 ms) continuous segment splitting
- Fastest continuous 1.0 s window mean horizontal speed
- Longest continuous high-speed (>= 260 HU/s) streak and time ratio
- Per-transition speed retention ratio (0.5 s trough / v_pre) and recovery time
  to 95% of v_pre within 1.0 s for wall, kick, slide, jump, and landing events
- D-026 slide-hop counter (true slide state -> jump) and bunny-hop chain length
  (excluding double-jumps and ledge drops)
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class StepRecord:
    """One timestamped trajectory sample for movement quality diagnostics."""

    t: float
    speed_xy: float
    grounded: bool
    in_slide: bool
    wall_running: bool
    events: tuple = ()


def _split_segments(records, max_gap_s=0.125):
    """Split samples into continuous segments whenever dt > max_gap_s."""
    if not records:
        return []
    segs = [[records[0]]]
    for prev, cur in zip(records, records[1:]):
        dt = cur.t - prev.t
        if dt <= 0.0:
            raise ValueError("StepRecord timestamps must be strictly increasing")
        if dt > max_gap_s + 1e-9:
            segs.append([cur])
        else:
            segs[-1].append(cur)
    return segs


def _linear_speed_integral(seg, t0, t1):
    """Trapezoidal integral of speed_xy over [t0, t1] inside a continuous segment."""
    area = 0.0
    for a, b in zip(seg, seg[1:]):
        if b.t <= t0 or a.t >= t1:
            continue
        lo = max(a.t, t0)
        hi = min(b.t, t1)
        if hi <= lo:
            continue
        span = b.t - a.t
        v_lo = a.speed_xy + (b.speed_xy - a.speed_xy) * ((lo - a.t) / span)
        v_hi = a.speed_xy + (b.speed_xy - a.speed_xy) * ((hi - a.t) / span)
        area += 0.5 * (v_lo + v_hi) * (hi - lo)
    return area


def analyze_movement_episode(records, *, high_speed_ref=260.0, max_gap_s=0.125,
                             hop_ground_window_s=0.16):
    """Compute D-024 / D-026 / D-029 diagnostics for one episode trajectory."""
    if not records:
        raise ValueError("records must be non-empty")
    segs = _split_segments(records, max_gap_s=max_gap_s)

    total_time = 0.0
    high_time = 0.0
    longest_high_streak = 0.0
    best_1s_mean = None
    peak_speed = max(r.speed_xy for r in records)
    gap_drops = len(segs) - 1

    # Continuous integrals, streaks, and fastest 1.0 s window
    for seg in segs:
        if len(seg) < 2:
            continue
        cur_streak = 0.0
        for a, b in zip(seg, seg[1:]):
            dt = b.t - a.t
            total_time += dt
            if a.speed_xy >= high_speed_ref and b.speed_xy >= high_speed_ref:
                high_time += dt
                cur_streak += dt
                if cur_streak > longest_high_streak:
                    longest_high_streak = cur_streak
            else:
                cur_streak = 0.0
                # Partial crossing linear fraction
                if (a.speed_xy >= high_speed_ref) != (b.speed_xy >= high_speed_ref):
                    frac = (high_speed_ref - a.speed_xy) / (b.speed_xy - a.speed_xy)
                    frac = max(0.0, min(1.0, frac))
                    if a.speed_xy >= high_speed_ref:
                        high_time += dt * frac
                    else:
                        high_time += dt * (1.0 - frac)
                        cur_streak = dt * (1.0 - frac)
                        if cur_streak > longest_high_streak:
                            longest_high_streak = cur_streak

        if seg[-1].t - seg[0].t >= 1.0 - 1e-9:
            for r in seg:
                t_end = r.t + 1.0
                if t_end > seg[-1].t + 1e-9:
                    break
                mean_v = _linear_speed_integral(seg, r.t, min(t_end, seg[-1].t)) / 1.0
                if best_1s_mean is None or mean_v > best_1s_mean:
                    best_1s_mean = mean_v

    # D-024 per-event speed retention (0.5 s trough / v_pre) and 95% recovery within 1.0 s
    min_entry_speed = 0.80 * high_speed_ref
    event_stats = {
        k: {"ratios": [], "recovery_times": [], "dips": 0, "recovered": 0}
        for k in ("wall", "kick", "slide", "jump", "landing")
    }
    for seg in segs:
        for i in range(1, len(seg)):
            prev = seg[i - 1]
            cur = seg[i]
            if prev.speed_xy < min_entry_speed:
                continue
            # Require full 1.0 s post-event continuous coverage (docs/SPEED_RETENTION.md)
            if seg[-1].t - cur.t < 1.0 - 1e-9:
                continue
            detected = []
            if "wall" in cur.events or (not prev.wall_running and cur.wall_running):
                detected.append("wall")
            if "kick" in cur.events:
                detected.append("kick")
            if "slide" in cur.events or (not prev.in_slide and cur.in_slide):
                detected.append("slide")
            if "jump" in cur.events:
                detected.append("jump")
            if not prev.grounded and cur.grounded:
                detected.append("landing")
            if not detected:
                continue

            v_pre = prev.speed_xy
            # Min speed in [cur.t, cur.t + 0.5]
            trough = min(r.speed_xy for r in seg[i:] if r.t <= cur.t + 0.5 + 1e-9)
            ratio = trough / v_pre
            # Recovery from first dip below 0.95*v_pre to >= 0.95*v_pre within 1.0 s
            dip_thresh = 0.95 * v_pre
            dip_t = None
            rec_t = None
            for r in seg[i:]:
                if r.t > cur.t + 1.0 + 1e-9:
                    break
                if dip_t is None and r.speed_xy < dip_thresh:
                    dip_t = r.t
                elif dip_t is not None and r.speed_xy >= dip_thresh:
                    rec_t = r.t - dip_t
                    break
            for ev in detected:
                st = event_stats[ev]
                st["ratios"].append(ratio)
                if dip_t is not None:
                    st["dips"] += 1
                    if rec_t is not None:
                        st["recovered"] += 1
                        st["recovery_times"].append(rec_t)

    retention_summary = {}
    for ev, st in event_stats.items():
        if not st["ratios"]:
            retention_summary[ev] = {
                "count": 0,
                "median_retention_ratio": None,
                "dip_count": 0,
                "recovered_count": 0,
                "median_recovery_s": None,
            }
        else:
            retention_summary[ev] = {
                "count": len(st["ratios"]),
                "median_retention_ratio": round(float(np.median(st["ratios"])), 4),
                "dip_count": st["dips"],
                "recovered_count": st["recovered"],
                "median_recovery_s": (
                    round(float(np.median(st["recovery_times"])), 4)
                    if st["recovery_times"] else None
                ),
            }

    # D-026 slide-hop & bunny-hop chain diagnostics (strictly excluding ordinary crouch & double-jump)
    slide_hop_count = 0
    max_plain_bhop = 0
    max_slide_bhop = 0
    for seg in segs:
        cur_plain = 0
        cur_slide = 0
        last_land_t = None
        saw_slide_since_land = False
        for i in range(1, len(seg)):
            prev, cur = seg[i - 1], seg[i]
            is_ground_jump = "jump" in cur.events and "double" not in cur.events
            if is_ground_jump and prev.in_slide:
                slide_hop_count += 1
            if not prev.grounded and cur.grounded:
                last_land_t = cur.t
                saw_slide_since_land = cur.in_slide
            elif cur.grounded and cur.in_slide:
                saw_slide_since_land = True

            if is_ground_jump and last_land_t is not None:
                ground_dwell = cur.t - last_land_t
                if ground_dwell <= hop_ground_window_s + 1e-9:
                    if prev.in_slide or saw_slide_since_land:
                        cur_slide += 1
                        cur_plain = 0
                        max_slide_bhop = max(max_slide_bhop, cur_slide)
                    else:
                        cur_plain += 1
                        cur_slide = 0
                        max_plain_bhop = max(max_plain_bhop, cur_plain)
                else:
                    cur_plain = 0
                    cur_slide = 0
                last_land_t = None
                saw_slide_since_land = False
            elif cur.grounded and last_land_t is not None and (cur.t - last_land_t) > hop_ground_window_s + 1e-9:
                cur_plain = 0
                cur_slide = 0

    return {
        "peak_speed_xy": round(float(peak_speed), 2),
        "best_1s_mean_speed_xy": None if best_1s_mean is None else round(float(best_1s_mean), 2),
        "high_speed_ratio": round(high_time / total_time, 4) if total_time > 0 else 0.0,
        "longest_high_speed_streak_s": round(float(longest_high_streak), 3),
        "gap_segments_dropped": gap_drops,
        "slide_hop_count": slide_hop_count,
        "max_plain_bhop_chain": max_plain_bhop,
        "max_slide_bhop_chain": max_slide_bhop,
        "event_retention": retention_summary,
    }
