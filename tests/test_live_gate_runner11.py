"""Unit and Angel City offline self-consistency tests for live_gate_runner11."""
import json
import math
from pathlib import Path
import sys
import unittest
import numpy as np

_REPO = Path(__file__).resolve().parents[1]
_ARENA = _REPO / "tools" / "headless_arena"
for _p in (str(_ARENA), str(_REPO)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import live_gate_runner11 as lgr  # noqa: E402
import gate_extract11 as gx  # noqa: E402
import stim_gate11 as sg  # noqa: E402
from motion import Arena  # noqa: E402
import protocol_pack11 as pp  # noqa: E402
from tools import motion_gate  # noqa: E402


def _sim_to_m90_frames(arena, step_specs, *, start_pos, start_vel=(0.0, 0.0, 0.0),
                       start_yaw=0.0, start_crouch=False, stim_active=False):
    """Synthesize M90Frames directly from Arena to verify parser + causal open-loop replay."""
    arena.reset(start_pos, crouch=start_crouch)
    arena.vel[:] = np.asarray(start_vel, dtype=float)
    dt = 1.0 / float(arena.cfg["hz"])
    frames = [
        lgr.M90Frame(
            seq=0, t=10.0,
            pos=tuple(float(x) for x in arena.feet),
            vel=tuple(float(x) for x in arena.vel),
            yaw=float(start_yaw), pitch=0.0,
            fwd=0.0, right=0.0,
            grounded=gx._arena_grounded(arena),
            wall_running=arena.wall_normal is not None,
            crouched=bool(arena.crouched),
            sliding_flag=1 if arena.in_slide else 0,
            stim_active=bool(stim_active),
            held_jump=False, held_duck=bool(start_crouch),
        )
    ]
    events = []
    for k, spec in enumerate(step_specs, start=1):
        fwd, right = spec.get("direction", (0.0, 0.0))
        yaw = float(spec.get("view_yaw", start_yaw))
        jump = bool(spec.get("jump", False))
        crouch = bool(spec.get("crouch", False))
        tact = bool(spec.get("tactical", False))
        pre_pos = tuple(float(x) for x in arena.feet)
        pre_vel = tuple(float(x) for x in arena.vel)
        arena.step(
            direction=(fwd, right),
            sprint=bool(spec.get("sprint", (abs(fwd) > 0.05 or abs(right) > 0.05) and not crouch)),
            crouch=crouch,
            jump=jump,
            wall_side=spec.get("wall_side"),
            view_yaw=yaw,
            view_pitch=spec.get("view_pitch"),
            tactical=tact,
        )
        t_cur = 10.0 + k * dt
        for ev in arena.events:
            mapped = {
                "jump": "jump",
                "double": "double_jump",
                "wall": "wall_start",
                "kick": "jump",
            }.get(ev)
            if mapped:
                # Match real TF2 engine callbacks: jump/double_jump fire pre-impulse; wall_start fires at wall contact
                if mapped == "wall_start" and arena.wall_transition is not None:
                    epos = tuple(float(x) for x in arena.wall_transition["contact_feet"])
                    evel = tuple(float(x) for x in arena.wall_transition["contact_vel"])
                    et = t_cur - dt + float(arena.wall_transition["time"])
                elif mapped in ("jump", "double_jump"):
                    epos, evel = pre_pos, pre_vel
                    et = t_cur - (dt if mapped == "jump" else 0.0)
                else:
                    epos = tuple(float(x) for x in arena.feet)
                    evel = tuple(float(x) for x in arena.vel)
                    et = t_cur
                events.append(lgr.M90Event(
                    kind=mapped, t=et,
                    pos=epos, vel=evel,
                ))
        frames.append(lgr.M90Frame(
            seq=k, t=t_cur,
            pos=tuple(float(x) for x in arena.feet),
            vel=tuple(float(x) for x in arena.vel),
            yaw=yaw, pitch=0.0,
            fwd=float(fwd), right=float(right),
            grounded=gx._arena_grounded(arena),
            wall_running=arena.wall_normal is not None,
            crouched=bool(arena.crouched),
            sliding_flag=1 if arena.in_slide else 0,
            stim_active=bool(stim_active or tact),
            held_jump=jump, held_duck=crouch,
        ))
    return frames, events


class TestLiveGateRunner11(unittest.TestCase):
    def test_frozen_manifest_schema_and_determinism(self):
        p1 = lgr.build_frozen_motion_90_plan("abc1234", seed=20261230, reviewed=False)
        p2 = lgr.build_frozen_motion_90_plan("abc1234", seed=20261230, reviewed=False)
        self.assertEqual(p1, p2)
        m = p1["manifest"]
        self.assertEqual(m["protocol"], motion_gate.VERSION)
        self.assertEqual(len(m["sessions"]), motion_gate.TRIALS)
        self.assertEqual(len(set(m["sessions"])), motion_gate.TRIALS)
        self.assertTrue(m["frozen"])
        self.assertFalse(m["reviewed"])
        self.assertFalse(set(m["sessions"]).intersection(m["excluded"]))
        # Must cover both +Y and -Y walls and both left and right air turns
        wall_signs = {pl["trials"]["wall_run"]["wall_sign"] for pl in p1["plans"]}
        lurch_keys = {pl["trials"]["air_turn"]["lurch_key"] for pl in p1["plans"]}
        self.assertEqual(wall_signs, {-1, 1})
        self.assertEqual(lurch_keys, {"a", "d"})

    def test_frozen_stim_plan(self):
        sp = lgr.build_frozen_stim_plan("abc1234", sessions_count=12)
        self.assertEqual(sp["protocol"], sg.STIM_PROTOCOL)
        self.assertEqual(len(sp["sessions"]), 12)
        self.assertEqual({s["wall_sign"] for s in sp["sessions"]}, {-1, 1})
        self.assertEqual({tuple(s["pair_order"]) for s in sp["sessions"]},
                         {("no_stim", "with_stim"), ("with_stim", "no_stim")})

    def test_parse_m90_log_and_monotonic_guard(self):
        lines = [
            "[info] PP_M90 T run1 t0 sprint_brake start 10.000000",
            "[info] PP_M90 F run1 t0 1 10.000000 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0 0 0",
            "[info] PP_M90 F run1 t0 2 10.016667 1 0 0 50 0 0 0 0 1 0 1 0 0 0 0 0 0",
            "[info] PP_M90 E run1 t0 jump 10.016667 1 0 0 50 0 297.95",
            "[info] PP_M90 T run1 t0 sprint_brake end 10.033333",
        ]
        parsed = lgr.parse_m90_log(lines)
        rec = parsed[("run1", "t0")]
        self.assertEqual(rec["skill"], "sprint_brake")
        self.assertEqual(len(rec["frames"]), 2)
        self.assertEqual(len(rec["events"]), 1)
        self.assertEqual(rec["events"][0].kind, "jump")

        # Reversed timestamp must fail closed
        bad = [
            "PP_M90 F run1 t0 1 10.016667 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0 0 0",
            "PP_M90 F run1 t0 2 10.000000 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0 0 0",
        ]
        with self.assertRaises(ValueError):
            lgr.parse_m90_log(bad)

    def test_squirrel_probe_commands_compact(self):
        cmds = lgr.make_squirrel_probe_commands("dryrun_s00")
        self.assertGreaterEqual(len(cmds), 5)
        for c in cmds:
            self.assertTrue(c.startswith("script "))
            # Keep every line safely below Source/Northstar 512-byte console buffer limits
            self.assertLess(len(c), 500)

    def test_causal_open_loop_all_10_maneuvers_on_preflight_world(self):
        geo = pp.build_preflight_world()
        geo.layers["calibrated"] = None
        arena = Arena(geo, lgr.DEFAULT_CANDIDATE_CONFIG)
        wall_plane = {"normal": (-1.0, 0.0, 0.0), "offset": 100.0, "half_width": 16.0, "tol": 0.35}

        # Build synthetic ground-truth trials for all 9 slots (10 skills) on preflight world
        trials = {}

        # 1. sprint_brake (yaw=90 -> +Y along wall-free lane at x=0)
        sb_steps = [{"direction": (0.0, 0.0), "view_yaw": 90.0}] * 3
        sb_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 36
        sb_steps += [{"direction": (0.0, 0.0), "view_yaw": 90.0}] * 24
        f, e = _sim_to_m90_frames(arena, sb_steps, start_pos=(0.0, 0.0, 0.0), start_yaw=90.0)
        trials["sprint_brake"] = {"frames": f, "events": e}

        # 2. freefall
        ff_steps = [{"direction": (0.0, 0.0), "view_yaw": 90.0}] * 55
        f, e = _sim_to_m90_frames(arena, ff_steps, start_pos=(0.0, 0.0, 180.0), start_yaw=90.0)
        trials["freefall"] = {"frames": f, "events": e}

        # 3. jump
        j_steps = [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 15
        j_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0, "jump": True}] * 3
        j_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 65
        f, e = _sim_to_m90_frames(arena, j_steps, start_pos=(0.0, 0.0, 0.0), start_yaw=90.0)
        trials["jump"] = {"frames": f, "events": e}

        # 4. double_jump
        dj_steps = [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 15
        dj_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0, "jump": True}] * 3
        dj_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 22
        dj_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0, "jump": True}] * 3
        dj_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 75
        f, e = _sim_to_m90_frames(arena, dj_steps, start_pos=(0.0, 0.0, 0.0), start_yaw=90.0)
        trials["double_jump"] = {"frames": f, "events": e}

        # 5. air_turn (left lurch -> -X away from x=100 wall)
        at_steps = [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 15
        at_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0, "jump": True}] * 3
        at_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 10
        at_steps += [{"direction": (0.0, -1.0), "view_yaw": 90.0}] * 24
        at_steps += [{"direction": (0.0, 0.0), "view_yaw": 90.0}] * 35
        f, e = _sim_to_m90_frames(arena, at_steps, start_pos=(0.0, 0.0, 0.0), start_yaw=90.0)
        trials["air_turn"] = {"frames": f, "events": e}

        # 6. slide
        sl_steps = [{"direction": (1.0, 0.0), "view_yaw": 90.0}] * 16
        sl_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0, "crouch": True}] * 45
        sl_steps += [{"direction": (1.0, 0.0), "view_yaw": 90.0, "crouch": False}] * 8
        f, e = _sim_to_m90_frames(arena, sl_steps, start_pos=(0.0, 0.0, 0.0), start_yaw=90.0)
        trials["slide"] = {"frames": f, "events": e}

        # 7. wall_run (+Y along x=100 wall)
        wr_steps = [{"direction": (1.0, 0.0), "view_yaw": 64.0, "view_pitch": 0.0, "wall_side": (1.0, 0.0, 0.0)}] * 40
        f, e = _sim_to_m90_frames(arena, wr_steps, start_pos=(66.81, 0.0, 12.0), start_vel=(217.54, 142.47, 272.86), start_yaw=64.0)
        trials["wall_run"] = {"frames": f, "events": e}

        # 8. wall_kick (+Y along x=100 wall with passive_wall_yaw matching TF2 wall camera, then kick)
        arena.reset((66.81, 0.0, 12.0))
        arena.vel[:] = (217.54, 142.47, 272.86)
        wk_steps = []
        last_y = 64.0
        for s_i in range(81):
            vy = float(arena.passive_wall_yaw(64.0)) if arena.wall_normal is not None else last_y
            last_y = vy
            jmp = (18 <= s_i < 21)
            arena.step(direction=(1.0, 0.0), sprint=True, jump=jmp, view_yaw=vy, view_pitch=0.0, wall_side=(1.0, 0.0, 0.0))
            wk_steps.append({"direction": (1.0, 0.0), "view_yaw": vy, "view_pitch": 0.0, "wall_side": (1.0, 0.0, 0.0), "jump": jmp})
        f, e = _sim_to_m90_frames(arena, wk_steps, start_pos=(66.81, 0.0, 12.0), start_vel=(217.54, 142.47, 272.86), start_yaw=64.0)
        trials["wall_kick"] = {"frames": f, "events": e}

        # 9. collision (oblique 50 deg into x=100 wall)
        col_steps = [{"direction": (0.0, 0.0), "view_yaw": 50.0}] * 2
        col_steps += [{"direction": (1.0, 0.0), "view_yaw": 50.0}] * 55
        f, e = _sim_to_m90_frames(arena, col_steps, start_pos=(-10.0, 0.0, 0.0), start_yaw=50.0)
        trials["collision"] = {"frames": f, "events": e}

        # Replay all 10 maneuvers through slice_and_replay_maneuver & extract symmetrically
        real_traces, sim_traces = {}, {}
        for skill in motion_gate.REQUIRED:
            slot = "sprint_brake" if skill in ("sprint", "brake") else skill
            r_s, s_s = lgr.slice_and_replay_maneuver(
                arena, skill, trials[slot]["frames"], trials[slot]["events"], wall_plane=wall_plane,
            )
            real_traces[skill] = r_s
            sim_traces[skill] = s_s

        row, audit = gx.build_session_row("m90_s01", "src_self_test", "abc1234", real_traces, sim_traces)
        self.assertTrue(audit["all_directions_ok"], f"direction failures: {audit['direction_failures']}")
        for skill, info in audit["per_skill"].items():
            self.assertTrue(info["event_match"], f"{skill} event mismatch")
            self.assertGreaterEqual(info["score"], 0.95, f"{skill} self-consistency score {info['score']}")

    def test_brake_causal_linear_interp_and_straddle_guard(self):
        geo = pp.build_preflight_world()
        geo.layers["calibrated"] = None
        arena = Arena(geo, lgr.DEFAULT_CANDIDATE_CONFIG)

        def _make_brake_log(t_mid, v_mid, t_stop, y_stop):
            # Constant-speed cruise frame along wall-free +Y lane (x=0, yaw=90), then axis drop at v0=249.36
            frames = [
                lgr.M90Frame(seq=1, t=10.000, pos=(0.0, 0.0, 0.0), vel=(0.0, 260.0, 0.0),
                             yaw=90.0, pitch=0.0, fwd=1.0, right=0.0, grounded=True, wall_running=False,
                             crouched=False, sliding_flag=0, stim_active=False, held_jump=False, held_duck=False),
                lgr.M90Frame(seq=2, t=10.0561 + t_mid, pos=(0.0, 14.586 + y_stop * 0.99, 0.0), vel=(0.0, v_mid, 0.0),
                             yaw=90.0, pitch=0.0, fwd=0.0, right=0.0, grounded=True, wall_running=False,
                             crouched=False, sliding_flag=0, stim_active=False, held_jump=False, held_duck=False),
                lgr.M90Frame(seq=3, t=10.0561 + t_stop, pos=(0.0, 14.586 + y_stop, 0.0), vel=(0.0, 0.0, 0.0),
                             yaw=90.0, pitch=0.0, fwd=0.0, right=0.0, grounded=True, wall_running=False,
                             crouched=False, sliding_flag=0, stim_active=False, held_jump=False, held_duck=False),
                lgr.M90Frame(seq=4, t=10.0561 + t_stop + 0.11, pos=(0.0, 14.586 + y_stop, 0.0), vel=(0.0, 0.0, 0.0),
                             yaw=90.0, pitch=0.0, fwd=0.0, right=0.0, grounded=True, wall_running=False,
                             crouched=False, sliding_flag=0, stim_active=False, held_jump=False, held_duck=False),
            ]
            events = [
                lgr.M90Event(kind="axis", t=10.0667, pos=(0.0, 14.586, 0.0), vel=(0.0, 249.362, 0.0), fwd=0.0, right=0.0),
            ]
            return frames, events

        # Case 1 (dryrun_v2_s03_t0 boundary): moving at t=0.16057 s (v=8.69 HU/s), zero at 0.27722 s.
        # Linear interpolation must NOT snap 0.16057 forward to 0.16667 zero-speed tick.
        f1, e1 = _make_brake_log(t_mid=0.16057, v_mid=8.69, t_stop=0.27722, y_stop=19.863)
        r1, s1 = lgr.slice_and_replay_maneuver(arena, "brake", f1, e1)
        c1 = gx.pair_with_direction_check(gx.extract_brake(r1), gx.extract_brake(s1))
        self.assertGreaterEqual(c1["score"], 0.99, f"Case 1 regressed: {c1}")

        # Case 2 (straddle boundary): stopped at t=0.1613 s while sim stops at 0.16667 s.
        # Straddle guard must rescue sim instead of jumping +110 ms to next 10 Hz frame.
        f2, e2 = _make_brake_log(t_mid=0.0613, v_mid=124.6, t_stop=0.1613, y_stop=19.863)
        r2, s2 = lgr.slice_and_replay_maneuver(arena, "brake", f2, e2)
        c2 = gx.pair_with_direction_check(gx.extract_brake(r2), gx.extract_brake(s2))
        self.assertGreaterEqual(c2["score"], 0.95, f"Case 2 straddle regressed: {c2}")


if __name__ == "__main__":
    unittest.main()
