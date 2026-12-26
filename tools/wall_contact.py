"""Original, offline, analytic wall contact for a horizontal movement arena.

All quantities are synthetic simulation units. The simulation runs at 60 Hz,
z is up, and these functions operate only on horizontal x/y velocities.
The supplied normal points outward from the wall into free space.
"""

from math import hypot, isfinite
from typing import NamedTuple

__all__ = [
    "ACTOR_CROUCH_HEIGHT",
    "ACTOR_HALF_WIDTH",
    "ACTOR_HEIGHT",
    "RUN_SPEED",
    "SIMULATION_HZ",
    "TICK_DT",
    "Z_UP",
    "WallFrame",
    "kick",
    "wall_frame",
]

SIMULATION_HZ = 60
TICK_DT = 1.0 / SIMULATION_HZ
Z_UP = True
RUN_SPEED = 260.0
ACTOR_HALF_WIDTH = 12.0
ACTOR_HEIGHT = 64.0
ACTOR_CROUCH_HEIGHT = 36.0

Vector = tuple[float, float]


class WallFrame(NamedTuple):
    """Immutable velocity decomposition relative to an outward wall normal."""

    normal: Vector
    tangential_velocity: Vector
    normal_velocity: Vector
    rebuilt_velocity: Vector


def _finite_pair(x: float, y: float, x_name: str, y_name: str) -> Vector:
    """Convert and validate a horizontal pair without other side effects."""

    try:
        x_value = float(x)
        y_value = float(y)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{x_name} and {y_name} must be real numbers") from exc

    if not (isfinite(x_value) and isfinite(y_value)):
        raise ValueError(f"{x_name} and {y_name} must be finite")

    return x_value, y_value


def _finite_positive_impulse(impulse: float) -> float:
    try:
        value = float(impulse)
    except (TypeError, ValueError) as exc:
        raise ValueError("impulse must be a positive real number") from exc

    if not isfinite(value) or value <= 0.0:
        raise ValueError("impulse must be finite and positive")

    return value


def wall_frame(vx: float, vy: float, nx: float, ny: float) -> WallFrame:
    """Normalize a wall normal and decompose a horizontal velocity.

    The returned normal is a unit vector. The tangential and normal velocity
    vectors are orthogonal and sum to rebuilt_velocity, which reconstructs
    the input velocity. A zero-length or non-finite normal is rejected.
    """

    velocity_x, velocity_y = _finite_pair(vx, vy, "vx", "vy")
    normal_x, normal_y = _finite_pair(nx, ny, "nx", "ny")
    length = hypot(normal_x, normal_y)
    if length == 0.0:
        raise ValueError("wall normal must be nonzero")

    unit_x = normal_x / length
    unit_y = normal_y / length
    tangent_x = -unit_y
    tangent_y = unit_x

    normal_speed = velocity_x * unit_x + velocity_y * unit_y
    tangential_speed = velocity_x * tangent_x + velocity_y * tangent_y

    normal_velocity = (normal_speed * unit_x, normal_speed * unit_y)
    tangential_velocity = (
        tangential_speed * tangent_x,
        tangential_speed * tangent_y,
    )
    rebuilt_velocity = (
        tangential_velocity[0] + normal_velocity[0],
        tangential_velocity[1] + normal_velocity[1],
    )

    return WallFrame(
        normal=(unit_x, unit_y),
        tangential_velocity=tangential_velocity,
        normal_velocity=normal_velocity,
        rebuilt_velocity=rebuilt_velocity,
    )


def kick(
    vx: float,
    vy: float,
    nx: float,
    ny: float,
    impulse: float,
) -> Vector:
    """Return a kicked horizontal velocity in simulation units per second.

    The tangential velocity is preserved. The velocity along the normalized
    outward normal is set to the positive impulse, so an inward contact is
    replaced rather than having the impulse added to its inward velocity.
    """

    value = _finite_positive_impulse(impulse)
    frame = wall_frame(vx, vy, nx, ny)
    normal_x, normal_y = frame.normal
    tangent_x, tangent_y = frame.tangential_velocity

    return (
        tangent_x + value * normal_x,
        tangent_y + value * normal_y,
    )
