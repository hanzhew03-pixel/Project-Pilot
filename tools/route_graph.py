'''Analytic directed ballistic reachability for fictional platforms.'''

from __future__ import annotations

import math
from decimal import Decimal
from numbers import Real
from typing import Iterable, TypeAlias

Platform: TypeAlias = tuple[float, float, float]

__all__ = ['edges']


def _finite(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        raise ValueError(f'{name} must be a finite real number')
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f'{name} must be a finite real number') from None
    if not math.isfinite(result):
        raise ValueError(f'{name} must be a finite real number')
    return result


def _parse_platforms(platforms: object) -> tuple[Platform, ...]:
    if isinstance(platforms, (str, bytes)):
        raise ValueError('platforms must be an iterable of triples')
    try:
        supplied = tuple(platforms)
    except TypeError:
        raise ValueError('platforms must be an iterable of triples') from None

    parsed = []
    for index, item in enumerate(supplied):
        if isinstance(item, (str, bytes)):
            raise ValueError(f'platforms[{index}] must be a triple')
        try:
            triple = tuple(item)
        except TypeError:
            raise ValueError(f'platforms[{index}] must be a triple') from None
        if len(triple) != 3:
            raise ValueError(f'platforms[{index}] must contain three values')

        x1 = _finite(triple[0], f'platforms[{index}][0]')
        x2 = _finite(triple[1], f'platforms[{index}][1]')
        top = _finite(triple[2], f'platforms[{index}][2]')
        if x1 >= x2:
            raise ValueError(f'platforms[{index}] requires x1 < x2')
        parsed.append((x1, x2, top))

    for i, first in enumerate(parsed):
        for j in range(i + 1, len(parsed)):
            second = parsed[j]
            if max(first[0], second[0]) < min(first[1], second[1]):
                raise ValueError(f'platforms {i} and {j} overlap')
    return tuple(parsed)


def _safe_bounds(platform: Platform, margin: float) -> tuple[float, float] | None:
    low = platform[0] + margin
    high = platform[1] - margin
    if not math.isfinite(low) or not math.isfinite(high):
        raise ValueError('safe platform bounds must be finite')
    if low > high:
        return None
    return low, high


def _descending_root(
    source_top: float,
    target_top: float,
    g: float,
    v0: float,
) -> float | None:
    discriminant = v0 * v0 + 2.0 * g * (source_top - target_top)
    if not math.isfinite(discriminant):
        raise ValueError('ballistic inputs produce a non-finite discriminant')
    if discriminant < 0.0:
        return None
    flight_time = (v0 + math.sqrt(discriminant)) / g
    if not math.isfinite(flight_time):
        raise ValueError('ballistic inputs produce a non-finite flight time')
    if flight_time <= 0.0:
        return None
    return flight_time


def _reachable(
    source: Platform,
    target: Platform,
    direction: int,
    margin: float,
    flight_time: float,
    speed: float,
) -> bool:
    source_bounds = _safe_bounds(source, margin)
    target_bounds = _safe_bounds(target, margin)
    if source_bounds is None or target_bounds is None:
        return False

    maximum_distance = speed * flight_time
    if not math.isfinite(maximum_distance):
        raise ValueError('maximum horizontal travel must be finite')

    if direction == 1:
        smallest = target_bounds[0] - source_bounds[1]
        largest = target_bounds[1] - source_bounds[0]
    else:
        smallest = source_bounds[0] - target_bounds[1]
        largest = source_bounds[1] - target_bounds[0]

    if not math.isfinite(smallest) or not math.isfinite(largest):
        raise ValueError('horizontal displacement must be finite')
    # Safe launch and landing choices give this signed-displacement interval.
    return largest >= 0.0 and smallest <= maximum_distance


def edges(
    platforms: Iterable[tuple[float, float, float]],
    speed: float,
    g: float,
    v0: float,
    margin: float,
) -> list[tuple[int, int]]:
    '''Return sorted directed ballistic landing edges by original index.

    Platforms are (left, right, top). Z points up and v0 is upward vertical
    launch velocity. Horizontal speed may be any value in [0, speed]. Launch
    and landing points are at least margin from their x edges. Touching x
    ranges are allowed, overlapping ranges are rejected, and intermediate
    platforms are not inferred to be obstacles.
    '''
    speed_value = _finite(speed, 'speed')
    gravity = _finite(g, 'g')
    launch_velocity = _finite(v0, 'v0')
    margin_value = _finite(margin, 'margin')
    parsed = _parse_platforms(platforms)

    if speed_value < 0.0:
        raise ValueError('speed must be nonnegative')
    if gravity <= 0.0:
        raise ValueError('g must be positive')
    if launch_velocity < 0.0:
        raise ValueError('v0 must be nonnegative')
    if margin_value < 0.0:
        raise ValueError('margin must be nonnegative')

    result = []
    for source_index, source in enumerate(parsed):
        for target_index, target in enumerate(parsed):
            if source_index == target_index:
                continue
            if target[0] >= source[1]:
                direction = 1
            elif source[0] >= target[1]:
                direction = -1
            else:
                continue

            flight_time = _descending_root(
                source[2], target[2], gravity, launch_velocity
            )
            if flight_time is None:
                continue
            if _reachable(
                source,
                target,
                direction,
                margin_value,
                flight_time,
                speed_value,
            ):
                result.append((source_index, target_index))
    return sorted(result)
