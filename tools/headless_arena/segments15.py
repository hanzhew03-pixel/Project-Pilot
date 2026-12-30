"""Sweep each ordered leg independently. Never trace the endpoint chord."""
import numpy as np


def advance_detailed(origin, legs, trace, skin):
    """Sweep ordered legs independently and return (pos, velocity, contacts, normals)."""
    pos = np.array(origin, dtype=float, copy=True)
    velocity = np.zeros(3)
    contacts = 0
    hit_normals = []
    for delta, terminal in legs:
        remaining = np.array(delta, dtype=float, copy=True)
        velocity = np.array(terminal, dtype=float, copy=True)
        planes = []
        for _ in range(4):
            if remaining @ remaining < 1e-22:
                break
            hit = trace(pos, remaining)
            if hit is None:
                pos += remaining
                break
            fraction, normal = hit[:2]
            normal = np.asarray(normal, dtype=float)
            if not 0 <= fraction <= 1 or not abs(normal @ normal - 1) < 1e-5:
                raise ValueError("invalid segment contact")
            contacts += 1
            hit_normals.append(normal.copy())
            pos += fraction * remaining + skin * normal
            remaining *= 1 - fraction
            planes.append(normal)
            for vector in (remaining, velocity):
                for plane in planes:
                    vector -= min(0., float(vector @ plane)) * plane
                if any(vector @ plane < -1e-8 for plane in planes):
                    axis = np.cross(planes[-2], planes[-1])
                    norm = axis @ axis
                    vector[:] = axis * (axis @ vector) / norm if norm > 1e-12 else 0.
                    if any(vector @ plane < -1e-8 for plane in planes):
                        vector[:] = 0.
        else:
            velocity[:] = 0.
            break
    return pos, velocity, contacts, hit_normals


def advance(origin, legs, trace, skin):
    pos, velocity, contacts, _ = advance_detailed(origin, legs, trace, skin)
    return pos, velocity, contacts
