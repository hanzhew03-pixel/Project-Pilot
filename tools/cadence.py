"""Decision scheduling and action holding for 60 Hz physics."""

from collections.abc import Iterable, Mapping
from copy import deepcopy
from typing import Any

PHYSICS_HZ = 60
SUPPORTED_HZ = (10, 15, 20, 30, 60)


def _require_integer(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")


def schedule(hz: int, phase: int, ticks: int) -> list[int]:
    """Return zero-based physical-tick indices for decision frames.

    hz must be 10, 15, 20, 30, or 60. phase is an integer physical-tick
    offset in [0, 60 // hz), and ticks is a nonnegative integer.
    """
    _require_integer(hz, "hz")
    _require_integer(phase, "phase")
    _require_integer(ticks, "ticks")

    if hz not in SUPPORTED_HZ:
        raise ValueError("hz must be one of 10, 15, 20, 30, or 60")
    if ticks < 0:
        raise ValueError("ticks must be nonnegative")

    stride = PHYSICS_HZ // hz
    if not 0 <= phase < stride:
        raise ValueError(f"phase must be in [0, {stride}) at {hz} Hz")

    return list(range(phase, ticks, stride))


def hold(
    actions: Iterable[Mapping[str, Any]], stride: int
) -> list[dict[str, Any]]:
    """Expand each decision action into stride physical-tick actions.

    Every non-jump field is held for the full stride. If jump is present,
    its boolean value is retained only on the first frame and is False on
    held frames. An absent jump field remains absent.
    """
    _require_integer(stride, "stride")
    if stride <= 0:
        raise ValueError("stride must be positive")
    if isinstance(actions, (str, bytes, bytearray)) or not isinstance(
        actions, Iterable
    ):
        raise TypeError("actions must be an iterable of action mappings")

    result: list[dict[str, Any]] = []
    for action in actions:
        if not isinstance(action, Mapping):
            raise TypeError("each action must be a mapping")

        for frame_index in range(stride):
            frame = deepcopy(dict(action))
            if "jump" in frame:
                frame["jump"] = bool(frame["jump"]) if frame_index == 0 else False
            result.append(frame)

    return result
