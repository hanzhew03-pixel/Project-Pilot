"""Renderer-free Gym-style RL environment wrapping tools/headless_arena.Arena.

Follows D-024/D-025 (horizontal speed + speed trend directly in observation),
D-031 (rotation-invariant local yaw frame), D-033 (ordered waypoints),
D-040 (settled speed bonus), and D-055 (zero rendering/external processes).
"""
import math
from pathlib import Path
import sys
import numpy as np

_ARENA_DIR = str(Path(__file__).resolve().parents[1] / "tools" / "headless_arena")
if _ARENA_DIR not in sys.path:
    sys.path.insert(0, _ARENA_DIR)

from motion import Arena  # noqa: E402

from .rewards import RewardConfig, RouteReferee
from .routes import CourseBundle, make_course
from .spawn import map_markers, resolve_route
from .sensors import LocalGeometrySensor
from .spaces import ActionCodec, Box

# Core egocentric kinematics + state + 2-waypoint lookahead vector = 26 dims.
CORE_OBS_DIM = 26


def _world_to_local(vec_xy, yaw_deg):
    """Project world XY vector into pilot's local (forward, right) frame."""
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    # Matches series_math.world_axis: forward=(cos, sin), right=(sin, -cos).
    fwd = float(vec_xy[0]) * c + float(vec_xy[1]) * s
    right = float(vec_xy[0]) * s - float(vec_xy[1]) * c
    return fwd, right


MOTION_CONFIG = Path(_ARENA_DIR) / 'config_motion_90_v1_frozen.json'


