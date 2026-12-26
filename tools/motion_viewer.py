"""Export synthetic 60 Hz trajectories to a self-contained local viewer."""
from pathlib import Path
import argparse
import json

from tools.pilot_sim import Action, HZ
from tools.urban_arena import Arena, BOULEVARD, ROOFS, UNDERPASS, WALL
from tools.urban_probe import control
from tools.roof_drill import PROFILES, rooftops

SCENES = {
    "crossing": ("极限跨越 · 220", rooftops(0, gap=220), "edge"),
    "steps": ("错层屋顶", rooftops(7), "edge"),
    "wall": ("沿墙蹬离", WALL, "wall"),
    "air": ("屋顶二段跳", ROOFS, "roofs"),
    "under": ("低棚与路障", UNDERPASS, "underpass"),
    "slide": ("连续滑跳", BOULEVARD, "hops"),
    "single": ("原地单跳", BOULEVARD, "single"),
}


def _record(s):
    return [*(round(x, 4) for x in s.pos), round(s.speed, 3), round(s.vel[2], 3),
            s.grounded, s.crouched, bool(s.wall), s.sliding, len(s.entries), s.events]


def trace(trial, mode, profile):
    env = Arena(trial, physics=profile)
    frames = [_record(env.state)]
    while not env.state.end:
        s = env.state
        if mode == "single":
            action = Action(jump=s.tick == 0)
        elif mode == "edge":
            edge = trial.course.boxes[len(s.entries)][1][0]
            action = Action(1, jump=s.grounded and 0 <= edge-s.pos[0] <= 45)
        else:
            action = control(mode, env)
        state = env.step(action)
        frames.append(_record(state))
        if mode == "single" and state.grounded:
            break
    return {"frames": frames, "end": state.end or "land"}


def payload():
    out = {"hz": HZ, "scenes": {}, "profiles": {}}
    for key, p in PROFILES.items():
        out["profiles"][key] = [p.gravity, p.ground_takeoff]
    for key, (label, trial, mode) in SCENES.items():
        out["scenes"][key] = {
            "label": label, "boxes": trial.course.boxes,
            "targets": [] if mode == "single" else [p for _, p in trial.targets],
            "runs": {k: trace(trial, mode, p) for k,p in PROFILES.items()},
        }
    return out


def render():
    page = Path(__file__).with_name("motion_viewer.html").read_text(encoding="utf-8")
    data = json.dumps(payload(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return page.replace("/*PAYLOAD*/null", data.replace("<", r"\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("use a new .html file")
    page = render()
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)


if __name__ == "__main__":
    main()
