"""Pure per-route statistics for synthetic landing-session records."""

from __future__ import annotations

from collections.abc import Iterable
from math import sqrt
from statistics import NormalDist, median
from typing import TypedDict

LandingRecord = tuple[int, str, bool, int, int]
_Z_95 = NormalDist().inv_cdf(0.975)


class RouteSummary(TypedDict):
    total: int
    successes: int
    wilson_lower: float
    wilson_upper: float
    successful_steps_median: int | float | None
    collisions_sum: int


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _wilson_interval(successes: int, total: int) -> tuple[float, float]:
    z_squared = _Z_95 * _Z_95
    proportion = successes / total
    denominator = 1.0 + z_squared / total
    center = (proportion + z_squared / (2.0 * total)) / denominator
    margin = (
        _Z_95
        * sqrt(
            proportion * (1.0 - proportion) / total
            + z_squared / (4.0 * total * total)
        )
        / denominator
    )
    return max(0.0, center - margin), min(1.0, center + margin)


def summarize(records: Iterable[LandingRecord]) -> dict[str, RouteSummary]:
    """Aggregate records by route without modifying the input.

    Each returned route contains total, successes, wilson_lower, wilson_upper,
    successful_steps_median, and collisions_sum. Wilson bounds form a
    two-sided 95% score interval. The median is None when no run succeeded.

    Duplicate (session ID, route name) pairs and malformed records raise
    ValueError. Fields with incorrect types raise TypeError.
    """
    groups: dict[str, list[LandingRecord]] = {}
    seen: set[tuple[int, str]] = set()

    for record in records:
        if not isinstance(record, (tuple, list)) or len(record) != 5:
            raise ValueError("each record must contain five fields")
        session_id, route, success, steps, collisions = record

        if not _is_integer(session_id):
            raise TypeError("session ID must be an integer")
        if not isinstance(route, str):
            raise TypeError("route name must be a string")
        if not route:
            raise ValueError("route name must not be empty")
        if not isinstance(success, bool):
            raise TypeError("success must be a boolean")
        if not _is_integer(steps):
            raise TypeError("steps must be an integer")
        if steps <= 0:
            raise ValueError("steps must be positive")
        if not _is_integer(collisions):
            raise TypeError("collisions must be an integer")
        if collisions < 0:
            raise ValueError("collisions must be nonnegative")

        pair = (session_id, route)
        if pair in seen:
            raise ValueError(f"duplicate session/route pair: {pair!r}")
        seen.add(pair)

        cleaned: LandingRecord = (session_id, route, success, steps, collisions)
        groups.setdefault(route, []).append(cleaned)

    result: dict[str, RouteSummary] = {}
    for route in sorted(groups):
        route_records = groups[route]
        total = len(route_records)
        successes = sum(record[2] for record in route_records)
        successful_steps = [record[3] for record in route_records if record[2]]
        lower, upper = _wilson_interval(successes, total)
        result[route] = {
            "total": total,
            "successes": successes,
            "wilson_lower": lower,
            "wilson_upper": upper,
            "successful_steps_median": (
                median(successful_steps) if successful_steps else None
            ),
            "collisions_sum": sum(record[4] for record in route_records),
        }
    return result
