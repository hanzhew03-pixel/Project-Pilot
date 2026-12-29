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
        # Precomputed relative (cos, sin) and constant probe deltas avoid per-step array allocations.
        self._rel_cos_sin = tuple(
            (math.cos(math.radians(a)), math.sin(math.radians(a))) for a in self.angles_deg
        )
        self._fwd_idx = next((i for i, a in enumerate(self.angles_deg) if abs(a) < 1e-9), None)
        self._zero_half = (0.0, 0.0, 0.0)
        self._up_delta = np.array([0.0, 0.0, self.overhead_range], dtype=float)
        self._down_delta = np.array([0.0, 0.0, -self.ground_probe_range], dtype=float)
        # 2 values per horizontal ray (distance, runnable_wall_flag)
        # + 1 low forward hurdle ray (z=16 HU, detects knee-high obstacles)
        # + 3 overhead/clearance (head_clearance, forward_head_clearance, can_stand)
        # + 3 ground probes (underfoot, ahead_near, ahead_far)
        self.dim = len(self.angles_deg) * 2 + 7

    def read(self, arena, yaw_deg, *, can_stand=None):
        """Return a float32 sensor vector of length self.dim."""
        cfg = arena.cfg
        geo = arena.geo
        mode = arena.mode
        feet = arena.feet
        yaw_rad = math.radians(yaw_deg)
        cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)
        fwd = np.array([cy, sy, 0.0], dtype=float)
        torso_z = float(arena.half(arena.hull_low)[2])
        origin = np.array([feet[0], feet[1], feet[2] + torso_z], dtype=float)
        wall_nz = float(cfg["wall_normal_z"])
        zero_half = self._zero_half

        out = np.empty(self.dim, dtype=np.float32)
        idx = 0
        fwd_hit_dist = None
        for i, (cr, sr) in enumerate(self._rel_cos_sin):
            # cos(yaw + rel) = cy*cr - sy*sr, sin(yaw + rel) = sy*cr + cy*sr
            dx = (cy * cr - sy * sr) * self.max_range
            dy = (sy * cr + cy * sr) * self.max_range
            hit = geo.trace(origin, (dx, dy, 0.0), zero_half, mode)
            if hit is None:
                out[idx] = 1.0
                out[idx + 1] = 0.0
                if i == self._fwd_idx:
                    fwd_hit_dist = math.inf
            else:
                t_hit = float(hit[0])
                out[idx] = t_hit
                out[idx + 1] = 1.0 if abs(float(hit[1][2])) <= wall_nz else 0.0
                if i == self._fwd_idx:
                    fwd_hit_dist = t_hit * self.max_range
            idx += 2

        def _fwd_blocked(dist):
            if fwd_hit_dist is not None and dist <= self.max_range:
                return fwd_hit_dist <= dist + 1e-9
            return geo.trace(origin, fwd * dist, zero_half, mode) is not None

        # Low knee-height forward ray (z = feet + 16 HU) to detect low hurdles.
        knee_origin = np.array([feet[0], feet[1], feet[2] + 16.0], dtype=float)
        hit_low = geo.trace(knee_origin, fwd * self.max_range, zero_half, mode)
        out[idx] = 1.0 if hit_low is None else float(hit_low[0])
        idx += 1

        # Overhead clearance at current feet and 48 HU ahead (detects low soffits).
        up_delta = self._up_delta
        hit_up = geo.trace(origin, up_delta, zero_half, mode)
        out[idx] = 1.0 if hit_up is None else float(hit_up[0])
        if _fwd_blocked(48.0):
            out[idx + 1] = 0.0
        else:
            hit_up_fwd = geo.trace(origin + fwd * 48.0, up_delta, zero_half, mode)
            out[idx + 1] = 1.0 if hit_up_fwd is None else float(hit_up_fwd[0])
        if can_stand is None:
            can_stand = not bool(arena.overlap(feet, arena.half(False)))
        out[idx + 2] = 1.0 if can_stand else 0.0
        idx += 3

        # Downward ground probes: underfoot (0 HU), near (56 HU), far (128 HU).
        down_delta = self._down_delta
        for dist in (0.0, 56.0, 128.0):
            if dist > 0.0 and _fwd_blocked(dist):
                out[idx] = 1.0  # obstructed horizontally -> treat ground probe as unconfirmed
            else:
                p = origin if dist == 0.0 else (origin + fwd * dist)
                hit_dn = geo.trace(p, down_delta, zero_half, mode)
                out[idx] = 1.0 if hit_dn is None else float(hit_dn[0])
            idx += 1
        return out
