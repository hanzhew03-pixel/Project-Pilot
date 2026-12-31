"""Ordered waypoint routes, D-033 random-order sampling, and synthetic courses.

Supports both self-contained synthetic verification worlds (no local unpacked
Angel City files needed) and real unpacked Geometry(root) route generation.
"""
from dataclasses import dataclass, replace
import itertools
import math
from pathlib import Path
import sys
import numpy as np

_ARENA_DIR = str(Path(__file__).resolve().parents[1] / "tools" / "headless_arena")
if _ARENA_DIR not in sys.path:
    sys.path.insert(0, _ARENA_DIR)

from geometry import Geometry, Grid  # noqa: E402


@dataclass(frozen=True)
class Waypoint:
    """One 3D ordered route checkpoint (feet coordinates, HU)."""

    name: str
    pos: tuple
    radius_xy: float = 42.0
    radius_z: float = 54.0
    require_ground: bool = False

    def __post_init__(self):
        p = tuple(float(x) for x in self.pos)
        if len(p) != 3 or not all(math.isfinite(x) for x in p):
            raise ValueError("waypoint pos must be a finite 3-tuple")
        if self.radius_xy <= 0 or self.radius_z <= 0:
            raise ValueError("waypoint radii must be positive")
        object.__setattr__(self, "pos", p)

    def reached_along_segment(self, p0, p1, *, grounded=True):
        """Continuous segment check so fast pilots never tunnel through a target."""
        if self.require_ground and not grounded:
            return False
        a = np.asarray(p0, dtype=float)
        b = np.asarray(p1, dtype=float)
        c = np.asarray(self.pos, dtype=float)
        ab_xy = b[:2] - a[:2]
        denom = float(ab_xy @ ab_xy)
        t = 0.0 if denom < 1e-12 else max(0.0, min(1.0, float(((c[:2] - a[:2]) @ ab_xy) / denom)))
        closest = a + (b - a) * t
        dxy = math.hypot(float(closest[0] - c[0]), float(closest[1] - c[1]))
        dz = abs(float(closest[2] - c[2]))
        return dxy <= self.radius_xy and dz <= self.radius_z


@dataclass(frozen=True)
class RouteSpec:
    """Complete ordered route specification for one episode."""

    name: str
    spawn: tuple
    spawn_yaw: float
    waypoints: tuple
    time_limit: float = 30.0
    fall_z: float = -120.0
    min_wallruns: int = 0
    ground_markers: bool = False

    def __post_init__(self):
        sp = tuple(float(x) for x in self.spawn)
        if len(sp) != 3 or not all(math.isfinite(x) for x in sp):
            raise ValueError("spawn must be a finite 3-tuple")
        if not math.isfinite(float(self.spawn_yaw)):
            raise ValueError("spawn_yaw must be finite")
        wps = tuple(self.waypoints)
        if not wps or not all(isinstance(w, Waypoint) for w in wps):
            raise ValueError("waypoints must be a nonempty sequence of Waypoint")
        if self.time_limit <= 0 or not math.isfinite(self.time_limit):
            raise ValueError("time_limit must be positive finite")
        if not math.isfinite(self.fall_z):
            raise ValueError("fall_z must be finite")
        if wps[0].reached_along_segment(sp, sp, grounded=True):
            raise ValueError("spawn must not already lie inside the first waypoint")
        object.__setattr__(self, "spawn", sp)
        object.__setattr__(self, "spawn_yaw", float(self.spawn_yaw))
        object.__setattr__(self, "waypoints", wps)


@dataclass(frozen=True)
class CourseBundle:
    """Geometry + route pair ready to hand to PilotArenaEnv."""

    geometry: object
    route: RouteSpec
    clip_mode: str | None = None  # Follow physics config unless explicitly overridden.


