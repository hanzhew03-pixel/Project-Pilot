"""Read-only 60 Hz per-physics-step rollout instrumentation (Batch 1A / D-057).

Observes every 60 Hz physics tick inside ``PilotArenaEnv.step`` without mutating
arena state, referee state, observations, rewards, or RNG. Measures:
- 60 Hz continuous same-wall segments with signed net along-wall displacement
  ``d_net`` (eliminating single-tick drops and back-and-forth ``abs()`` inflation).
- 60 Hz wall-kick speed retention, airborne leap distance, and 90-deg airborne
  wall-to-wall transfers.
- 60 Hz ground-contact wait ticks (landing -> ground jump dwell) and effective
  high-speed slide-hop / corner bunny-hop chains.
- 60 Hz high-speed (>= 300 HU/s) streaks, peak horizontal speed, drop-recovery
  speedups, idle/slow-walk durations, and 128 HU path_cells footprint.
- Structured ``highlights`` (action-point clips with lead-in decision windows
  and action summaries) for Round Showcase publication and targeted distillation.
"""
from __future__ import annotations

from collections import Counter, deque
import math
import numpy as np

from .movement_metrics import StepRecord, analyze_movement_episode


SAME_WALL_DOT = 0.95
SUSTAINED_WALL_MIN_TICKS = 3
SUSTAINED_WALL_MIN_DISP_HU = 40.0
HIGH_SPEED_300_REF = 300.0
BHOP_MAX_GROUND_WAIT_TICKS = 10  # ~0.167 s at 60 Hz
BHOP_MIN_RETENTION = 0.90
LOW_SPEED_DIAGNOSTIC = 50.0
SLOW_GROUND_WALK_SPEED = 180.0
DROP_HEIGHT_MIN_HU = 48.0
DROP_RECOVERY_WINDOW_S = 1.5
DROP_RECOVERY_SPEED_HU_S = 280.0
POST_DROP_SLOW_TRIGGER_S = 0.8
KICK_EVAL_WINDOW_S = 0.5

# Highlight detection thresholds
SURGE_WINDOW_TICKS = 30        # 0.5 s at 60 Hz
SURGE_MIN_DELTA_V = 55.0       # >= +55 HU/s within 0.5 s
SURGE_MIN_PEAK_V = 290.0
SURGE_COOLDOWN_S = 0.6
KICK_LEAP_MIN_DIST_HU = 140.0  # high-speed wall-kick airborne leap
KICK_LEAP_MIN_SPEED = 280.0
CORNER_WALL_MIN_DEG = 60.0     # ~90 deg corner wall-to-wall airborne transfer
CORNER_WALL_MAX_DEG = 125.0
CORNER_WALL_MIN_SPEED = 270.0
CORNER_BHOP_MIN_TURN_DEG = 25.0
CORNER_BHOP_MIN_MEAN_SPEED = 280.0
HIGH_SPEED_HIGHLIGHT_MIN_S = 0.6
LEAD_IN_DECISIONS = 3


def _summarize_action_window(actions: list[dict]) -> dict:
    """Compact summary of pilot control actions inside a highlight window."""
    if not actions:
        return {}
    n = len(actions)
    wall_intents = Counter(a["wall_intent"] for a in actions)
    return {
        "decisions": n,
        "jump_steps": sum(1 for a in actions if a["jump"]),
        "crouch_steps": sum(1 for a in actions if a["crouch"]),
        "sprint_steps": sum(1 for a in actions if a["sprint"]),
        "forward_steps": sum(1 for a in actions if a["forward"] > 0),
        "strafe_steps": sum(1 for a in actions if a["right"] != 0),
        "mean_abs_yaw_deg": round(sum(abs(a["yaw_delta_deg"]) for a in actions) / float(n), 2),
        "dominant_wall_intent": wall_intents.most_common(1)[0][0],
    }


def _angle_diff_deg(a_deg: float, b_deg: float) -> float:
    return math.remainder(b_deg - a_deg, 360.0)


