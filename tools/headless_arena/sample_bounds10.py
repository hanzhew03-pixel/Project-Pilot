"""Bracket adjacent observations crossing a fixed level."""

from decimal import Decimal
from fractions import Fraction
import math
from numbers import Real


def _is_finite_real(value):
    """Return whether value is a finite real number, never accepting bool."""
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, Fraction)):
        return True
    if isinstance(value, Decimal):
        return value.is_finite()
    if not isinstance(value, Real):
        return False
    try:
        return math.isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def bracket(rows, level, up):
    """Return adjacent crossings as (i, j, t_i, t_j) tuples."""
    if type(up) is not bool:
        raise ValueError("up must be a strict bool")
    if not _is_finite_real(level):
        raise ValueError("level must be a finite real number")
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a nonempty list")

    times = []
    for row in rows:
        if not isinstance(row, tuple) or len(row) != 2:
            raise ValueError("each row must be a (t, value) tuple")
        t, value = row
        if not _is_finite_real(t) or not _is_finite_real(value):
            raise ValueError("times and values must be finite real numbers")
        if times and t < times[-1]:
            raise ValueError("times must be nondecreasing")
        times.append(t)

    crossings = []
    for i in range(len(rows) - 1):
        t0, a = rows[i]
        t1, b = rows[i + 1]
        crossed = a < level <= b if up else a > level >= b
        if crossed:
            crossings.append((i, i + 1, t0, t1))
    return crossings
