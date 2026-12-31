"""Audit discrete teacher controls, without training or using held-out routes."""
from pathlib import Path
import json
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from training import PilotArenaEnv, make_course
from training.demo_collector import collect_scripted_demos


def audit():
    names = ("flat_sprint", "slide_hurdle", "wall_corridor", "double_wall")
    data = collect_scripted_demos(courses=names, seeds_per_course=2, require_completed=False)
    rows = []
    start = 0
    for ep in data.episodes:
        env = PilotArenaEnv(make_course(ep["course"], seed=ep["seed"]))
        obs, _ = env.reset(seed=ep["seed"])
        end = start + ep["steps"]
        count = longest = jumps = kicks = 0
        span = best = 0.
        for i in range(start, end):
            if not np.array_equal(obs, data.obs[i]):
                raise ValueError("teacher replay drift")
            before = env.arena.feet.copy()
            attached = env.arena.wall_normal is not None
            obs, _, done, limit, info = env.step(data.actions[i])
            if (done or limit) and i != end-1:
                raise ValueError("premature termination")
            jumps += info["events"].count("jump")
            kicks += info["events"].count("kick")
            if attached and env.arena.wall_normal is not None:
                count += 1
                span += float(np.linalg.norm(env.arena.feet[:2]-before[:2]))
                longest, best = max(count, longest), max(span, best)
            else:
                count, span = 0, 0.
        if bool((done or limit) and info["metrics"].completed) != ep["completed"]:
            raise ValueError("completion mismatch")
        same = bool(ep["seed"] and np.array_equal(data.obs[start:end], data.obs[prev:start])
                    and np.array_equal(data.actions[start:end], data.actions[prev:start]))
        rows.append(dict(**ep, jumps=jumps, kicks=kicks, wall_interval_s=round(longest*env.dt_decision, 4),
                         wall_interval_hu=round(best, 3), identical_to_prior_seed=same))
        prev, start = start, end
    if len(rows) != len(names)*2 or start != data.num_transitions:
        raise ValueError("lost demonstrations")
    return rows


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
