"""Strictly open-loop causal A/B replay harness for sanitized development bundles.

Evaluates Arena(config_a) vs Arena(config_b) against sanitized host-input turn
bundles (host12.json / general12.json) and natural-timeout straight-wall bundles
(wall12.json) without ever feeding measured trajectories back into simulator state.

Units: HU, seconds, degrees, feet origin.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from geometry import Geometry, Grid  # noqa: E402
from motion import Arena, CONFIG  # noqa: E402


def make_flat_world():
    """Minimal flat floor geometry for open-loop host-input air-turn replay."""
    g = Geometry.__new__(Geometry)
    g.tri = np.array([[[-2000.0, -2000.0, 0.0], [2000.0, -2000.0, 0.0], [0.0, 2000.0, 0.0]]], float)
    g.grid = Grid(g.tri)
    g.source_ids = np.arange(1, dtype=np.int32)
    g.layers = {"off": None, "calibrated": None}
    return g


def make_straight_wall_world(*, axis="y", wall_plane=33.1587):
    """Minimal open floor + long straight wall for open-loop wall12 replay.

    axis='y': wall parallel to X axis at y = wall_plane facing -Y (wall12 batch 3/4).
    axis='x': wall parallel to Y axis at x = wall_plane facing -X.
    """
    if axis == "y":
        tris = np.array([
            [[-2000.0, -2000.0, -400.0], [2000.0, -2000.0, -400.0], [0.0, 2000.0, -400.0]],
            [[-2000.0, wall_plane, -400.0], [2000.0, wall_plane, -400.0], [2000.0, wall_plane, 600.0]],
            [[-2000.0, wall_plane, -400.0], [2000.0, wall_plane, 600.0], [-2000.0, wall_plane, 600.0]],
        ], float)
    elif axis == "x":
        tris = np.array([
            [[-2000.0, -2000.0, -400.0], [2000.0, -2000.0, -400.0], [0.0, 2000.0, -400.0]],
            [[wall_plane, -2000.0, -400.0], [wall_plane, 2000.0, -400.0], [wall_plane, 2000.0, 600.0]],
            [[wall_plane, -2000.0, -400.0], [wall_plane, 2000.0, 600.0], [wall_plane, -2000.0, 600.0]],
        ], float)
    else:
        raise ValueError(f"unsupported wall axis: {axis!r}")
    g = Geometry.__new__(Geometry)
    g.tri = tris
    g.grid = Grid(tris)
    g.source_ids = np.arange(len(tris), dtype=np.int32)
    g.layers = {"off": None, "calibrated": None}
    return g


def replay_host_turn(trial, cfg_path=CONFIG, *, max_steps=240):
    """Replay one host-key/mouse air-turn trial strictly causally and open-loop.

    At each 60 Hz step t_step, applies ONLY host key and calibrated mouse events
    with timestamp <= t_step. Never reads measured sample positions or velocities.
    """
    env = Arena(make_flat_world(), cfg_path, mode="off")
    env.reset([0.0, 0.0, 0.0])
    dt = 1.0 / float(env.cfg["hz"])
    keys = trial["keys"]
    mouse = trial["mouse"]

    def _causal_input(t_step):
        kstate = {"W": 0, "S": 0, "A": 0, "D": 0, "jump": 0}
        for tk, key, down in keys:
            if float(tk) <= t_step + 1e-12:
                kstate[key] = int(down)
        yaw = 0.0
        for tm, _, yaw_est in mouse:
            if float(tm) <= t_step + 1e-12:
                yaw = float(yaw_est)
        return (kstate["W"] - kstate["S"], kstate["D"] - kstate["A"]), bool(kstate["jump"]), yaw

    took_off = False
    takeoff_pos = None
    for step_idx in range(max_steps):
        direction, jump, yaw = _causal_input(step_idx * dt)
        prev_vel = env.vel.copy()
        env.step(direction, sprint=True, jump=jump, view_yaw=yaw)
        if not took_off and "jump" in env.events:
            took_off = True
            takeoff_pos = env.feet.copy()
        elif took_off:
            h = env.half(env.hull_low)
            skin = env.cfg["skin"]
            floor = env.geo.trace(
                env.feet + np.array([0.0, 0.0, h[2]]),
                np.array([0.0, 0.0, -skin * 4.0]),
                h - skin,
                env.mode,
            )
            if floor and floor[1][2] >= env.cfg["floor_z"] and env.vel[2] <= 0.0:
                vx, vy = float(prev_vel[0]), float(prev_vel[1])
                return {
                    "turn_degrees": math.degrees(math.atan2(vy, vx)),
                    "lateral_distance": float(env.feet[1] - takeoff_pos[1]),
                    "exit_speed": math.hypot(vx, vy),
                }
    raise RuntimeError("air-turn trial did not land within max_steps")


def _within_10_pct(real_val, sim_val):
    if abs(real_val) <= 1e-12:
        return abs(sim_val) <= 1e-12
    return abs(sim_val - real_val) / abs(real_val) <= 0.10


def evaluate_host_bundle(trials, cfg_a=CONFIG, cfg_b=None, *, batches=None):
    """Evaluate A vs optional B on a host-input air-turn bundle."""
    selected = []
    for idx, t in enumerate(trials):
        b_id = t.get("batch")
        if batches is not None:
            if b_id not in batches:
                continue
        elif b_id == 0:
            # Skip sensitivity-only calibration batch by default when batch field exists.
            continue
        selected.append((idx, t))

    def _run_cfg(cfg_p):
        deg_e, lat_e, spd_e = [], [], []
        passed = 0
        rows = []
        for idx, t in selected:
            sim = replay_host_turn(t, cfg_p)
            base = t["baseline"]
            rd = float(base["turn_degrees"][0])
            rl = float(base["lateral_distance"][0])
            rs = float(base["exit_speed"][0])
            ok = (
                _within_10_pct(rd, sim["turn_degrees"])
                and _within_10_pct(rl, sim["lateral_distance"])
                and _within_10_pct(rs, sim["exit_speed"])
            )
            if ok:
                passed += 1
            deg_e.append(abs(sim["turn_degrees"] - rd))
            lat_e.append(abs(sim["lateral_distance"] - rl))
            spd_e.append(abs(sim["exit_speed"] - rs))
            rows.append({
                "index": idx,
                "batch": t.get("batch"),
                "passed_90": ok,
                "turn_degrees": [round(rd, 4), round(sim["turn_degrees"], 4)],
                "lateral_distance": [round(rl, 4), round(sim["lateral_distance"], 4)],
                "exit_speed": [round(rs, 4), round(sim["exit_speed"], 4)],
            })
        n = max(len(selected), 1)
        return {
            "trials": len(selected),
            "passed_90": passed,
            "mae": {
                "turn_degrees": round(sum(deg_e) / n, 4),
                "lateral_distance": round(sum(lat_e) / n, 4),
                "exit_speed": round(sum(spd_e) / n, 4),
            },
            "rows": rows,
        }

    out = {"config_a": _run_cfg(cfg_a)}
    if cfg_b is not None:
        out["config_b"] = _run_cfg(cfg_b)
    return out


def replay_wall12_open_wall(trial, cfg_path=CONFIG, *, wall_limit_override=None, max_steps=180):
    """Replay one open-wall natural-timeout trial (wall12 batch 3/4) strictly open-loop.

    Initializes from sample 0 (setup origin before wall contact) and drives steady
    forward W input until natural wall timeout detach. Uses zero mid-flight feedback.
    """
    s0 = trial["samples"][0]
    # Infer straight wall contact feet coordinate from sustained wall samples (constant Y on batch 3/4).
    wall_samples = [s for s in trial["samples"] if s[9] == "sample" and s[12]]
    if not wall_samples:
        raise ValueError("trial lacks wall_running samples")
    wall_y_feet = float(wall_samples[0][4])
    start_pos = [float(s0[3]), float(s0[4]), float(s0[5])]
    start_vel = [float(s0[6]), float(s0[7]), float(s0[8])]
    init_yaw = float(s0[10])

    # Determine wall side sign (+Y wall if wall_y_feet > start_pos[1], else -Y).
    side_sign = 1.0 if wall_y_feet >= start_pos[1] else -1.0
    env = Arena(make_straight_wall_world(axis="y", wall_plane=wall_y_feet + side_sign * 16.0), cfg_path, mode="off")
    if wall_limit_override is not None:
        env.cfg["wall_limit"] = float(wall_limit_override)
    env.reset(start_pos)
    env.vel[:] = start_vel

    dt = 1.0 / float(env.cfg["hz"])
    entry = None
    detach = None
    # Keep steady forward drive along the wall direction (using initial heading sign; no feedback!).
    drive_yaw = 0.0 if start_vel[0] >= 0.0 else 180.0
    for step_idx in range(max_steps):
        ts = step_idx * dt
        prev_feet = env.feet.copy()
        prev_on_wall = env.wall_normal is not None
        yaw_cmd = init_yaw if entry is None else drive_yaw
        env.step((1, 0), sprint=True, wall_side=(0, side_sign, 0), view_yaw=yaw_cmd, view_pitch=0.0)
        tr = env.wall_transition
        if entry is None:
            if tr is not None and tr["kind"] == "entry":
                entry = (ts + float(tr["time"]), tr["contact_feet"].copy())
            elif "wall" in env.events:
                entry = (ts, prev_feet.copy())
        elif detach is None:
            if tr is not None and tr["kind"] in ("limit", "detach"):
                detach = (ts + float(tr["time"]), tr["contact_feet"].copy())
                break
            if prev_on_wall and env.wall_normal is None:
                detach = (ts, prev_feet.copy())
                break
    if entry is None or detach is None:
        raise RuntimeError("wall12 trial failed to observe both entry and natural detach")

    disp = detach[1] - entry[1]
    return {
        "distance": math.hypot(float(disp[0]), float(disp[1])),
        "duration": float(detach[0] - entry[0]),
        "height_change": abs(float(disp[2])),
    }


def evaluate_wall12_bundle(trials, cfg_a=CONFIG, cfg_b=None, *, batches=(3, 4), wall_limit_override=None):
    """Evaluate A vs optional B on wall12 natural-timeout open-wall trials."""
    selected = [(i, t) for i, t in enumerate(trials) if t.get("batch") in batches]

    def _run_cfg(cfg_p):
        passed = 0
        dist_e, dur_e, dz_e = [], [], []
        rows = []
        for idx, t in selected:
            evs = {e[9]: e for e in t["events"]}
            ws, wd = evs["wall_start"], evs["wall_detach"]
            r_dist = math.hypot(float(wd[3] - ws[3]), float(wd[4] - ws[4]))
            r_dur = float(wd[1] - ws[1])
            r_dz = abs(float(wd[5] - ws[5]))
            sim = replay_wall12_open_wall(t, cfg_p, wall_limit_override=wall_limit_override)
            s_dist = max(0.0, 1.0 - abs(sim["distance"] - r_dist) / r_dist)
            s_dur = max(0.0, 1.0 - abs(sim["duration"] - r_dur) / r_dur)
            s_dz = max(0.0, 1.0 - abs(sim["height_change"] - r_dz) / r_dz)
            worst = min(s_dist, s_dur, s_dz)
            ok = worst >= 0.90
            if ok:
                passed += 1
            dist_e.append(abs(sim["distance"] - r_dist))
            dur_e.append(abs(sim["duration"] - r_dur))
            dz_e.append(abs(sim["height_change"] - r_dz))
            rows.append({
                "index": idx,
                "batch": t.get("batch"),
                "trial": t.get("trial"),
                "passed_90": ok,
                "worst_similarity": round(worst, 4),
                "distance": [round(r_dist, 3), round(sim["distance"], 3)],
                "duration": [round(r_dur, 5), round(sim["duration"], 5)],
                "height_change": [round(r_dz, 3), round(sim["height_change"], 3)],
            })
        n = max(len(selected), 1)
        return {
            "trials": len(selected),
            "passed_90": passed,
            "mae": {
                "distance": round(sum(dist_e) / n, 4),
                "duration": round(sum(dur_e) / n, 5),
                "height_change": round(sum(dz_e) / n, 4),
            },
            "rows": rows,
        }

    out = {"config_a": _run_cfg(cfg_a)}
    if cfg_b is not None:
        out["config_b"] = _run_cfg(cfg_b)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config-a", default=str(CONFIG))
    p.add_argument("--config-b", default=None)
    p.add_argument("--host", action="append", default=[], help="Sanitized host12/general12 JSON path")
    p.add_argument("--wall12", default=None, help="Sanitized wall12 JSON path")
    p.add_argument("--wall-limit", type=float, default=None, help="Optional wall_limit override (e.g. 1.75)")
    args = p.parse_args(argv)

    summary = {"config_a": args.config_a, "config_b": args.config_b}
    if args.host:
        summary["host_bundles"] = {}
        for hpath in args.host:
            trials = json.loads(Path(hpath).read_bytes())
            summary["host_bundles"][Path(hpath).name] = evaluate_host_bundle(
                trials, cfg_a=args.config_a, cfg_b=args.config_b
            )
    if args.wall12:
        wtrials = json.loads(Path(args.wall12).read_bytes())
        summary["wall12"] = evaluate_wall12_bundle(
            wtrials, cfg_a=args.config_a, cfg_b=args.config_b, wall_limit_override=args.wall_limit
        )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
