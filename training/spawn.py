"""Resolve map spawn markers with the same standing hull used by Arena."""
from dataclasses import replace
import numpy as np


def map_markers(geometry):
    return frozenset(tuple(sp["origin_hu"]) for sp in getattr(geometry, "spawns", ())
                     if "origin_hu" in sp)


def ground_marker(arena, origin):
    """Vertical-only placement. Never translate across the map or change geometry."""
    base = np.asarray(origin, dtype=float)
    half = arena.half(False)
    skin = arena.cfg["skin"]
    up = np.array([0., 0., 1.])
    # Search only within one hull radius for a clear starting volume.
    for lift in range(int(half[0]) + 1):
        feet = base + lift * up
        if not arena.overlap(feet, half):
            break
    else:
        raise ValueError("no standing clearance at map marker")
    delta = (arena.geo.bounds[0][2] - feet[2] - half[2]) * up
    hit = arena.geo.trace(feet + half[2] * up, delta, half - skin, arena.mode)
    if not hit or hit[1][2] < arena.cfg["floor_z"]:
        raise ValueError("no walkable surface under map marker")
    placed = feet + hit[0] * delta + skin * up
    if arena.overlap(placed, half):
        raise ValueError("standing hull obstructed at map marker")
    return placed


def resolve_route(arena, route, markers):
    if not route.ground_markers:
        return route

    def place(p):
        if p not in markers:
            raise ValueError("unregistered map marker")
        return tuple(ground_marker(arena, p))

    return replace(route, spawn=place(route.spawn), ground_markers=False,
                   waypoints=tuple(replace(w, pos=place(w.pos)) for w in route.waypoints))
