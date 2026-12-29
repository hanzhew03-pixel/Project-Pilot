"""Dependency-free Gym-compatible space definitions and Pilot action codec.

Units: HU, seconds, degrees. Only exposes legal player controls (axes, yaw rate,
jump, crouch, sprint, wall-attach side intent) — never leaks or overrides physics.
"""
from dataclasses import dataclass
import math
import numpy as np


class Box:
    """Continuous bounded tensor space."""

    def __init__(self, low, high, shape=None, dtype=np.float32):
        self.dtype = np.dtype(dtype)
        low_arr = np.asarray(low, dtype=self.dtype)
        high_arr = np.asarray(high, dtype=self.dtype)
        if shape is None:
            if low_arr.shape != high_arr.shape:
                raise ValueError("low and high shapes must match when shape is None")
            self.shape = low_arr.shape
        else:
            self.shape = tuple(shape)
            low_arr = np.broadcast_to(low_arr, self.shape).astype(self.dtype, copy=True)
            high_arr = np.broadcast_to(high_arr, self.shape).astype(self.dtype, copy=True)
        if np.any(low_arr > high_arr):
            raise ValueError("Box low must be <= high")
        self.low = low_arr
        self.high = high_arr

    def contains(self, x):
        arr = np.asarray(x)
        if arr.shape != self.shape or not np.isfinite(arr).all():
            return False
        return bool(np.all(arr >= self.low - 1e-6) and np.all(arr <= self.high + 1e-6))

    def sample(self, rng):
        low = np.where(np.isfinite(self.low), self.low, -1.0)
        high = np.where(np.isfinite(self.high), self.high, 1.0)
        return rng.uniform(low, high).astype(self.dtype)


class Discrete:
    """Single integer choice in [0, n)."""

    def __init__(self, n):
        if type(n) is not int or n <= 0:
            raise ValueError("Discrete n must be a positive int")
        self.n = n
        self.shape = ()
        self.dtype = np.int64

    def contains(self, x):
        return isinstance(x, (int, np.integer)) and not isinstance(x, bool) and 0 <= int(x) < self.n

    def sample(self, rng):
        return int(rng.integers(0, self.n))


class MultiDiscrete:
    """Factorized discrete action vector."""

    def __init__(self, nvec):
        arr = np.asarray(nvec, dtype=np.int64)
        if arr.ndim != 1 or len(arr) == 0 or np.any(arr <= 0):
            raise ValueError("nvec must be a nonempty 1D sequence of positive ints")
        self.nvec = arr
        self.shape = arr.shape
        self.dtype = np.int64

    def contains(self, x):
        arr = np.asarray(x)
        if arr.shape != self.shape or not np.issubdtype(arr.dtype, np.integer):
            return False
        return bool(np.all(arr >= 0) and np.all(arr < self.nvec))

    def sample(self, rng):
        return np.array([int(rng.integers(0, int(k))) for k in self.nvec], dtype=np.int64)


@dataclass(frozen=True)
class PilotAction:
    """Structured legal player command for one decision step."""

    forward: float = 0.0
    right: float = 0.0
    yaw_delta_deg: float = 0.0
    jump: bool = False
    crouch: bool = False
    sprint: bool = False
    wall_intent: str = "auto"  # "auto" | "none" | "left" | "right"
    tactical: bool = False  # D-043 opt-in tactical ability (Stim), disabled by default

    def __post_init__(self):
        for val in (self.forward, self.right, self.yaw_delta_deg):
            if isinstance(val, bool) or not isinstance(val, (int, float, np.floating, np.integer)):
                raise ValueError("numeric action fields must be real numbers")
            if not math.isfinite(float(val)):
                raise ValueError("action fields must be finite")
        if self.wall_intent not in ("auto", "none", "left", "right"):
            raise ValueError(f"invalid wall_intent: {self.wall_intent!r}")
        if type(self.tactical) is not bool:
            raise ValueError("tactical must be a bool")


