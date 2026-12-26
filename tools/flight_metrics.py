"""Analytic jump metrics for a fictional movement sandbox."""

import math
from numbers import Real

SIM_HZ = 60
RUN_SPEED = 260.0
HALF_WIDTH = 12.0
STANDING_HEIGHT = 64.0
CROUCH_HEIGHT = 36.0

__all__ = [
    "SIM_HZ",
    "RUN_SPEED",
    "HALF_WIDTH",
    "STANDING_HEIGHT",
    "CROUCH_HEIGHT",
    "jump_metrics",
]


def _finite_real(name, value):
    """Convert a finite real input to float without accepting bool."""
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a real number; bool is not accepted")
    if not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    try:
        converted = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(
            f"{name} must be representable as a finite float"
        ) from exc
    if not math.isfinite(converted):
        raise ValueError(f"{name} must be finite")
    return converted


def jump_metrics(g, v0, drop=0):
    """Return analytic apex and landing metrics.

    Z points upward. The landing plane is drop below launch.
    apex_movement is horizontal travel at 260 simulation units/s to the apex.
    Times are continuous seconds, independent of 60 Hz sampling.
    impact_speed is a positive magnitude.
    """
    g = _finite_real("g", g)
    v0 = _finite_real("v0", v0)
    drop = _finite_real("drop", drop)

    if g <= 0.0:
        raise ValueError("g must be positive")
    if v0 <= 0.0:
        raise ValueError("v0 must be positive")
    if drop < 0.0:
        raise ValueError("drop must be nonnegative")

    t_apex = v0 / g
    # Scaling the square roots avoids premature overflow and underflow.
    drop_speed = math.sqrt(2.0) * math.sqrt(g) * math.sqrt(drop)
    impact_speed = math.hypot(v0, drop_speed)
    t_land = t_apex + impact_speed / g
    apex_movement = RUN_SPEED * t_apex

    metrics = {
        "apex_movement": apex_movement,
        "t_apex": t_apex,
        "t_land": t_land,
        "impact_speed": impact_speed,
    }
    for name, value in metrics.items():
        if not math.isfinite(value):
            raise OverflowError(f"{name} is outside the finite float range")
    return metrics
