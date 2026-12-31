"""Find unobstructed test rays near a candidate range in local map geometry."""
from pathlib import Path
import sys
import math
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from training.env import Arena, MOTION_CONFIG
from training.routes import Geometry
from training.spawn import ground_marker


def find(root, length):
    arena = Arena(Geometry(root), MOTION_CONFIG)
    found = []
    for index, marker in enumerate(arena.geo.spawns):
        feet = ground_marker(arena, marker["origin_hu"])
        eye = feet + [0, 0, arena.half(False)[2] * 1.75]
        for angle in range(0, 360, 5):
            yaw = math.radians(angle)
            ray = np.array([math.cos(yaw), math.sin(yaw), 0.])
            hit = arena.geo.trace(eye, ray * (length + 25), mode=arena.mode)
            if not hit or hit[2] != "tri" or abs(hit[1][2]) > .1 or hit[1] @ ray > -.85:
                continue
            distance = hit[0] * (length + 25)
            if abs(distance-length) > 18:
                continue
            valid = True
            for shift in (-24, 0, 24):
                origin = eye + shift * ray
                target = arena.geo.trace(origin, ray * (length + 60), mode=arena.mode)
                if not target or abs(target[0]*(length+60)+shift-distance) > .05:
                    valid = False
                    break
                point = feet + shift * ray
                if arena.overlap(point, arena.half(False)):
                    valid = False
                    break
                floor = arena.geo.trace(point+[0,0,arena.half(False)[2]], np.array([0.,0.,-1.]),
                                        arena.half(False)-arena.cfg["skin"], arena.mode)
                if not floor or floor[1][2] < arena.cfg["floor_z"]:
                    valid = False
                    break
            if valid:
                found.append((index, angle, round(distance, 3)))
                break
        if len(found) >= 3:
            break
    return found


if __name__ == "__main__":
    print(find(Path(sys.argv[1]), float(sys.argv[2])))