class ActionCodec:
    """Converts between MultiDiscrete vectors and PilotAction commands.

    Default factorized bins (total 7 dims):
      0: forward      in {-1, 0, +1}                      (3)
      1: right        in {-1, 0, +1}                      (3)
      2: yaw_delta    in {-18, -6, 0, +6, +18} deg/step   (5)
      3: jump         in {0, 1}                           (2)
      4: crouch       in {0, 1}                           (2)
      5: sprint       in {0, 1}                           (2)
      6: wall_intent  in {"none", "left", "right", "auto"} (4)
    """

    AXES = (-1.0, 0.0, 1.0)
    WALL_MODES = ("none", "left", "right", "auto")

    def __init__(self, yaw_bins=(-18.0, -6.0, 0.0, 6.0, 18.0), max_yaw_delta=30.0, *, allow_tactical=False):
        bins = tuple(float(x) for x in yaw_bins)
        if not bins or any(not math.isfinite(x) for x in bins):
            raise ValueError("yaw_bins must be nonempty finite numbers")
        if not (isinstance(max_yaw_delta, (int, float)) and math.isfinite(max_yaw_delta) and max_yaw_delta > 0):
            raise ValueError("max_yaw_delta must be positive finite")
        if type(allow_tactical) is not bool:
            raise ValueError("allow_tactical must be a strict bool")
        self.yaw_bins = bins
        self.max_yaw_delta = float(max_yaw_delta)
        self.allow_tactical = allow_tactical
        nvec = [3, 3, len(bins), 2, 2, 2, len(self.WALL_MODES)]
        if allow_tactical:
            nvec.append(2)
        self.space = MultiDiscrete(nvec)

    def decode(self, raw):
        """Decode either a PilotAction or a length-7 (or length-8 if allow_tactical) integer sequence."""
        if isinstance(raw, PilotAction):
            if raw.tactical and not self.allow_tactical:
                raise ValueError("tactical action requested while allow_tactical=False")
            return PilotAction(
                forward=max(-1.0, min(1.0, float(raw.forward))),
                right=max(-1.0, min(1.0, float(raw.right))),
                yaw_delta_deg=max(-self.max_yaw_delta, min(self.max_yaw_delta, float(raw.yaw_delta_deg))),
                jump=bool(raw.jump),
                crouch=bool(raw.crouch),
                sprint=bool(raw.sprint),
                wall_intent=raw.wall_intent,
                tactical=bool(raw.tactical) if self.allow_tactical else False,
            )
        arr = np.asarray(raw, dtype=np.int64)
        if not self.space.contains(arr):
            raise ValueError(f"action {raw!r} outside MultiDiscrete{self.space.nvec.tolist()}")
        return PilotAction(
            forward=self.AXES[int(arr[0])],
            right=self.AXES[int(arr[1])],
            yaw_delta_deg=self.yaw_bins[int(arr[2])],
            jump=bool(arr[3]),
            crouch=bool(arr[4]),
            sprint=bool(arr[5]),
            wall_intent=self.WALL_MODES[int(arr[6])],
            tactical=bool(arr[7]) if self.allow_tactical else False,
        )

    def encode(self, action):
        """Quantize a PilotAction into the nearest MultiDiscrete vector."""
        if not isinstance(action, PilotAction):
            raise ValueError("expected PilotAction")
        if action.tactical and not self.allow_tactical:
            raise ValueError("tactical action cannot be encoded while allow_tactical=False")
        f_idx = min(range(3), key=lambda i: abs(self.AXES[i] - action.forward))
        r_idx = min(range(3), key=lambda i: abs(self.AXES[i] - action.right))
        y_idx = min(range(len(self.yaw_bins)), key=lambda i: abs(self.yaw_bins[i] - action.yaw_delta_deg))
        w_idx = self.WALL_MODES.index(action.wall_intent)
        vec = [
            f_idx, r_idx, y_idx,
            int(action.jump), int(action.crouch), int(action.sprint), w_idx,
        ]
        if self.allow_tactical:
            vec.append(int(action.tactical))
        return np.array(vec, dtype=np.int64)
