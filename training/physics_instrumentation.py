"""Read-only 60 Hz per-physics-step rollout instrumentation (Batch 1A / D-057).

Observes every 60 Hz physics tick inside ``PilotArenaEnv.step`` without mutating
arena state, referee state, observations, rewards, or RNG. Measures:
- 60 Hz continuous same-wall segments with signed net along-wall displacement
  ``d_net`` (eliminating single-tick drops and back-and-forth ``abs()`` inflation)
  and waypoint forward-progress binding.
- 60 Hz ground-contact wait ticks (landing -> ground jump dwell) and effective
  high-speed slide-hop / bunny-hop chains.
- 60 Hz forward-progress high-speed (>= 300 HU/s) streaks and forward peak speed.
"""
from __future__ import annotations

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

        # 60 Hz landing -> ground-jump wait ticks & bhop/slide-hop chain tracking
        self.pending_landing = False
        self.ground_wait_ticks = 0
        self.landing_speed_xy = 0.0
        self.saw_slide_since_land = False
        self.hop_progress_accum = 0.0
        self.hop_ground_wait_ticks: list[int] = []
        self.high_speed_slide_hop_count = 0
        self.effective_hop_count = 0
        self.cur_effective_chain = 0
        self.max_effective_chain = 0
        self.effective_hop_chains: list[int] = []

        # 60 Hz high-speed (>= 300 HU/s) & forward-progress peak speed
        self.cur_high_speed_300_s = 0.0
        self.longest_high_speed_300_s = 0.0
        self.forward_peak_speed_xy = 0.0
        self.low_speed_ticks = 0
        self.ground_walk_ticks = 0

        self.step_records: list[StepRecord] = []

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

    def _close_hop_chain(self) -> None:
        if self.cur_effective_chain > 0:
            self.effective_hop_chains.append(self.cur_effective_chain)
            self.cur_effective_chain = 0

    def on_tick(self, env, _tick_idx: int, tick_events: tuple) -> None:
        """Pure read-only callback invoked after each 60 Hz arena.step()."""
        self.tick_count += 1
        self.t_cur = self.tick_count * self.dt

        feet = env.arena.feet.copy()
        vel = env.arena.vel.copy()
        delta_xy = feet[:2] - self.prev_feet[:2]
        speed_xy = math.hypot(float(vel[0]), float(vel[1]))
        grounded = bool(env._query_grounded())
        in_slide = bool(env.arena.in_slide)
        wn = env.arena.wall_normal

        # Project step displacement onto direction toward active waypoint
        wp_pos = env.referee.active_waypoint.pos
        to_wp_x = float(wp_pos[0]) - float(self.prev_feet[0])
        to_wp_y = float(wp_pos[1]) - float(self.prev_feet[1])
        to_wp_norm = math.hypot(to_wp_x, to_wp_y)
        if to_wp_norm > 1e-6:
            progress_hu = (float(delta_xy[0]) * to_wp_x + float(delta_xy[1]) * to_wp_y) / to_wp_norm
        else:
            progress_hu = 0.0

        # 1. High-speed (>= 300 HU/s) forward-progress streak & forward peak speed
        if progress_hu > 0.0:
            if speed_xy > self.forward_peak_speed_xy:
                self.forward_peak_speed_xy = speed_xy
        if speed_xy >= HIGH_SPEED_300_REF and progress_hu > 0.0:
            self.cur_high_speed_300_s += self.dt
            if self.cur_high_speed_300_s > self.longest_high_speed_300_s:
                self.longest_high_speed_300_s = self.cur_high_speed_300_s
        else:
            self.cur_high_speed_300_s = 0.0

        if speed_xy < LOW_SPEED_DIAGNOSTIC:
            self.low_speed_ticks += 1
        if self.t_cur > 0.40 and grounded and not in_slide and wn is None:
            self.ground_walk_ticks += 1

        # 2. 60 Hz continuous same-wall contact tracking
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
        elif self.wall_active:
            self._close_wall_segment()

        # 3. 60 Hz landing -> ground-jump wait ticks & bhop/slide-hop chain tracking
        is_ground_jump = ("jump" in tick_events) and ("double" not in tick_events)
        if (not self.prev_grounded) and grounded:
            self.pending_landing = True
            self.ground_wait_ticks = 0
            self.landing_speed_xy = self.prev_speed_xy
            self.saw_slide_since_land = in_slide
            self.hop_progress_accum = progress_hu
        elif self.pending_landing and grounded:
            self.ground_wait_ticks += 1
            if in_slide:
                self.saw_slide_since_land = True
            self.hop_progress_accum += progress_hu

        if is_ground_jump:
            is_slide_hop = bool(self.prev_in_slide or self.saw_slide_since_land)
            takeoff_speed = max(self.prev_speed_xy, speed_xy)
            if self.pending_landing:
                self.hop_ground_wait_ticks.append(self.ground_wait_ticks)
                retention = takeoff_speed / max(self.landing_speed_xy, 1e-6)
                timely = self.ground_wait_ticks <= BHOP_MAX_GROUND_WAIT_TICKS
                has_progress = (self.hop_progress_accum > 0.0) or (progress_hu > 0.0)
                eff_bhop = timely and retention >= BHOP_MIN_RETENTION and has_progress
                eff_slide = is_slide_hop and takeoff_speed >= HIGH_SPEED_300_REF and has_progress
                if eff_slide:
                    self.high_speed_slide_hop_count += 1
                if eff_bhop or eff_slide:
                    self.effective_hop_count += 1
                    self.cur_effective_chain += 1
                    if self.cur_effective_chain > self.max_effective_chain:
                        self.max_effective_chain = self.cur_effective_chain
                else:
                    self._close_hop_chain()
                self.pending_landing = False
                self.saw_slide_since_land = False
                self.hop_progress_accum = 0.0
            elif is_slide_hop and takeoff_speed >= HIGH_SPEED_300_REF and progress_hu > 0.0:
                self.high_speed_slide_hop_count += 1
                self.effective_hop_count += 1
                self.cur_effective_chain += 1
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

    def finalize(self) -> dict:
        """Close open segments/chains and return compact 60 Hz summary dict."""
        self._close_wall_segment()
        self._close_hop_chain()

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
            "low_speed_ticks": self.low_speed_ticks,
            "low_speed_ratio": round(self.low_speed_ticks / max(self.tick_count, 1), 4),
            "ground_walk_ticks": self.ground_walk_ticks,
        }
