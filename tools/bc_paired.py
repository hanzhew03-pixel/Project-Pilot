"""Paired diagnostics for Project Pilot a32c705. No optimization or writes."""
import argparse
import json
from pathlib import Path
import numpy as np
from tools import parkour_bc as roof, long_course as long, ravine_bc as canyon


def paired(root, skill):
    path = root / (skill + ".npz")
    if skill == "bc1":
        policy = roof.load_policy(path)
        for side in (-1, 1):
            for angle in (-105, -88, -12, 12, 88, 105):
                yield {"side": side, "yaw": angle}, [
                    roof.run(side, angle, fn) for fn in (roof.guide, policy)]
    elif skill == "bc2":
        policy = roof.load_policy(path)
        for seed in range(400, 404):
            for yaw, speed in long.STARTS:
                yield {"seed": seed, "yaw": yaw, "speed": speed}, [
                    long.attempt(long.build("switchback", seed), fn, yaw, speed, paced=True)
                    for fn in (long.guide, policy)]
    else:
        with np.load(path, allow_pickle=False) as data:
            weights = [data[f"arr_{i}"] for i in range(6)]
        if not all(np.isfinite(w).all() for w in weights):
            raise ValueError("Nonfinite checkpoint")
        policy = canyon.student(weights)
        for extension in (-15, 15, 45):
            for side in (-1, 1):
                for gravity, accel in ((740, 480), (760, 520)):
                    results = []
                    for fn in (canyon.coach, policy):
                        end, chain, ticks, errors = canyon.episode(
                            fn, side, gravity, accel, extension=extension)
                        results.append(dict(end=end, chain=chain, ticks=ticks, errors=errors))
                    yield dict(extension=extension, side=side, g=gravity, a=accel), results


def clean(skill, row):
    if row["end"] != "finish":
        return False
    if skill == "bc1":
        return row["gates"] == 5
    if skill == "bc2":
        return row["gates"] == 12 and row["errors"] == 0
    return row["chain"] == (2, 3, 4) and row["errors"] == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("skill", choices=("bc1", "bc2", "bc3"))
    args = parser.parse_args()
    for case, (guide, student) in paired(args.root, args.skill):
        print(json.dumps(dict(case=case, guide=guide, student=student,
                              guide_ok=clean(args.skill, guide),
                              student_ok=clean(args.skill, student))), flush=True)
