'''Synthetic, engine-independent action tapes for a fictional city sandbox.

One tick is 1/60 second, z is up, and lengths use simulated units. These
movement dimensions are assumptions, not measurements. replay emits jump
press events rather than a held-button level.
'''

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import TypeAlias

TICK_HZ = 60
UP_AXIS = 'z'
RUN_SPEED = 260.0
CHARACTER_HALF_WIDTH = 12.0
CHARACTER_HEIGHT = 64.0
CROUCH_HEIGHT = 36.0
DEFAULT_REPLAY_LIMIT = 2700

Control: TypeAlias = int | float
Action: TypeAlias = tuple[int, Control, Control, Control, bool, bool]
Frame: TypeAlias = tuple[Control, Control, Control, bool, bool]


def _validate_number(value: object, name: str) -> Control:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f'{name} must be an int or float, not bool')
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f'{name} must be finite')
    return value


def _validate_action(action: object) -> Action:
    if not isinstance(action, Sequence) or isinstance(action, (str, bytes, bytearray)):
        raise TypeError('each action must be a non-string six-item sequence')
    if len(action) != 6:
        raise ValueError('each action must contain exactly six items')

    duration_ticks, forward, right, yaw_deg, jump, crouch = action
    if isinstance(duration_ticks, bool) or not isinstance(duration_ticks, int):
        raise TypeError('duration_ticks must be an integer, not bool')
    if duration_ticks <= 0:
        raise ValueError('duration_ticks must be positive')

    forward = _validate_number(forward, 'forward')
    right = _validate_number(right, 'right')
    yaw_deg = _validate_number(yaw_deg, 'yaw_deg')
    if not isinstance(jump, bool) or not isinstance(crouch, bool):
        raise TypeError('jump and crouch must both be booleans')
    return duration_ticks, forward, right, yaw_deg, jump, crouch


def _validate_limit(limit: object) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise TypeError('limit must be a non-negative integer, not bool')
    if limit < 0:
        raise ValueError('limit must be non-negative')
    return limit


def replay(
    tape: Iterable[Sequence[object]], limit: int = 2700
) -> list[Frame]:
    '''Expand a tape into at most limit five-item frames.

    Frames are (forward, right, yaw_deg, jump_pressed, crouch). Only the
    first tick of each jumping segment emits a press event; adjacent
    one-tick jump segments can therefore emit two consecutive events.
    Finite numeric controls are preserved without clamping. The supplied
    tape is fully validated without modifying its containers.
    '''
    limit = _validate_limit(limit)
    if isinstance(tape, (str, bytes, bytearray)):
        raise TypeError('tape must be an iterable of actions, not a string or bytes')
    try:
        actions = iter(tape)
    except TypeError as exc:
        raise TypeError('tape must be an iterable of actions') from exc

    frames: list[Frame] = []
    emitted = 0
    for action in actions:
        duration_ticks, forward, right, yaw_deg, jump, crouch = _validate_action(action)
        if emitted >= limit:
            continue

        count = min(duration_ticks, limit - emitted)
        for tick in range(count):
            frames.append((
                forward,
                right,
                yaw_deg,
                jump if tick == 0 else False,
                crouch,
            ))
        emitted += count
    return frames