class PhysicsStepInstrumentation:
    """Read-only 60 Hz physics-step observer attached via PilotArenaEnv.tick_observer."""

    def __init__(self, env):
        self.hz = float(env.arena.cfg["hz"])
        self.dt = 1.0 / self.hz
        self.tick_count = 0
        self.t_cur = 0.0

        self.prev_feet = env.arena.feet.copy()
        self.prev_speed_xy = math.hypot(float(env.arena.vel[0]), float(env.arena.vel[1]))
        self.prev_grounded = bool(env._grounded)
        self.prev_in_slide = bool(env.arena.in_slide)
        self.prev_yaw_deg = float(env.yaw_deg)
        self.last_wall_unit = None

        # Per-decision action log (index = decision_idx)
        self.decision_actions: dict[int, dict] = {}
        self.highlights: list[dict] = []

        # 60 Hz continuous same-wall tracking
        self.wall_ticks_total = 0
        self.wall_active = False
        self.wall_seg_normal = None
        self.wall_seg_signed_disp = 0.0
        self.wall_seg_abs_disp = 0.0
        self.wall_seg_progress_hu = 0.0
        self.wall_seg_ticks = 0
        # list of (ticks, duration_s, d_net_hu, d_abs_hu, progress_hu)
        self.wall_segments: list[tuple[int, float, float, float, float]] = []

        # 60 Hz wall-kick, airborne leap & 90-deg airborne wall-to-wall transfer tracking
        self.pending_kick = False
        self.kick_t = 0.0
        self.kick_decision = 0
        self.kick_speed_xy = 0.0
        self.kick_wall_unit = None
        self.kick_start_xy = env.arena.feet[:2].copy()
        self.kick_air_speeds: list[float] = []
        self.kick_speed_credited = False
        self.effective_wall_kick_count = 0
        self.wall_to_wall_transfer_count = 0
        self.corner_wall_90deg_transfers = 0
        # Also track general airborne wall-to-wall transitions even without explicit kick event
        self.airborne_from_wall_unit = None
        self.airborne_from_wall_t = 0.0
        self.airborne_from_wall_decision = 0
        self.airborne_from_wall_speeds: list[float] = []

        # 60 Hz landing -> ground-jump wait ticks & bhop/corner-bhop chain tracking
        self.pending_landing = False
        self.ground_wait_ticks = 0
        self.landing_speed_xy = 0.0
        self.saw_slide_since_land = False
        self.hop_ground_wait_ticks: list[int] = []
        self.high_speed_slide_hop_count = 0
        self.effective_hop_count = 0
        self.cur_effective_chain = 0
        self.max_effective_chain = 0
        self.effective_hop_chains: list[int] = []
        self.cur_chain_start_t = 0.0
        self.cur_chain_start_d = 0
        self.cur_chain_turn_deg = 0.0
        self.cur_chain_speeds: list[float] = []
        self.cur_chain_last_t = 0.0
        self.cur_chain_last_d = 0

        # 60 Hz drop-recovery & post-drop slow-walk tracking
        self.in_air_peak_z = float(env.arena.feet[2])
        self.drop_window_active = False
        self.drop_land_t = 0.0
        self.drop_land_d = 0
        self.drop_dz = 0.0
        self.drop_used_mobility = False
        self.drop_slow_accum_s = 0.0
        self.drop_slow_flagged = False
        self.fast_drop_recovery_count = 0
        self.post_drop_slow_events = 0

        # 60 Hz high-speed (>= 300 HU/s) & speed-surge tracking
        self.cur_high_speed_300_s = 0.0
        self.longest_high_speed_300_s = 0.0
        self.cur_raw_hs_s = 0.0
        self.cur_raw_hs_start_t = 0.0
        self.cur_raw_hs_start_d = 0
        self.cur_raw_hs_speeds: list[float] = []
        self.speed_history: deque[tuple[float, int, float]] = deque(maxlen=SURGE_WINDOW_TICKS + 1)
        self.last_surge_t = -999.0

        self.forward_peak_speed_xy = 0.0
        self.peak_speed_xy_60hz = 0.0
        self.low_speed_ticks = 0
        self.ground_walk_ticks = 0
        self.idle_or_slow_walk_ticks = 0
        self.path_cells: set[tuple[int, int]] = {
            (int(math.floor(float(self.prev_feet[0]) / 128.0)), int(math.floor(float(self.prev_feet[1]) / 128.0)))
        }

        self.step_records: list[StepRecord] = []

    def _add_highlight(
        self,
        *,
        kind: str,
        t_start_s: float,
        t_end_s: float,
        d_start: int,
        d_end: int,
        weight: int,
        metrics: dict,
        summary: str,
    ) -> None:
        lead_start = max(0, int(d_start) - LEAD_IN_DECISIONS)
        end_d = max(lead_start, int(d_end))
        win_acts = [
            self.decision_actions[d]
            for d in range(lead_start, end_d + 1)
            if d in self.decision_actions
        ]
        self.highlights.append({
            "kind": kind,
            "t_start_s": round(float(t_start_s), 3),
            "t_end_s": round(float(t_end_s), 3),
            "decision_start": int(d_start),
            "decision_end": int(d_end),
            "lead_in_decision_start": lead_start,
            "decision_window": [lead_start, end_d],
            "distill_weight": int(weight),
            "metrics": metrics,
            "action_summary": _summarize_action_window(win_acts),
            "summary": summary,
        })

    def _close_wall_segment(self) -> None:
        if not self.wall_active:
            return
        if self.wall_seg_ticks >= 1:
            d_net = abs(self.wall_seg_signed_disp)
            dur_s = self.wall_seg_ticks * self.dt
            self.wall_segments.append(
                (
                    self.wall_seg_ticks,
                    dur_s,
                    d_net,
                    self.wall_seg_abs_disp,
                    self.wall_seg_progress_hu,
                )
            )
        self.wall_active = False
        self.wall_seg_normal = None
        self.wall_seg_signed_disp = 0.0
        self.wall_seg_abs_disp = 0.0
        self.wall_seg_progress_hu = 0.0
        self.wall_seg_ticks = 0

    def _close_high_speed_highlight(self, d_end: int) -> None:
        if self.cur_raw_hs_s >= HIGH_SPEED_HIGHLIGHT_MIN_S and self.cur_raw_hs_speeds:
            mean_v = float(np.mean(self.cur_raw_hs_speeds))
            peak_v = float(max(self.cur_raw_hs_speeds))
            self._add_highlight(
                kind="high_speed_sustain",
                t_start_s=self.cur_raw_hs_start_t,
                t_end_s=self.t_cur,
                d_start=self.cur_raw_hs_start_d,
                d_end=d_end,
                weight=4,
                metrics={
                    "duration_s": round(self.cur_raw_hs_s, 3),
                    "mean_speed_xy": round(mean_v, 1),
                    "peak_speed_xy": round(peak_v, 1),
                },
                summary=(
                    f"Sustained >=300 HU/s for {self.cur_raw_hs_s:.2f}s "
                    f"(mean {mean_v:.0f}, peak {peak_v:.0f} HU/s)"
                ),
            )
        self.cur_raw_hs_s = 0.0
        self.cur_raw_hs_speeds = []

    def _close_hop_chain(self) -> None:
        if self.cur_effective_chain > 0:
            self.effective_hop_chains.append(self.cur_effective_chain)
            if (
                self.cur_effective_chain >= 2
                and abs(self.cur_chain_turn_deg) >= CORNER_BHOP_MIN_TURN_DEG
                and self.cur_chain_speeds
            ):
                mean_v = float(np.mean(self.cur_chain_speeds))
                if mean_v >= CORNER_BHOP_MIN_MEAN_SPEED:
                    self._add_highlight(
                        kind="corner_bhop_chain",
                        t_start_s=self.cur_chain_start_t,
                        t_end_s=self.cur_chain_last_t,
                        d_start=self.cur_chain_start_d,
                        d_end=self.cur_chain_last_d,
                        weight=5,
                        metrics={
                            "chain_hops": self.cur_effective_chain,
                            "turn_deg": round(abs(self.cur_chain_turn_deg), 1),
                            "mean_speed_xy": round(mean_v, 1),
                        },
                        summary=(
                            f"{self.cur_effective_chain}-hop corner bhop through "
                            f"{abs(self.cur_chain_turn_deg):.0f} deg at mean {mean_v:.0f} HU/s"
                        ),
                    )
            self.cur_effective_chain = 0
            self.cur_chain_turn_deg = 0.0
            self.cur_chain_speeds = []

    def _close_kick_leap(self, feet_xy: np.ndarray, d_end: int) -> None:
        if not self.pending_kick:
            return
        leap_dist = float(np.linalg.norm(feet_xy - self.kick_start_xy))
        mean_air_v = float(np.mean(self.kick_air_speeds)) if self.kick_air_speeds else self.kick_speed_xy
        peak_air_v = float(max(self.kick_air_speeds)) if self.kick_air_speeds else self.kick_speed_xy
        if leap_dist >= KICK_LEAP_MIN_DIST_HU and peak_air_v >= KICK_LEAP_MIN_SPEED:
            self._add_highlight(
                kind="wall_kick_leap",
                t_start_s=self.kick_t,
                t_end_s=self.t_cur,
                d_start=self.kick_decision,
                d_end=d_end,
                weight=5,
                metrics={
                    "leap_distance_hu": round(leap_dist, 1),
                    "mean_air_speed_xy": round(mean_air_v, 1),
                    "peak_air_speed_xy": round(peak_air_v, 1),
                },
                summary=(
                    f"Wall-kick high-speed leap spanning {leap_dist:.0f} HU "
                    f"(mean {mean_air_v:.0f}, peak {peak_air_v:.0f} HU/s)"
                ),
            )
        self.pending_kick = False
        self.kick_air_speeds = []

    def on_tick(self, env, _tick_idx: int, tick_events: tuple) -> None:
        """Pure read-only callback invoked after each 60 Hz arena.step()."""
        self.tick_count += 1
        self.t_cur = self.tick_count * self.dt
        d_cur = int(getattr(env, "_step_count", 0))

        last_act = getattr(env, "_last_action", None)
        if last_act is not None and d_cur not in self.decision_actions:
            self.decision_actions[d_cur] = {
                "forward": int(last_act.forward),
                "right": int(last_act.right),
                "yaw_delta_deg": float(last_act.yaw_delta_deg),
                "jump": bool(last_act.jump),
                "crouch": bool(last_act.crouch),
                "sprint": bool(last_act.sprint),
                "wall_intent": str(last_act.wall_intent),
            }

        feet = env.arena.feet.copy()
        self.path_cells.add(
            (int(math.floor(float(feet[0]) / 128.0)), int(math.floor(float(feet[1]) / 128.0)))
        )
        vel = env.arena.vel.copy()
        delta_xy = feet[:2] - self.prev_feet[:2]
        speed_xy = math.hypot(float(vel[0]), float(vel[1]))
        grounded = bool(env._query_grounded())
        in_slide = bool(env.arena.in_slide)
        wn = env.arena.wall_normal
        yaw_deg = float(env.yaw_deg)
        dyaw = _angle_diff_deg(self.prev_yaw_deg, yaw_deg)

        if speed_xy > self.peak_speed_xy_60hz:
            self.peak_speed_xy_60hz = speed_xy

        # Track corner turn accumulation while in an active effective bhop chain
        if self.cur_effective_chain > 0:
            self.cur_chain_turn_deg += dyaw
            self.cur_chain_speeds.append(speed_xy)
            self.cur_chain_last_t = self.t_cur
            self.cur_chain_last_d = d_cur

        # Speed surge detection (which action produced a big speed burst?)
        self.speed_history.append((self.t_cur, d_cur, speed_xy))
        if (
            self.t_cur > 0.40
            and speed_xy >= SURGE_MIN_PEAK_V
            and (self.t_cur - self.last_surge_t) >= SURGE_COOLDOWN_S
            and len(self.speed_history) >= 6
        ):
            min_t, min_d, min_v = min(self.speed_history, key=lambda x: x[2])
            dv = speed_xy - min_v
            if dv >= SURGE_MIN_DELTA_V:
                self.last_surge_t = self.t_cur
                trigger = (
                    "wall_kick" if "kick" in tick_events
                    else ("wall_run" if wn is not None else ("slide_hop" if in_slide else "air_boost"))
                )
                self._add_highlight(
                    kind="speed_surge",
                    t_start_s=min_t,
                    t_end_s=self.t_cur,
                    d_start=min_d,
                    d_end=d_cur,
                    weight=5,
                    metrics={
                        "delta_speed_xy": round(dv, 1),
                        "from_speed_xy": round(min_v, 1),
                        "to_speed_xy": round(speed_xy, 1),
                        "trigger": trigger,
                    },
                    summary=(
                        f"Speed surge +{dv:.0f} HU/s ({min_v:.0f}->{speed_xy:.0f} HU/s) "
                        f"via {trigger}"
                    ),
                )

        # Project step displacement onto direction toward active waypoint (diagnostic)
        wp_pos = env.referee.active_waypoint.pos
        to_wp_x = float(wp_pos[0]) - float(self.prev_feet[0])
        to_wp_y = float(wp_pos[1]) - float(self.prev_feet[1])
        to_wp_norm = math.hypot(to_wp_x, to_wp_y)
        if to_wp_norm > 1e-6:
            progress_hu = (float(delta_xy[0]) * to_wp_x + float(delta_xy[1]) * to_wp_y) / to_wp_norm
        else:
            progress_hu = 0.0

        # 1. High-speed (>= 300 HU/s) streaks & idle/slow-walk tracking
        if progress_hu > 0.0 and speed_xy > self.forward_peak_speed_xy:
            self.forward_peak_speed_xy = speed_xy
        if speed_xy >= HIGH_SPEED_300_REF and progress_hu > 0.0:
            self.cur_high_speed_300_s += self.dt
            if self.cur_high_speed_300_s > self.longest_high_speed_300_s:
                self.longest_high_speed_300_s = self.cur_high_speed_300_s
        else:
            self.cur_high_speed_300_s = 0.0

        if speed_xy >= HIGH_SPEED_300_REF:
            if self.cur_raw_hs_s == 0.0:
                self.cur_raw_hs_start_t = self.t_cur
                self.cur_raw_hs_start_d = d_cur
            self.cur_raw_hs_s += self.dt
            self.cur_raw_hs_speeds.append(speed_xy)
        elif self.cur_raw_hs_s > 0.0:
            self._close_high_speed_highlight(d_cur)

        if speed_xy < LOW_SPEED_DIAGNOSTIC:
            self.low_speed_ticks += 1
        if self.t_cur > 0.40 and grounded and not in_slide and wn is None:
            self.ground_walk_ticks += 1
        is_slow_or_idle = (
            self.t_cur > 0.50
            and (
                speed_xy < LOW_SPEED_DIAGNOSTIC
                or (grounded and not in_slide and wn is None and speed_xy < SLOW_GROUND_WALK_SPEED)
            )
        )
        if is_slow_or_idle:
            self.idle_or_slow_walk_ticks += 1

        # 2. 60 Hz continuous same-wall contact, wall-kick leap & 90-deg airborne wall chain
        wn_unit = None
        if wn is not None:
            self.wall_ticks_total += 1
            wn_xy = np.array([float(wn[0]), float(wn[1])], dtype=float)
            wn_norm = float(np.linalg.norm(wn_xy))
            wn_unit = wn_xy / wn_norm if wn_norm > 1e-9 else None
            same_wall = (
                self.wall_active
                and self.wall_seg_normal is not None
                and wn_unit is not None
                and float(np.dot(self.wall_seg_normal, wn_unit)) >= SAME_WALL_DOT
            )
            if not same_wall:
                # Check airborne wall-to-wall transfer (both post-kick and general airborne 90-deg corner)
                prev_src_n = self.kick_wall_unit if self.pending_kick else self.airborne_from_wall_unit
                if prev_src_n is not None and wn_unit is not None:
                    dot_n = max(-1.0, min(1.0, float(np.dot(prev_src_n, wn_unit))))
                    if dot_n < SAME_WALL_DOT:
                        angle_deg = math.degrees(math.acos(dot_n))
                        if self.pending_kick:
                            self.wall_to_wall_transfer_count += 1
                            self._close_kick_leap(feet[:2], d_cur)
                        chain_speeds = self.airborne_from_wall_speeds + [speed_xy]
                        mean_c_v = float(np.mean(chain_speeds)) if chain_speeds else speed_xy
                        if (
                            CORNER_WALL_MIN_DEG <= angle_deg <= CORNER_WALL_MAX_DEG
                            and mean_c_v >= CORNER_WALL_MIN_SPEED
                        ):
                            self.corner_wall_90deg_transfers += 1
                            self._add_highlight(
                                kind="corner_wall_chain_90deg",
                                t_start_s=self.airborne_from_wall_t,
                                t_end_s=self.t_cur,
                                d_start=self.airborne_from_wall_decision,
                                d_end=d_cur,
                                weight=6,
                                metrics={
                                    "wall_angle_deg": round(angle_deg, 1),
                                    "mean_speed_xy": round(mean_c_v, 1),
                                    "exit_speed_xy": round(speed_xy, 1),
                                },
                                summary=(
                                    f"No-ground {angle_deg:.0f}-deg corner wall transfer "
                                    f"at mean {mean_c_v:.0f} HU/s"
                                ),
                            )
                self.airborne_from_wall_unit = None
                self.airborne_from_wall_speeds = []
                self._close_wall_segment()
                self.wall_active = True
                self.wall_seg_normal = wn_unit
                self.wall_seg_ticks = 1
                if wn_unit is not None:
                    tang = np.array([-wn_unit[1], wn_unit[0]], dtype=float)
                    step_tang = float(np.dot(delta_xy, tang))
                    self.wall_seg_signed_disp = step_tang
                    self.wall_seg_abs_disp = abs(step_tang)
                self.wall_seg_progress_hu = progress_hu
            else:
                tang = np.array([-wn_unit[1], wn_unit[0]], dtype=float)
                step_tang = float(np.dot(delta_xy, tang))
                self.wall_seg_signed_disp += step_tang
                self.wall_seg_abs_disp += abs(step_tang)
                self.wall_seg_progress_hu += progress_hu
                self.wall_seg_ticks += 1
            if wn_unit is not None:
                self.last_wall_unit = wn_unit
        elif self.wall_active:
            # Just left a wall while airborne -> start tracking potential airborne corner wall chain
            self.airborne_from_wall_unit = self.wall_seg_normal
            self.airborne_from_wall_t = self.t_cur
            self.airborne_from_wall_decision = d_cur
            self.airborne_from_wall_speeds = [speed_xy]
            self._close_wall_segment()
        elif self.airborne_from_wall_unit is not None:
            if grounded:
                self.airborne_from_wall_unit = None
                self.airborne_from_wall_speeds = []
            else:
                self.airborne_from_wall_speeds.append(speed_xy)

        if "kick" in tick_events:
            self.pending_kick = True
            self.kick_t = self.t_cur
            self.kick_decision = d_cur
            self.kick_speed_xy = max(self.prev_speed_xy, speed_xy)
            self.kick_wall_unit = self.last_wall_unit
            self.kick_start_xy = feet[:2].copy()
            self.kick_air_speeds = [speed_xy]
            self.kick_speed_credited = False
        if self.pending_kick:
            self.kick_air_speeds.append(speed_xy)
            if (
                not self.kick_speed_credited
                and (self.t_cur - self.kick_t) <= KICK_EVAL_WINDOW_S + 1e-9
                and (speed_xy >= DROP_RECOVERY_SPEED_HU_S or speed_xy >= 0.95 * max(self.kick_speed_xy, 1.0))
                and speed_xy >= 260.0
            ):
                self.effective_wall_kick_count += 1
                self.kick_speed_credited = True
            if grounded:
                self._close_kick_leap(feet[:2], d_cur)

        # 3. 60 Hz landing -> ground-jump wait ticks & bhop/slide-hop chain tracking
        is_ground_jump = ("jump" in tick_events) and ("double" not in tick_events)
        if not grounded:
            if float(feet[2]) > self.in_air_peak_z or self.prev_grounded:
                self.in_air_peak_z = max(float(feet[2]), self.in_air_peak_z if not self.prev_grounded else float(feet[2]))
        if (not self.prev_grounded) and grounded:
            drop_dz = self.in_air_peak_z - float(feet[2])
            if drop_dz >= DROP_HEIGHT_MIN_HU:
                self.drop_window_active = True
                self.drop_land_t = self.t_cur
                self.drop_land_d = d_cur
                self.drop_dz = drop_dz
                self.drop_used_mobility = False
                self.drop_slow_accum_s = 0.0
                self.drop_slow_flagged = False
            self.in_air_peak_z = float(feet[2])

            self.pending_landing = True
            self.ground_wait_ticks = 0
            self.landing_speed_xy = self.prev_speed_xy
            self.saw_slide_since_land = in_slide
        elif self.pending_landing and grounded:
            self.ground_wait_ticks += 1
            if in_slide:
                self.saw_slide_since_land = True

        # Evaluate active drop-recovery window
        if self.drop_window_active:
            if wn is not None or in_slide or is_ground_jump or ("kick" in tick_events):
                self.drop_used_mobility = True
            if is_slow_or_idle:
                self.drop_slow_accum_s += self.dt
                if (not self.drop_slow_flagged) and self.drop_slow_accum_s >= POST_DROP_SLOW_TRIGGER_S - 1e-9:
                    self.post_drop_slow_events += 1
                    self.drop_slow_flagged = True
            if self.drop_used_mobility and speed_xy >= DROP_RECOVERY_SPEED_HU_S:
                self.fast_drop_recovery_count += 1
                self._add_highlight(
                    kind="drop_recovery",
                    t_start_s=self.drop_land_t,
                    t_end_s=self.t_cur,
                    d_start=self.drop_land_d,
                    d_end=d_cur,
                    weight=5,
                    metrics={
                        "drop_height_hu": round(self.drop_dz, 1),
                        "recovery_s": round(self.t_cur - self.drop_land_t, 3),
                        "recovered_speed_xy": round(speed_xy, 1),
                    },
                    summary=(
                        f"Fast post-drop recovery (-{self.drop_dz:.0f} HU) to "
                        f"{speed_xy:.0f} HU/s in {self.t_cur - self.drop_land_t:.2f}s"
                    ),
                )
                self.drop_window_active = False
            elif (self.t_cur - self.drop_land_t) > DROP_RECOVERY_WINDOW_S + 1e-9:
                self.drop_window_active = False

        if is_ground_jump:
            is_slide_hop = bool(self.prev_in_slide or self.saw_slide_since_land)
            takeoff_speed = max(self.prev_speed_xy, speed_xy)
            if self.pending_landing:
                self.hop_ground_wait_ticks.append(self.ground_wait_ticks)
                retention = takeoff_speed / max(self.landing_speed_xy, 1e-6)
                timely = self.ground_wait_ticks <= BHOP_MAX_GROUND_WAIT_TICKS
                eff_bhop = timely and retention >= BHOP_MIN_RETENTION and takeoff_speed >= 260.0
                eff_slide = is_slide_hop and takeoff_speed >= HIGH_SPEED_300_REF
                if eff_slide:
                    self.high_speed_slide_hop_count += 1
                if eff_bhop or eff_slide:
                    if self.cur_effective_chain == 0:
                        self.cur_chain_start_t = self.t_cur
                        self.cur_chain_start_d = d_cur
                        self.cur_chain_turn_deg = 0.0
                        self.cur_chain_speeds = [takeoff_speed]
                    self.effective_hop_count += 1
                    self.cur_effective_chain += 1
                    self.cur_chain_last_t = self.t_cur
                    self.cur_chain_last_d = d_cur
                    if self.cur_effective_chain > self.max_effective_chain:
                        self.max_effective_chain = self.cur_effective_chain
                else:
                    self._close_hop_chain()
                self.pending_landing = False
                self.saw_slide_since_land = False
            elif is_slide_hop and takeoff_speed >= HIGH_SPEED_300_REF:
                if self.cur_effective_chain == 0:
                    self.cur_chain_start_t = self.t_cur
                    self.cur_chain_start_d = d_cur
                    self.cur_chain_turn_deg = 0.0
                    self.cur_chain_speeds = [takeoff_speed]
                self.high_speed_slide_hop_count += 1
                self.effective_hop_count += 1
                self.cur_effective_chain += 1
                self.cur_chain_last_t = self.t_cur
                self.cur_chain_last_d = d_cur
                if self.cur_effective_chain > self.max_effective_chain:
                    self.max_effective_chain = self.cur_effective_chain
        elif self.pending_landing and grounded and self.ground_wait_ticks > BHOP_MAX_GROUND_WAIT_TICKS:
            self._close_hop_chain()

        # 4. Record StepRecord for movement_metrics compatibility
        self.step_records.append(
            StepRecord(
                t=self.t_cur,
                speed_xy=speed_xy,
                grounded=grounded,
                in_slide=in_slide,
                wall_running=(wn is not None),
                events=tick_events,
            )
        )

        self.prev_feet = feet
        self.prev_speed_xy = speed_xy
        self.prev_grounded = grounded
        self.prev_in_slide = in_slide
        self.prev_yaw_deg = yaw_deg

    def finalize(self) -> dict:
        """Close open segments/chains and return compact 60 Hz summary dict."""
        last_d = max(self.decision_actions.keys(), default=0)
        self._close_wall_segment()
        self._close_high_speed_highlight(last_d)
        self._close_hop_chain()
        if self.pending_kick:
            self._close_kick_leap(self.prev_feet[:2], last_d)

        sustained_net = [
            round(float(d_net), 2)
            for ticks, _, d_net, _, _ in self.wall_segments
            if ticks >= SUSTAINED_WALL_MIN_TICKS and d_net >= SUSTAINED_WALL_MIN_DISP_HU
        ]
        sustained_progress_net = [
            round(float(d_net), 2)
            for ticks, _, d_net, _, prog in self.wall_segments
            if ticks >= SUSTAINED_WALL_MIN_TICKS
            and d_net >= SUSTAINED_WALL_MIN_DISP_HU
            and prog > 0.0
        ]
        tot_net = sum(s[2] for s in self.wall_segments)
        tot_abs = sum(s[3] for s in self.wall_segments)
        max_net = max((s[2] for s in self.wall_segments), default=0.0)
        max_ticks = max((s[0] for s in self.wall_segments), default=0)

        mm = (
            analyze_movement_episode(self.step_records, high_speed_ref=HIGH_SPEED_300_REF)
            if self.step_records
            else {
                "slide_hop_count": 0,
                "max_plain_bhop_chain": 0,
                "max_slide_bhop_chain": 0,
                "longest_high_speed_streak_s": 0.0,
                "high_speed_ratio": 0.0,
                "best_1s_mean_speed_xy": None,
            }
        )

        waits = self.hop_ground_wait_ticks
        return {
            "ticks_total": self.tick_count,
            "wall_ticks_total": self.wall_ticks_total,
            "wall_duration_s": round(self.wall_ticks_total * self.dt, 4),
            "wall_segment_count": len(self.wall_segments),
            "wall_max_segment_ticks": max_ticks,
            "wall_segments_net_hu": sustained_net,
            "wall_segments_progress_net_hu": sustained_progress_net,
            "wall_max_net_disp_hu": round(float(max_net), 2),
            "wall_total_net_disp_hu": round(float(tot_net), 2),
            "wall_total_abs_disp_hu": round(float(tot_abs), 2),
            "wall_backtrack_excess_hu": round(max(0.0, float(tot_abs - tot_net)), 2),
            "effective_wall_kick_count": self.effective_wall_kick_count,
            "wall_to_wall_transfer_count": self.wall_to_wall_transfer_count,
            "corner_wall_90deg_transfers": self.corner_wall_90deg_transfers,
            "hop_ground_wait_ticks": list(waits),
            "hop_ground_wait_mean_ticks": round(float(np.mean(waits)), 2) if waits else None,
            "hop_ground_wait_max_ticks": max(waits) if waits else None,
            "high_speed_slide_hop_count": self.high_speed_slide_hop_count,
            "effective_hop_count": self.effective_hop_count,
            "effective_hop_chains": list(self.effective_hop_chains),
            "max_effective_bhop_chain": self.max_effective_chain,
            "slide_hop_count": int(mm["slide_hop_count"]),
            "max_plain_bhop_chain": int(mm["max_plain_bhop_chain"]),
            "max_slide_bhop_chain": int(mm["max_slide_bhop_chain"]),
            "longest_high_speed_300_progress_s": round(float(self.longest_high_speed_300_s), 3),
            "longest_high_speed_300_raw_s": float(mm["longest_high_speed_streak_s"]),
            "high_speed_300_ratio": float(mm["high_speed_ratio"]),
            "best_1s_mean_speed_xy": mm["best_1s_mean_speed_xy"],
            "forward_peak_speed_xy": round(float(self.forward_peak_speed_xy), 2),
            "peak_speed_xy_60hz": round(float(self.peak_speed_xy_60hz), 2),
            "fast_drop_recovery_count": self.fast_drop_recovery_count,
            "post_drop_slow_events": self.post_drop_slow_events,
            "idle_or_slow_walk_s": round(self.idle_or_slow_walk_ticks * self.dt, 3),
            "low_speed_ticks": self.low_speed_ticks,
            "low_speed_ratio": round(self.low_speed_ticks / max(self.tick_count, 1), 4),
            "ground_walk_ticks": self.ground_walk_ticks,
            "path_cells": [[cx, cy] for cx, cy in sorted(self.path_cells)],
            "highlights": list(self.highlights),
        }