def sample_ordered_routes(points, spawn, spawn_yaw, map_span, *, count=4,
                          seed=0, num_orders=2, short_frac=0.30, long_frac=0.70,
                          time_limit=45.0, fall_z=-120.0):
    """D-033 random-order 4-5 point route generator mixing long and short legs.

    Uses the full arena map_span (never shrunk per draw). Guarantees the spawn
    is not inside the first target and each returned order contains at least one
    adjacent leg <= short_frac * map_span and one >= long_frac * map_span.
    """
    if count not in (4, 5):
        raise ValueError("D-033 requires 4 or 5 waypoints")
    if num_orders < 1:
        raise ValueError("num_orders must be >= 1")
    if map_span <= 0 or not math.isfinite(map_span):
        raise ValueError("map_span must be positive finite")
    if len(points) < count:
        raise ValueError("not enough candidate points")
    wps = [v if isinstance(v, Waypoint) else Waypoint(name=str(k), pos=v)
           for k, v in (points.items() if isinstance(points, dict) else enumerate(points))]
    sp = np.asarray(spawn, dtype=float)
    rng = np.random.default_rng(seed)
    short_max = short_frac * map_span
    long_min = long_frac * map_span
    max_draws = 1 if len(wps) == count else 32
    valid = []
    for _ in range(max_draws):
        pool = list(wps)
        rng.shuffle(pool)
        selected = pool[:count]
        cand = []
        for perm in itertools.permutations(selected):
            if perm[0].reached_along_segment(sp, sp, grounded=True):
                continue
            legs = [
                math.hypot(b.pos[0] - a.pos[0], b.pos[1] - a.pos[1])
                for a, b in zip(perm, perm[1:])
            ]
            if any(d <= short_max for d in legs) and any(d >= long_min for d in legs):
                cand.append(perm)
        if len(cand) >= num_orders:
            valid = cand
            break
    if len(valid) < num_orders:
        raise ValueError(f"only {len(valid)} valid D-033 orders found (need {num_orders})")
    chosen_idx = rng.choice(len(valid), size=num_orders, replace=False)
    routes = []
    for i, idx in enumerate(chosen_idx):
        perm = valid[int(idx)]
        routes.append(RouteSpec(
            name=f"d033_{count}pt_s{seed}_o{i}",
            spawn=tuple(float(x) for x in sp),
            spawn_yaw=float(spawn_yaw),
            waypoints=perm,
            time_limit=time_limit,
            fall_z=fall_z,
        ))
    return routes


def _quad_tris(p0, p1, p2, p3):
    return [np.array([p0, p1, p2], float), np.array([p0, p2, p3], float)]