class PilotArenaEnv:
    """Single-agent offline training environment backed by headless_arena.Arena."""

    def __init__(self, course=None, *, config_path=MOTION_CONFIG, decision_ticks=3,
                 enable_sensors=True, sensor=None, reward_cfg=None,
                 action_codec=None, route_sampler=None, allow_tactical=False,
                 tick_observer=None):
        if type(decision_ticks) is not int or decision_ticks < 1:
            raise ValueError("decision_ticks must be a positive int")
        if type(allow_tactical) is not bool:
            raise ValueError("allow_tactical must be a strict bool")
        if course is None:
            course = make_course("flat_sprint")
        elif isinstance(course, str):
            course = make_course(course)
        if not isinstance(course, CourseBundle):
            raise ValueError("course must be a CourseBundle or synthetic course name")

        self.bundle = course
        self._markers = map_markers(course.geometry)
        self.config_path = Path(config_path)
        self.decision_ticks = decision_ticks
        self.enable_sensors = bool(enable_sensors)
        self.allow_tactical = allow_tactical
        self.sensor = (LocalGeometrySensor() if sensor is None else sensor) if self.enable_sensors else None
        self.reward_cfg = RewardConfig() if reward_cfg is None else reward_cfg
        self.action_codec = (
            ActionCodec(allow_tactical=allow_tactical) if action_codec is None else action_codec
        )
        if self.action_codec.allow_tactical != allow_tactical:
            raise ValueError("action_codec.allow_tactical must match env allow_tactical")
        self.route_sampler = route_sampler
        self.tick_observer = tick_observer

        mode = course.clip_mode
        if mode is None and set(course.geometry.layers) == {"off"}:
            mode = "off"  # Synthetic worlds do not have player clip geometry.
        self.arena = Arena(course.geometry, config=self.config_path, mode=mode)
        if allow_tactical and "combat_tactical" not in self.arena.cfg:
            raise ValueError("allow_tactical=True requires combat_tactical in physics config")
        self.route = course.route
        self.referee = RouteReferee(self.route, self.reward_cfg, sprint_speed=self.arena.cfg["sprint"])

        tactical_dims = 2 if allow_tactical else 0
        obs_dim = CORE_OBS_DIM + tactical_dims + (self.sensor.dim if self.sensor is not None else 0)
        self.observation_space = Box(-np.inf, np.inf, shape=(obs_dim,), dtype=np.float32)
        self.action_space = self.action_codec.space

        self.yaw_deg = 0.0
        self._prev_speed_xy = 0.0
        self._dspeed_dt = 0.0
        self._grounded = True
        self._can_stand = True
        self._done = True
        self._step_count = 0
        self._last_action = None
        self._rng = np.random.default_rng(0)

    @property
    def dt_decision(self):
        return float(self.decision_ticks) / float(self.arena.cfg["hz"])

    def _query_grounded(self):
        c = self.arena.cfg
        h = self.arena.half(self.arena.hull_low)
        skin = c["skin"]
        floor = self.arena.geo.trace(
            self.arena.feet + np.array([0.0, 0.0, h[2]]),
            np.array([0.0, 0.0, -skin * 4.0]),
            h - skin,
            self.arena.mode,
        )
        return bool(floor and floor[1][2] >= c["floor_z"] and self.arena.vel[2] <= 0.0)

    def _resolve_wall_side(self, wall_intent, yaw_deg):
        if wall_intent == "none":
            return None
        rad = math.radians(yaw_deg)
        left_vec = (-math.sin(rad), math.cos(rad), 0.0)
        right_vec = (math.sin(rad), -math.cos(rad), 0.0)
        if wall_intent == "left":
            return left_vec
        if wall_intent == "right":
            return right_vec
        # "auto": if already on a wall, keep pressing into it; otherwise check left/right reach.
        if self.arena.wall_normal is not None:
            n = self.arena.wall_normal
            return (-float(n[0]), -float(n[1]), 0.0)
        h = self.arena.half(self.arena.hull_low)
        if self.arena.attach(self.arena.feet, h, left_vec) is not None:
            return left_vec
        if self.arena.attach(self.arena.feet, h, right_vec) is not None:
            return right_vec
        return None

    def _build_obs(self):
        a = self.arena
        c = a.cfg
        sprint = float(c["sprint"])
        v_fwd, v_right = _world_to_local(a.vel[:2], self.yaw_deg)
        speed_xy = math.hypot(float(a.vel[0]), float(a.vel[1]))

        wall_side_sign = 0.0
        if a.wall_normal is not None:
            _, nr = _world_to_local(a.wall_normal[:2], self.yaw_deg)
            # Wall on pilot's right has inward normal pointing left (nr < 0) -> +1.0; left wall -> -1.0.
            wall_side_sign = 1.0 if nr < 0.0 else -1.0

        wp1 = self.referee.active_waypoint
        d1 = np.array(wp1.pos, dtype=float) - a.feet
        dx1, dy1 = _world_to_local(d1[:2], self.yaw_deg)
        dist1 = math.hypot(dx1, dy1)
        inv1 = 1.0 / max(dist1, 1e-6)
        cos_b, sin_b = (dx1 * inv1, dy1 * inv1) if dist1 > 1e-6 else (1.0, 0.0)

        wp2 = self.referee.next_waypoint
        d2 = np.array(wp2.pos, dtype=float) - a.feet
        dx2, dy2 = _world_to_local(d2[:2], self.yaw_deg)

        norm_d = 500.0
        core = np.array([
            v_fwd / sprint,
            v_right / sprint,
            speed_xy / sprint,
            float(a.vel[2]) / float(c["jump"]),
            # D-025 speed trend & retention features
            max(-4.0, min(4.0, self._dspeed_dt / 1000.0)),
            1.0 if speed_xy >= self.reward_cfg.high_speed_ref else 0.0,
            min(1.0, self.referee.loiter_s / max(self.reward_cfg.stall_limit_s, 1e-6)),
            # Contact & state flags
            1.0 if self._grounded else 0.0,
            1.0 if a.crouched else 0.0,
            1.0 if a.in_slide else 0.0,
            1.0 if a.wall_normal is not None else 0.0,
            wall_side_sign,
            min(1.0, float(a.wall_age) / float(c["wall_limit"])),
            1.0 if a.double_available else 0.0,
            min(1.0, float(a.recovery) / float(c["flat_slide"]["recovery"])),
            min(1.0, float(a.air_age or 0.0)),
            1.0 if self._can_stand else 0.0,
            # Active waypoint in local frame
            max(-4.0, min(4.0, dx1 / norm_d)),
            max(-4.0, min(4.0, dy1 / norm_d)),
            max(-4.0, min(4.0, float(d1[2]) / norm_d)),
            min(4.0, dist1 / norm_d),
            cos_b,
            sin_b,
            # Lookahead waypoint in local frame
            max(-4.0, min(4.0, dx2 / norm_d)),
            max(-4.0, min(4.0, dy2 / norm_d)),
            max(-4.0, min(4.0, float(d2[2]) / norm_d)),
        ], dtype=np.float32)

        parts = [core]
        if self.allow_tactical:
            ability = c["combat_tactical"]
            stim_active = 1.0 if a.tactical.active(ability, "speed_time") else 0.0
            if a.tactical.age is None:
                cooldown_frac = 0.0
            else:
                cooldown_frac = max(0.0, min(1.0, 1.0 - float(a.tactical.age) / float(ability["ready_time"])))
            parts.append(np.array([stim_active, cooldown_frac], dtype=np.float32))
        if self.sensor is not None:
            parts.append(self.sensor.read(a, self.yaw_deg, can_stand=self._can_stand))
        return parts[0] if len(parts) == 1 else np.concatenate(parts)

    def reset(self, *, seed=None, route=None):
        """Reset episode state and return (obs, info)."""
        self._done = True
        if seed is not None:
            self._rng = np.random.default_rng(seed)
        if route is not None:
            self.route = route
        elif self.route_sampler is not None:
            self.route = self.route_sampler(self._rng)
        else:
            self.route = self.bundle.route

        self.route = resolve_route(self.arena, self.route, self._markers)
        self.arena.reset(self.route.spawn, crouch=False)
        self.referee = RouteReferee(self.route, self.reward_cfg, sprint_speed=self.arena.cfg["sprint"])
        self.yaw_deg = float(self.route.spawn_yaw)
        self._prev_speed_xy = 0.0
        self._dspeed_dt = 0.0
        self._grounded = self._query_grounded()
        self._can_stand = not bool(self.arena.overlap(self.arena.feet, self.arena.half(False)))
        self._step_count = 0
        self._last_action = None

        obs = self._build_obs()
        info = {
            "route_name": self.route.name,
            "clip_mode": self.arena.mode,
            "physics_hz": self.arena.cfg["hz"],
            "decision_ticks": self.decision_ticks,
            "wp_index": 0,
            "total_waypoints": len(self.route.waypoints),
            "yaw_deg": self.yaw_deg,
        }
        self._done = False
        return obs, info

    def step(self, raw_action):
        """Execute one decision step (decision_ticks physics ticks)."""
        if self._done:
            raise RuntimeError("episode has ended; call reset() first")
        act = self.action_codec.decode(raw_action)
        self._last_action = act
        p0 = self.arena.feet.copy()
        sub_yaw = act.yaw_delta_deg / float(self.decision_ticks)
        events = []
        tactical_triggered = False

        for tick in range(self.decision_ticks):
            self.yaw_deg = math.remainder(self.yaw_deg + sub_yaw, 360.0)
            wall_side = self._resolve_wall_side(act.wall_intent, self.yaw_deg)
            # Pulse jump cleanly on first sub-tick; hold false on subsequent sub-ticks
            # if we want each decision step to be able to trigger fresh jump edges.
            tick_jump = act.jump if tick == 0 else False
            # Tactical is a held key. Tactical.step owns rising edges and cooldown.
            was_sliding = self.arena.in_slide
            self.arena.step(
                (act.forward, act.right),
                sprint=act.sprint,
                crouch=act.crouch,
                jump=tick_jump,
                wall_side=wall_side,
                view_yaw=self.yaw_deg,
                view_pitch=0.0,
                tactical=act.tactical,
            )
            tactical_triggered |= self.arena.tactical.triggered
            if self.arena.events:
                # Boosted slides can emit a marker on each physics tick.
                events.extend(event for event in self.arena.events
                              if event != "slide" or not was_sliding)
            if self.tick_observer is not None:
                self.tick_observer(self, tick, tuple(self.arena.events))

        p1 = self.arena.feet.copy()
        vel = self.arena.vel.copy()
        dt = self.dt_decision
        speed_xy = math.hypot(float(vel[0]), float(vel[1]))
        self._dspeed_dt = (speed_xy - self._prev_speed_xy) / dt
        self._prev_speed_xy = speed_xy
        self._grounded = self._query_grounded()
        self._can_stand = not bool(self.arena.overlap(self.arena.feet, self.arena.half(False)))
        self._step_count += 1

        reward, terminated, truncated, step_info = self.referee.step(
            p0, p1, vel, dt,
            grounded=self._grounded,
            wall_running=(self.arena.wall_normal is not None),
            can_stand=self._can_stand,
            events=tuple(events),
        )
        self._done = terminated or truncated
        obs = self._build_obs()
        info = dict(step_info)
        if self.allow_tactical:
            info["tactical_triggered"] = tactical_triggered
            info["tactical_held"] = self.arena.tactical.held
        info["events"] = tuple(events)
        info["yaw_deg"] = self.yaw_deg
        info["steps"] = self._step_count
        if self._done:
            info["metrics"] = self.referee.metrics()
        return obs, reward, terminated, truncated, info
