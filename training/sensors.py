"""Egocentric geometry ray & clearance sensors for renderer-free RL (D-055).

All outputs are normalized in [0, 1] and expressed in the pilot's local yaw
frame so policies remain rotation-invariant and transferable across maps (D-031).
Never renders pixels or calls external processes.
"""
import math
import numpy as np


class LocalGeometrySensor:
    """Compact horizontal wall fan + overhead clearance + forward ground probes."""

    DEFAULT_ANGLES = (-90.0, -60.0, -30.0, 0.0, 30.0, 60.0, 90.0)

    def __init__(self, *, angles_deg=DEFAULT_ANGLES, max_range=256.0,
                 ground_probe_range=160.0, overhead_range=96.0):
        self.angles_deg = tuple(float(a) for a in angles_deg)
        if not self.angles_deg:
            raise ValueError("angles_deg must be nonempty")
        if max_range <= 0 or ground_probe_range <= 0 or overhead_range <= 0:
            raise ValueError("sensor ranges must be positive")
        self.max_range = float(max_range)
        self.ground_probe_range = float(ground_probe_range)
        self.overhead_range = float(overhead_range)
        # 2 values per horizontal ray (distance, runnable_wall_flag)
        # + 1 low forward hurdle ray (z=16 HU, detects knee-high obstacles)
        # + 3 overhead/clearance (head_clearance, forward_head_clearance, can_stand)
        # + 3 ground probes (underfoot, ahead_near, ahead_far)
        self.dim = len(self.angles_deg) * 2 + 7

    def read(self, arena, yaw_deg):
        """Return a float32 sensor vector of length self.dim."""
        cfg = arena.cfg
        geo = arena.geo
        mode = arena.mode
        feet = arena.feet
        yaw_rad = math.radians(yaw_deg)
        fwd = np.array([math.cos(yaw_rad), math.sin(yaw_rad), 0.0], dtype=float)
        torso_z = float(arena.half(arena.hull_low)[2])
        origin = np.array([feet[0], feet[1], feet[2] + torso_z], dtype=float)
        wall_nz = float(cfg["wall_normal_z"])

        out = np.empty(self.dim, dtype=np.float32)
        idx = 0
        for rel_deg in self.angles_deg:
            # Right-hand yaw convention matching world_axis: +yaw rotates +X toward +Y,
            # so positive rel_deg looks left, negative looks right.
            ang = math.radians(yaw_deg + rel_deg)
            delta = np.array([math.cos(ang) * self.max_range,
                              math.sin(ang) * self.max_range, 0.0], dtype=float)
            hit = geo.trace(origin, delta, (0.0, 0.0, 0.0), mode)
            if hit is None:
                out[idx] = 1.0
                out[idx + 1] = 0.0
            else:
                out[idx] = float(hit[0])
                out[idx + 1] = 1.0 if abs(float(hit[1][2])) <= wall_nz else 0.0
            idx += 2

        # Low knee-height forward ray (z = feet + 16 HU) to detect low hurdles.
        knee_origin = np.array([feet[0], feet[1], feet[2] + 16.0], dtype=float)
        hit_low = geo.trace(knee_origin, fwd * self.max_range, (0.0, 0.0, 0.0), mode)
        out[idx] = 1.0 if hit_low is None else float(hit_low[0])
        idx += 1

        # Overhead clearance at current feet and 48 HU ahead (detects low soffits).
        up_delta = np.array([0.0, 0.0, self.overhead_range], dtype=float)
        hit_up = geo.trace(origin, up_delta, (0.0, 0.0, 0.0), mode)
        out[idx] = 1.0 if hit_up is None else float(hit_up[0])
        fwd_origin = origin + fwd * 48.0
        # Only probe ahead if forward ray wasn't blocked before 48 HU.
        fwd_blocked = geo.trace(origin, fwd * 48.0, (0.0, 0.0, 0.0), mode)
        if fwd_blocked is not None:
            out[idx + 1] = 0.0
        else:
            hit_up_fwd = geo.trace(fwd_origin, up_delta, (0.0, 0.0, 0.0), mode)
            out[idx + 1] = 1.0 if hit_up_fwd is None else float(hit_up_fwd[0])
        can_stand = not bool(arena.overlap(feet, arena.half(False)))
        out[idx + 2] = 1.0 if can_stand else 0.0
        idx += 3

        # Downward ground probes: underfoot (0 HU), near (56 HU), far (128 HU).
        down_delta = np.array([0.0, 0.0, -self.ground_probe_range], dtype=float)
        for dist in (0.0, 56.0, 128.0):
            if dist > 0.0 and geo.trace(origin, fwd * dist, (0.0, 0.0, 0.0), mode) is not None:
                out[idx] = 1.0  # obstructed horizontally -> treat ground probe as unconfirmed
            else:
                p = origin + fwd * dist
                hit_dn = geo.trace(p, down_delta, (0.0, 0.0, 0.0), mode)
                out[idx] = 1.0 if hit_dn is None else float(hit_dn[0])
            idx += 1
        return out