def _box_tris(lo, hi):
    x0, y0, z0 = map(float, lo)
    x1, y1, z1 = map(float, hi)
    tris = []
    # Top (+Z) and bottom (-Z)
    tris += _quad_tris([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1])
    tris += _quad_tris([x0, y0, z0], [x0, y1, z0], [x1, y1, z0], [x1, y0, z0])
    # -Y and +Y faces
    tris += _quad_tris([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1])
    tris += _quad_tris([x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [x1, y1, z0])
    # -X and +X faces
    tris += _quad_tris([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0])
    tris += _quad_tris([x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1])
    return tris


def _build_synthetic_geometry(boxes):
    tris = []
    for lo, hi in boxes:
        tris.extend(_box_tris(lo, hi))
    arr = np.asarray(tris, dtype=float)
    arr.flags.writeable = False
    g = Geometry.__new__(Geometry)
    g.tri = arr
    g.grid = Grid(arr)
    g.source_ids = np.arange(len(arr), dtype=np.int32)
    g.layers = {"off": None}
    g.bounds = np.array([arr.min((0, 1)), arr.max((0, 1))], dtype=float)
    return g


def make_course(name="flat_sprint", *, seed=0):
    """Create a deterministic synthetic CourseBundle for offline verification."""
    if name == "flat_sprint":
        geo = _build_synthetic_geometry([([-120, -240, -32], [1100, 240, 0])])
        route = RouteSpec(
            name="flat_sprint",
            spawn=(0.0, 0.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("mid", (450.0, 0.0, 0.0), radius_xy=44.0, radius_z=64.0),
                Waypoint("goal", (900.0, 0.0, 0.0), radius_xy=48.0, radius_z=64.0),
            ),
            time_limit=12.0,
        )
        return CourseBundle(geo, route)

    if name == "slide_hurdle":
        # Floor + low soffit (z=54..110, stand height=72 -> must crouch/slide!) + low hurdle (z=0..30).
        geo = _build_synthetic_geometry([
            ([-120, -200, -32], [1100, 200, 0]),
            ([260, -200, 54], [420, 200, 110]),
            ([640, -200, 0], [676, 200, 28]),
        ])
        route = RouteSpec(
            name="slide_hurdle",
            spawn=(0.0, 0.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("under_soffit", (460.0, 0.0, 0.0), radius_xy=44.0, radius_z=64.0),
                Waypoint("past_hurdle", (880.0, 0.0, 0.0), radius_xy=48.0, radius_z=64.0),
            ),
            time_limit=15.0,
        )
        return CourseBundle(geo, route)

    if name == "wall_corridor":
        # Launch pad -> 520 HU chasm (exceeds double-jump reach) with runnable wall on left (y = +80).
        geo = _build_synthetic_geometry([
            ([-120, -160, -32], [220, 160, 0]),
            ([740, -280, -32], [1280, 160, 0]),
            ([120, 80, 0], [820, 112, 260]),
        ])
        route = RouteSpec(
            name="wall_corridor",
            spawn=(0.0, 56.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("mid_wall", (480.0, 56.0, 48.0), radius_xy=64.0, radius_z=96.0),
                Waypoint("landing", (960.0, -90.0, 0.0), radius_xy=80.0, radius_z=80.0, require_ground=True),
            ),
            time_limit=15.0,
            min_wallruns=1,
        )
        return CourseBundle(geo, route)

    if name == "double_wall":
        # Alternating left wall (y=80, feet at y=64) then right wall (y=-80, feet at y=-64)
        # across a 680 HU chasm (128 HU lateral span matches 205 HU/s outward wall-kick arc).
        geo = _build_synthetic_geometry([
            ([-120, -180, -32], [200, 180, 0]),
            ([880, -180, -32], [1480, 240, 0]),
            ([120, 80, 0], [560, 112, 280]),
            ([460, -112, 0], [920, -80, 280]),
        ])
        route = RouteSpec(
            name="double_wall",
            spawn=(0.0, 56.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("wall1", (360.0, 64.0, 48.0), radius_xy=72.0, radius_z=110.0),
                Waypoint("wall2", (720.0, -64.0, 48.0), radius_xy=72.0, radius_z=110.0),
                Waypoint("finish", (1160.0, 100.0, 0.0), radius_xy=96.0, radius_z=80.0, require_ground=True),
            ),
            time_limit=20.0,
            min_wallruns=2,
        )
        return CourseBundle(geo, route)

    if name == "mixed_five_point":
        # Open courtyard (1200 x 1200 HU) with side walls and a central low platform;
        # supports D-033 random-order 5-point permutations.
        geo = _build_synthetic_geometry([
            ([-650, -650, -32], [650, 650, 0]),
            ([-650, 620, 0], [650, 650, 260]),
            ([-650, -650, 0], [650, -620, 260]),
            ([-120, -120, 0], [120, 120, 24]),
        ])
        pool = {
            "north_west": Waypoint("north_west", (-460.0, 460.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "near_nw": Waypoint("near_nw", (-260.0, 420.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "south_east": Waypoint("south_east", (460.0, -460.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "north_east": Waypoint("north_east", (460.0, 440.0, 0.0), radius_xy=56.0, radius_z=72.0),
            "south_west": Waypoint("south_west", (-460.0, -440.0, 0.0), radius_xy=56.0, radius_z=72.0),
        }
        route = sample_ordered_routes(
            pool, spawn=(0.0, 0.0, 24.0), spawn_yaw=0.0, map_span=1200.0,
            count=5, seed=seed, num_orders=1, time_limit=45.0,
        )[0]
        return CourseBundle(geo, route)

    if name == "stim_combo_lane":
        # D-043 paired Stim vs no-Stim speed/traversal lane:
        # sprint run-up -> 500 HU chasm with runnable left wall -> landing pad with low soffit slide -> long sprint finish.
        geo = _build_synthetic_geometry([
            ([-120, -180, -32], [320, 180, 0]),
            ([820, -240, -32], [1860, 180, 0]),
            ([200, 80, 0], [900, 112, 260]),
            ([1180, -240, 54], [1340, 180, 110]),
        ])
        route = RouteSpec(
            name="stim_combo_lane",
            spawn=(0.0, 56.0, 0.0),
            spawn_yaw=0.0,
            waypoints=(
                Waypoint("wall_apex", (560.0, 56.0, 48.0), radius_xy=68.0, radius_z=96.0),
                Waypoint("post_landing", (1020.0, -40.0, 0.0), radius_xy=80.0, radius_z=80.0, require_ground=True),
                Waypoint("post_slide_goal", (1660.0, -40.0, 0.0), radius_xy=72.0, radius_z=72.0, require_ground=True),
            ),
            time_limit=22.0,
            min_wallruns=1,
        )
        return CourseBundle(geo, route)

    raise ValueError(f"unknown synthetic course: {name!r}")


def routes_from_angel_city_geometry(geo, *, count=4, seed=0, num_orders=2,
                                    min_sep=220.0, time_limit=45.0):
    """Build D-033 routes directly from unpacked Angel City Geometry.spawns."""
    spawns = getattr(geo, "spawns", None)
    if not spawns or len(spawns) < count + 1:
        raise ValueError("geometry lacks Angel City spawnpoints")
    bounds = geo.bounds
    map_span = float(max(bounds[1][0] - bounds[0][0], bounds[1][1] - bounds[0][1]))
    coords = []
    for i, sp in enumerate(spawns):
        pos = sp.get("origin_hu") or sp.get("origin") or sp.get("pos")
        if pos is None or len(pos) != 3:
            continue
        p = tuple(float(x) for x in pos)
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= min_sep for _, q in coords):
            coords.append((f"sp_{i}", p))
    if len(coords) < count + 1:
        raise ValueError("not enough separated Angel City spawnpoints")
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(coords))
    spawn_pt = coords[int(idx[0])][1]
    pool = {
        coords[int(j)][0]: Waypoint(coords[int(j)][0], coords[int(j)][1], radius_xy=56.0, radius_z=72.0)
        for j in idx[1:min(len(idx), 12)]
    }
    routes = sample_ordered_routes(
        pool, spawn=spawn_pt, spawn_yaw=0.0, map_span=map_span,
        count=count, seed=seed, num_orders=num_orders, time_limit=time_limit,
        fall_z=float(bounds[0][2]) - 120.0,
    )
    return [replace(r, ground_markers=True) for r in routes]
