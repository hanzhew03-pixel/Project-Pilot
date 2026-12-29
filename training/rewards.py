"""Anti-exploit speed-retention reward & metrics referee (D-024, D-025, D-039, D-040).

Key invariants:
- Progress reward uses a monotonic best-distance high-water mark per leg so
  reversing and re-approaching NEVER farms reward.
- D-040 speed bonus is capped strictly at <= 0.4 across the entire route
  (< 1 checkpoint reward of 1.0) and settled ONLY upon legal ordered arrival.
- D-025 low-speed ground loiter penalty explicitly excludes startup grace,
  recent waypoint turns, overhead-blocked forced crouch, and episode end.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class RewardConfig:
    checkpoint_reward: float = 1.0
    progress_scale: float = 0.5
    speed_bonus_cap: float = 0.4       # D-040: strictly < 1 checkpoint
    speed_bonus_low: float = 260.0     # D-040: sprint baseline HU/s
    speed_bonus_high: float = 320.0    # D-040: saturation HU/s
    high_speed_ref: float = 260.0      # D-024: high-speed time ratio ref
    time_penalty_per_s: float = 0.02
    loiter_speed_ratio: float = 0.55   # D-039: < 55% of sprint
    loiter_grace_s: float = 1.5
    startup_grace_s: float = 1.0
    turn_grace_s: float = 0.5
    loiter_penalty_per_s: float = 0.25
    stall_limit_s: float = 4.0
    fall_penalty: float = 1.0
    timeout_penalty: float = 0.5
    stall_penalty: float = 0.75

    def __post_init__(self):
        if self.speed_bonus_cap >= self.checkpoint_reward:
            raise ValueError("D-040 requires speed_bonus_cap < checkpoint_reward")
        if self.speed_bonus_high <= self.speed_bonus_low:
            raise ValueError("speed_bonus_high must exceed speed_bonus_low")


@dataclass
class EpisodeMetrics:
    completed: bool
    waypoints_reached: int
    total_waypoints: int
    elapsed_s: float
    mean_speed_xy: float
    peak_speed_xy: float
    high_speed_ratio: float
    wallrun_count: int
    wallrun_time_s: float
    slide_count: int
    kick_count: int
    speed_bonus_settled: float
    loiter_steps: int
    termination_reason: str


class RouteReferee:
    """Tracks ordered waypoint progress, D-040 speed bonus, and D-024/D-025 metrics."""

    def __init__(self, route, cfg=None, *, sprint_speed=260.0):
        self.route = route
        self.cfg = RewardConfig() if cfg is None else cfg
        self.sprint_speed = float(sprint_speed)
        self.reset(route.spawn)

    def reset(self, spawn_pos):
        p = np.asarray(spawn_pos, dtype=float)
        self.wp_index = 0
        self.elapsed_s = 0.0
        self.since_wp_s = 0.0
        self.loiter_s = 0.0
        self.loiter_steps = 0
        self.speed_sum = 0.0
        self.speed_samples = 0
        self.peak_speed = 0.0
        self.high_speed_time = 0.0
        self.wallrun_count = 0
        self.wallrun_time_s = 0.0
        self.slide_count = 0
        self.kick_count = 0
        self.speed_bonus_settled = 0.0
        self.termination_reason = "running"
        self._init_leg(p)

    def _init_leg(self, pos):
        if self.wp_index >= len(self.route.waypoints):
            self.leg_start_dist = 1.0
            self.best_dist = 0.0
            self.leg_speed_weighted = 0.0
            return
        wp = self.route.waypoints[self.wp_index]
        d = math.hypot(float(pos[0] - wp.pos[0]), float(pos[1] - wp.pos[1]))
        self.leg_start_dist = max(1.0, d)
        self.best_dist = d
        self.leg_speed_weighted = 0.0

    @property
    def active_waypoint(self):
        if self.wp_index >= len(self.route.waypoints):
            return self.route.waypoints[-1]
        return self.route.waypoints[self.wp_index]

    @property
    def next_waypoint(self):
        nxt = min(self.wp_index + 1, len(self.route.waypoints) - 1)
        return self.route.waypoints[nxt]

    def step(self, p0, p1, vel, dt, *, grounded, wall_running, can_stand, events):
        """Advance referee over one decision interval dt.

        Returns (reward, terminated, truncated, step_info).
        """
        c = self.cfg
        dt = float(dt)
        self.elapsed_s += dt
        self.since_wp_s += dt

        speed_xy = float(math.hypot(float(vel[0]), float(vel[1])))
        self.speed_sum += speed_xy * dt
        self.speed_samples += 1
        if speed_xy > self.peak_speed:
            self.peak_speed = speed_xy
        if speed_xy >= c.high_speed_ref:
            self.high_speed_time += dt
        if wall_running:
            self.wallrun_time_s += dt
        if "wall" in events:
            self.wallrun_count += 1
        if "slide" in events:
            self.slide_count += 1
        if "kick" in events:
            self.kick_count += 1

        reward = -c.time_penalty_per_s * dt
        step_speed_bonus = 0.0
        reached_now = False

        if self.wp_index < len(self.route.waypoints):
            wp = self.route.waypoints[self.wp_index]
            new_dist = math.hypot(float(p1[0] - wp.pos[0]), float(p1[1] - wp.pos[1]))
            gain = max(0.0, self.best_dist - new_dist)
            if gain > 0.0:
                self.best_dist = new_dist
                reward += c.progress_scale * (gain / self.leg_start_dist)
                # D-040: effective speed = min(horizontal speed, closing rate)
                closing = gain / max(dt, 1e-9)
                v_eff = min(speed_xy, closing)
                weight = max(0.0, min(1.0, (v_eff - c.speed_bonus_low) / (c.speed_bonus_high - c.speed_bonus_low)))
                self.leg_speed_weighted += gain * weight

            if wp.reached_along_segment(p0, p1, grounded=grounded):
                reached_now = True
                n_wp = len(self.route.waypoints)
                raw_bonus = (self.leg_speed_weighted / self.leg_start_dist) * (c.speed_bonus_cap / n_wp)
                step_speed_bonus = min(c.speed_bonus_cap / n_wp, raw_bonus)
                self.speed_bonus_settled += step_speed_bonus
                reward += c.checkpoint_reward + step_speed_bonus
                self.wp_index += 1
                self.since_wp_s = 0.0
                self.loiter_s = 0.0
                self._init_leg(p1)

        # D-025 low-speed ground loiter check (excluded during grace, low ceiling, or completion)
        in_grace = (self.elapsed_s < c.startup_grace_s or self.since_wp_s < c.turn_grace_s)
        low_thresh = c.loiter_speed_ratio * self.sprint_speed
        if (not reached_now and self.wp_index < len(self.route.waypoints)
                and grounded and can_stand and not in_grace and speed_xy < low_thresh):
            self.loiter_s += dt
            if self.loiter_s >= c.loiter_grace_s:
                self.loiter_steps += 1
                reward -= c.loiter_penalty_per_s * dt
        else:
            self.loiter_s = 0.0

        terminated = False
        truncated = False
        if self.wp_index >= len(self.route.waypoints):
            if self.wallrun_count >= self.route.min_wallruns:
                terminated = True
                self.termination_reason = "completed"
            else:
                terminated = True
                reward -= c.fall_penalty
                self.termination_reason = "skipped_wall"
        elif float(p1[2]) < self.route.fall_z:
            terminated = True
            reward -= c.fall_penalty
            self.termination_reason = "fell"
        elif self.loiter_s >= c.stall_limit_s:
            terminated = True
            reward -= c.stall_penalty
            self.termination_reason = "stalled"
        elif self.elapsed_s >= self.route.time_limit - 1e-9:
            truncated = True
            reward -= c.timeout_penalty
            self.termination_reason = "timeout"

        return float(reward), terminated, truncated, {
            "speed_bonus": float(step_speed_bonus),
            "reached_waypoint": reached_now,
            "wp_index": self.wp_index,
            "speed_xy": speed_xy,
            "loiter_s": self.loiter_s,
            "termination_reason": self.termination_reason,
        }

    def metrics(self):
        mean_spd = self.speed_sum / self.elapsed_s if self.elapsed_s > 1e-9 else 0.0
        hs_ratio = self.high_speed_time / self.elapsed_s if self.elapsed_s > 1e-9 else 0.0
        return EpisodeMetrics(
            completed=(self.termination_reason == "completed"),
            waypoints_reached=self.wp_index,
            total_waypoints=len(self.route.waypoints),
            elapsed_s=self.elapsed_s,
            mean_speed_xy=mean_spd,
            peak_speed_xy=self.peak_speed,
            high_speed_ratio=hs_ratio,
            wallrun_count=self.wallrun_count,
            wallrun_time_s=self.wallrun_time_s,
            slide_count=self.slide_count,
            kick_count=self.kick_count,
            speed_bonus_settled=self.speed_bonus_settled,
            loiter_steps=self.loiter_steps,
            termination_reason=self.termination_reason,
        )
