"""Reference point sweep for an original, fictional movement training ground."""

from collections.abc import Sequence
from fractions import Fraction
from math import isfinite

# Synthetic assumptions: +Z up; distances are simulated units.
SIMULATION_HZ = 60
Z_UP = 2
HORIZONTAL_RUN_SPEED = 260.0
CHARACTER_HALF_WIDTH = 12.0
STANDING_HEIGHT = 64.0
CROUCH_HEIGHT = 36.0


def _vector3(values: Sequence[float], name: str) -> tuple[float, float, float]:
    try:
        items = tuple(values)
    except TypeError as exc:
        raise ValueError(f'{name} must be a 3-vector') from exc
    if len(items) != 3:
        raise ValueError(f'{name} must be a 3-vector')
    try:
        point = tuple(float(item) for item in items)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f'{name} must contain finite real numbers') from exc
    if not all(isfinite(component) for component in point):
        raise ValueError(f'{name} must contain finite real numbers')
    return point


def sweep(
    p: Sequence[float],
    delta: Sequence[float],
    lo: Sequence[float],
    hi: Sequence[float],
) -> tuple[float, int | None, int] | None:
    """Sweep p + t*delta through [0, 1) against an open 3-D box.

    Return (t, axis, normal_sign) for the first strict interior entry, or None.
    The face normal sign is -1 at lo and +1 at hi. x/y/z are indices 0/1/2.
    Grazing and contact only at t=1 are not entries. A strictly interior start
    is (0.0, None, 0); entering from a boundary at t=0 retains its face normal.
    Equal entry times prefer x, then y, then z.
    """
    origin = _vector3(p, 'p')
    motion = _vector3(delta, 'delta')
    lower = _vector3(lo, 'lo')
    upper = _vector3(hi, 'hi')

    if any(a >= b for a, b in zip(lower, upper)):
        return None
    if all(a < x < b for x, a, b in zip(origin, lower, upper)):
        return (0.0, None, 0)

    # Decimal rational arithmetic makes ties and ultra-thin sweeps deterministic.
    position = tuple(Fraction(str(x)) for x in origin)
    velocity = tuple(Fraction(str(x)) for x in motion)
    box_lo = tuple(Fraction(str(x)) for x in lower)
    box_hi = tuple(Fraction(str(x)) for x in upper)
    entry_t = None
    exit_t = None
    entry_axis = None
    entry_normal = 0
    zero = Fraction(0)
    one = Fraction(1)

    for axis, (x, d, a, b) in enumerate(
        zip(position, velocity, box_lo, box_hi)
    ):
        if d == 0:
            if not a < x < b:
                return None
            continue
        if d > 0:
            near = (a - x) / d
            far = (b - x) / d
            normal = -1
        else:
            near = (b - x) / d
            far = (a - x) / d
            normal = 1
        if entry_t is None or near > entry_t:
            entry_t = near
            entry_axis = axis
            entry_normal = normal
        if exit_t is None or far < exit_t:
            exit_t = far

    if entry_t is None or exit_t is None:
        return None
    start = max(zero, entry_t)
    end = min(one, exit_t)
    if not start < end:
        return None
    return (float(start), entry_axis, entry_normal)
