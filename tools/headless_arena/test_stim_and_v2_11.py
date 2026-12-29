"""Unit tests for stim_gate11.py (Stim combo paired gate) and v2_adapter11.py (motion v2 -> TraceSample)."""
import json
from pathlib import Path
import sys
import unittest

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for p in (str(_HERE), str(_REPO)):
    if p not in sys.path:
        sys.path.insert(0, p)

from motion import Arena
from test_geometry import world
import gate_extract11 as gx
import stim_gate11 as sg
import v2_adapter11 as v2a


class StimGateTests(unittest.TestCase):
    def test_arena_paired_stim_vs_nostim_rejump_matches_report113_12hu_deduction(self):
        e = Arena(world(), mode="off")
        results = {}
        for stimulated in (False, True):
            # Reproduce Report 113 / test_events10.py post-kick landing -> crouched rejump sequence
            e.reset([0, 0, 0.01], crouch=True)
            e.vel[:] = [0.0, 489.41, 0.0]
            e.after_kick = True
            e.land_slide = True
            e.air_age = 1.0
            dt = 1.0 / float(e.cfg["hz"])
            samples = [
                gx.TraceSample(0.0, tuple(e.feet), tuple(e.vel), grounded=False, crouched=True, sliding=False, events=("kick",))
            ]
            # Step 1: landing coast (with or without Stim)
            e.step(crouch=True, tactical=stimulated)
            samples.append(
                gx.TraceSample(dt, tuple(e.feet), tuple(e.vel), grounded=True, crouched=True, sliding=bool(e.in_slide), events=tuple(e.events))
            )
            # Step 2: crouched re-jump
            e.step(crouch=True, jump=True)
            samples.append(
                gx.TraceSample(2 * dt, tuple(e.feet), tuple(e.vel), grounded=False, crouched=True, sliding=False, events=tuple(e.events))
            )
            # Step 3: next airborne frame
            e.step(crouch=True)
            samples.append(
                gx.TraceSample(3 * dt, tuple(e.feet), tuple(e.vel), grounded=False, crouched=True, sliding=False, events=tuple(e.events))
            )
            results[stimulated] = sg.extract_stim_rejump_combo(samples, with_stim=stimulated)

        # Both branches preserve Report 113's exact 12.00 HU/s kick_coast rejump deduction!
        self.assertAlmostEqual(results[False].rejump_to_air_loss, 12.0, places=4)
        self.assertAlmostEqual(results[True].rejump_to_air_loss, 12.0, places=4)
        self.assertFalse(results[False].exceeded_safety_cap)
        self.assertFalse(results[True].exceeded_safety_cap)

        paired = sg.evaluate_paired_stim_session(results[False], results[False], results[True], results[True])
        self.assertTrue(paired["joint_pass"])
        self.assertEqual(paired["no_stim"]["worst_similarity"], 1.0)
        self.assertEqual(paired["with_stim"]["worst_similarity"], 1.0)

    def test_safety_cap_exceeded_blocks_stim_pass(self):
        over_cap = [
            gx.TraceSample(0.0, (0, 0, 60), (0, 617.92, 0), False, events=("kick",)),
            gx.TraceSample(0.05, (0, 30, 0), (0, 610.0, 0), True),
            gx.TraceSample(0.10, (0, 60, 12), (0, 598.0, 200), False, events=("jump",)),
            gx.TraceSample(0.15, (0, 90, 20), (0, 598.0, 160), False),
        ]
        m = sg.extract_stim_rejump_combo(over_cap, with_stim=True)
        self.assertTrue(m.exceeded_safety_cap)
        sc = sg.score_stim_branch(m, m)
        self.assertFalse(sc["passed"])
        self.assertEqual(sc["reason"], "real_exceeded_safety_cap")


class V2AdapterTests(unittest.TestCase):
    def _v2_row(self, seq, t, pos, vel, grounded, *, events=(), crouch_down=None,
                jump_down=None, sliding=None, wall_running=False, channels=None):
        return json.dumps({
            "version": 2,
            "run_id": "demo_r1",
            "session": "s0",
            "source": "server",
            "map": "mp_angel_city",
            "seq": seq,
            "time_s": t,
            "position": list(pos),
            "velocity": list(vel),
            "grounded": grounded,
            "wall_running": wall_running,
            "forward": 1,
            "right": 0,
            "yaw_deg": 0.0,
            "pitch_deg": 0.0,
            "jump_down": jump_down,
            "crouch_down": crouch_down,
            "crouched": bool(crouch_down) if crouch_down is not None else False,
            "sliding": sliding,
            "channels": ["jump", "double_jump", "land"] if channels is None else list(channels),
            "events": list(events),
        })

    def test_valid_v2_jump_trace_converts_and_extracts_through_gate_extract11(self):
        lines = [
            self._v2_row(0, 1.00, (0, 0, 0), (0, 0, 0), True),
            self._v2_row(1, 1.05, (0, 0, 13), (0, 0, 260), False, events=[{"id": 0, "kind": "jump", "time_s": 1.01}]),
            self._v2_row(2, 1.15, (0, 0, 35), (0, 0, 185), False),
            self._v2_row(3, 1.25, (0, 0, 48), (0, 0, 110), False),
            self._v2_row(4, 1.35, (0, 0, 45), (0, 0, -40), False),
            self._v2_row(5, 1.45, (0, 0, 0), (0, 0, 0), True, events=[{"id": 1, "kind": "land", "time_s": 1.44}]),
        ]
        samples, meta = v2a.v2_lines_to_trace(lines, max_gap_s=0.125)
        self.assertEqual(meta["samples"], 6)
        self.assertEqual(samples[1].events, ("jump",))
        ext = gx.extract_jump(samples)
        self.assertGreater(ext.record["apex"], 40.0)
        self.assertEqual(ext.record["events"], ["jump"])

    def test_v2_adapter_rejects_large_gap_and_never_fakes_sliding_from_crouch_down(self):
        # Gap of 0.20s > 0.125s must fail closed
        gapped = [
            self._v2_row(0, 1.00, (0, 0, 0), (260, 0, 0), True, crouch_down=True, sliding=None),
            self._v2_row(1, 1.20, (52, 0, 0), (260, 0, 0), True, crouch_down=True, sliding=None),
        ]
        with self.assertRaises(ValueError):
            v2a.v2_lines_to_trace(gapped, max_gap_s=0.125)

        # Even with crouch_down=True and sliding=None, TraceSample.sliding MUST stay False!
        tight = [
            self._v2_row(0, 1.00, (0, 0, 0), (260, 0, 0), True, crouch_down=True, sliding=None),
            self._v2_row(1, 1.05, (13, 0, 0), (260, 0, 0), True, crouch_down=True, sliding=None),
        ]
        samples, _ = v2a.v2_lines_to_trace(tight, max_gap_s=0.125)
        self.assertFalse(samples[0].sliding)
        self.assertFalse(samples[1].sliding)

    def test_reversed_callbacks_wall_land_reclassification_and_missing_buttons(self):
        # 1. Reversed callback timestamp (event time_s earlier than prev row time_s) fails closed.
        reversed_cb = [
            self._v2_row(0, 1.00, (0, 0, 0), (260, 0, 0), True),
            self._v2_row(1, 1.05, (13, 0, 12), (260, 0, 260), False,
                         events=[{"id": 0, "kind": "jump", "time_s": 0.99}]),
        ]
        with self.assertRaises(ValueError):
            v2a.v2_lines_to_trace(reversed_cb, max_gap_s=0.125)

        # 2. Northstar wall contact sets wall_running=True + grounded=True + land event:
        #    MUST be reclassified as 'wall_touch' (NEVER 'ground') and rejected by extract_jump!
        wall_land = [
            self._v2_row(0, 1.00, (0, 0, 0), (200, 140, 0), True),
            self._v2_row(1, 1.05, (10, 7, 14), (200, 140, 260), False,
                         events=[{"id": 0, "kind": "jump", "time_s": 1.01}]),
            self._v2_row(2, 1.10, (17, 14, 24), (0, 155, 200), True, wall_running=True,
                         events=[{"id": 1, "kind": "land", "time_s": 1.09}]),
        ]
        samples, meta = v2a.v2_lines_to_trace(wall_land, max_gap_s=0.125, wall_normal_hint=(-1, 0, 0))
        self.assertEqual(meta["wall_touch_reclassified"], 1)
        self.assertEqual(samples[2].events, ("wall_touch",))
        self.assertFalse(gx._is_floor_grounded(samples[2]))
        with self.assertRaisesRegex(ValueError, "wall_touch"):
            gx.extract_jump(samples)

        # Ambiguous null wall_running while grounded=True fails closed.
        ambig = [
            self._v2_row(0, 1.00, (0, 0, 0), (260, 0, 0), True, wall_running=None),
            self._v2_row(1, 1.05, (13, 0, 0), (260, 0, 0), True, wall_running=None),
        ]
        with self.assertRaisesRegex(ValueError, "wall_running is null"):
            v2a.v2_lines_to_trace(ambig, max_gap_s=0.125)

        # 3. Missing button channels / states reported in metadata and fail closed when required.
        missing_btn = [
            self._v2_row(0, 1.00, (0, 0, 0), (0, 0, 0), True, jump_down=None, crouch_down=None),
            self._v2_row(1, 1.05, (13, 0, 0), (260, 0, 0), True, jump_down=None, crouch_down=None),
        ]
        _, meta_mb = v2a.v2_lines_to_trace(missing_btn, max_gap_s=0.125)
        self.assertEqual(meta_mb["missing_button_fields"]["jump_down_null"], 2)
        self.assertFalse(meta_mb["missing_button_fields"]["has_jump_press_channel"])
        with self.assertRaisesRegex(ValueError, "missing button timing"):
            v2a.v2_lines_to_trace(missing_btn, max_gap_s=0.125, require_button_channels=True)

        # 4. Stim combo ignores intermediate wall_touch (grounded=True + wall_normal) and only
        #    accepts genuine floor landing!
        kick_wall_only = [
            gx.TraceSample(0.00, (0, 0, 60), (0, 489, 0), False, events=("kick",)),
            gx.TraceSample(0.05, (17, 24, 55), (0, 480, 0), True, wall_normal=(-1, 0, 0), events=("wall_touch",)),
            gx.TraceSample(0.10, (17, 48, 50), (0, 470, 200), False, events=("jump",)),
            gx.TraceSample(0.15, (17, 72, 60), (0, 460, 160), False),
        ]
        with self.assertRaisesRegex(ValueError, "landing contact not observed"):
            sg.extract_stim_rejump_combo(kick_wall_only, with_stim=True)

    def test_v2_wall_end_plus_jump_maps_to_kick_while_plain_wall_end_does_not(self):
        ch = ["jump", "double_jump", "land", "wall_start", "wall_end"]
        # Explicit wall_end + jump while leaving wall -> 'kick' -> extracts via extract_wall_kick
        kick_lines = [
            self._v2_row(0, 1.00, (84, 0, 60), (0, 300, 10), False, wall_running=True, channels=ch),
            self._v2_row(1, 1.05, (84, 15, 60), (0, 310, 5), False, wall_running=True, channels=ch),
            self._v2_row(2, 1.10, (74, 31, 71), (-205, 310, 200), False, wall_running=False, channels=ch,
                         events=[{"id": 0, "kind": "wall_end", "time_s": 1.08},
                                 {"id": 1, "kind": "jump", "time_s": 1.08}]),
            self._v2_row(3, 1.15, (64, 46, 80), (-205, 310, 170), False, wall_running=False, channels=ch),
            self._v2_row(4, 1.25, (43, 77, 0), (-205, 310, 0), True, wall_running=False, channels=ch,
                         events=[{"id": 2, "kind": "land", "time_s": 1.24}]),
        ]
        samples, meta = v2a.v2_lines_to_trace(kick_lines, max_gap_s=0.125, wall_normal_hint=(-1, 0, 0))
        self.assertEqual(meta["wall_kick_detected"], 1)
        self.assertEqual(samples[2].events, ("kick",))
        self.assertEqual(len(meta["event_times_rel"]), 3)
        self.assertAlmostEqual(meta["event_times_rel"][0]["t_rel"], 0.08, places=6)
        ext = gx.extract_wall_kick(samples)
        self.assertEqual(ext.record["events"], ["wall", "kick"])
        self.assertAlmostEqual(ext.record["outward_speed"], 205.0, places=3)

        # Plain wall_end without jump callback -> NO 'kick' fabricated
        drop_lines = [
            self._v2_row(0, 1.00, (84, 0, 60), (0, 300, 10), False, wall_running=True, channels=ch),
            self._v2_row(1, 1.05, (74, 15, 58), (-70, 300, -10), False, wall_running=False, channels=ch,
                         events=[{"id": 0, "kind": "wall_end", "time_s": 1.04}]),
        ]
        d_samples, d_meta = v2a.v2_lines_to_trace(drop_lines, max_gap_s=0.125, wall_normal_hint=(-1, 0, 0))
        self.assertEqual(d_meta["wall_kick_detected"], 0)
        self.assertNotIn("kick", d_samples[1].events)

    def test_surveyed_contact_plane_extracts_oblique_collision_and_separates_tangents(self):
        import math
        ang = math.radians(25.0)
        vx, vy = 260.0 * math.cos(ang), 260.0 * math.sin(ang)
        # 20 Hz polling approaching x=100 wall (half_width=16 -> contact at x=84.0)
        # Start at x=60.436 -> 23.564 HU to wall -> exact contact at dt = 0.1000 s (midway into 2nd 50ms interval? exact at 0.10s)
        # Choose x0=67.505 -> d0=16.495 HU -> hits wall at t=0.0700 s (20 ms into interval [0.05, 0.10])
        x0 = 84.0 - vx * 0.07
        x1 = x0 + vx * 0.05
        y1 = vy * 0.05
        # At t=0.10s, pilot has pushed along wall for 30ms so observed vy accelerated to 117.13 HU/s
        lines = [
            self._v2_row(0, 1.00, (x0, 0.0, 0.0), (vx, vy, 0.0), True),
            self._v2_row(1, 1.05, (x1, y1, 0.0), (vx, vy, 0.0), True),
            self._v2_row(2, 1.10, (84.0, y1 + 3.4, 0.0), (0.0, 117.13, 0.0), True),
            self._v2_row(3, 1.15, (84.0, y1 + 9.2, 0.0), (0.0, 117.13, 0.0), True),
        ]
        # Default contact_plane=None MUST fail closed (never guess impacts!)
        raw_samples, raw_meta = v2a.v2_lines_to_trace(lines, max_gap_s=0.125)
        self.assertIsNone(raw_meta["collision_diagnostic"])
        with self.assertRaisesRegex(ValueError, "collision impact event not observed"):
            gx.extract_collision(raw_samples)

        # With explicit surveyed contact_plane -> exact 0.0700 s contact + separated 109.88 vs 117.13 HU/s!
        plane = {"normal": (-1.0, 0.0, 0.0), "offset": -100.0, "half_width": 16.0}
        samples, meta = v2a.v2_lines_to_trace(lines, max_gap_s=0.125, contact_plane=plane)
        diag = meta["collision_diagnostic"]
        self.assertIsNotNone(diag)
        self.assertAlmostEqual(diag["contact_time_rel_s"], 0.07, places=4)
        self.assertAlmostEqual(diag["first_contact_tangent_hu_s"], 109.8807, places=2)
        self.assertAlmostEqual(diag["post_sample_tangent_hu_s"], 117.13, places=2)

        ext = gx.extract_collision(samples)
        self.assertEqual(ext.record["events"], ["impact"])
        self.assertAlmostEqual(ext.record["contact_time"], 0.07, places=4)
        self.assertAlmostEqual(ext.record["tangential_speed"], 109.8807, places=2)

        # Invalid contact_plane rejected fail-closed
        with self.assertRaises(ValueError):
            v2a.v2_lines_to_trace(lines, contact_plane={"normal": (0, 0, 0), "offset": -100.0})

    def test_stim_suite_lower95_dedup_and_paired_v2_jsonl_cli(self):
        import tempfile

        good_no = sg.StimComboMetrics(False, 489.0, 489.0, 479.0, 467.0, 10.0, 12.0, 489.0, 0.05, False, ("kick", "ground", "jump"))
        bad_no = sg.StimComboMetrics(False, 489.0, 489.0, 350.0, 338.0, 139.0, 12.0, 489.0, 0.05, False, ("kick", "ground", "jump"))
        good_st = sg.StimComboMetrics(True, 489.0, 489.0, 484.0, 472.0, 5.0, 12.0, 489.0, 0.05, False, ("kick", "ground", "jump", "stim"))

        # 44/46 blocked; 45/46 eligible_for_review (exact lower95 >= 0.90)
        s44 = [
            {"session": f"st_{i:02d}", "source_id": f"src_{i:02d}",
             "no_stim_real": good_no, "no_stim_sim": good_no if i < 44 else bad_no,
             "with_stim_real": good_st, "with_stim_sim": good_st}
            for i in range(46)
        ]
        res44 = sg.evaluate_stim_suite(s44, required_sessions=46)
        self.assertEqual(res44["status"], "blocked")
        self.assertLess(res44["joint_lower95"], 0.90)

        s45 = list(s44)
        s45[44] = dict(s45[44], no_stim_sim=good_no)
        res45 = sg.evaluate_stim_suite(s45, required_sessions=46, excluded_sources=("report_113_dev",))
        self.assertEqual(res45["status"], "eligible_for_review")
        self.assertGreaterEqual(res45["joint_lower95"], 0.90)

        # Duplicate source_id or excluded dev source rejected fail-closed
        dup = list(s45[:2])
        dup[1] = dict(dup[1], source_id=dup[0]["source_id"])
        with self.assertRaises(ValueError):
            sg.evaluate_stim_suite(dup)
        with self.assertRaises(ValueError):
            sg.evaluate_stim_suite([dict(s45[0], source_id="report_113_dev")], excluded_sources=("report_113_dev",))

        # End-to-end MOTION_V2 JSONL files -> stim_gate11.evaluate_paired_v2_files + CLI exit 0
        ch = ["jump", "double_jump", "land", "wall_start", "wall_end"]
        v2_combo = [
            self._v2_row(0, 1.00, (84, 0, 60), (0, 489, 10), False, wall_running=True, channels=ch),
            self._v2_row(1, 1.05, (74, 24, 65), (0, 489, 180), False, wall_running=False, channels=ch,
                         events=[{"id": 0, "kind": "wall_end", "time_s": 1.02},
                                 {"id": 1, "kind": "jump", "time_s": 1.02}]),
            self._v2_row(2, 1.15, (60, 73, 0), (0, 479, 0), True, wall_running=False, channels=ch,
                         events=[{"id": 2, "kind": "land", "time_s": 1.14}]),
            self._v2_row(3, 1.20, (55, 97, 15), (0, 467, 250), False, wall_running=False, channels=ch,
                         events=[{"id": 3, "kind": "jump", "time_s": 1.19}]),
            self._v2_row(4, 1.25, (50, 120, 25), (0, 467, 220), False, wall_running=False, channels=ch),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            paths = []
            for name in ("nr.jsonl", "ns.jsonl", "wr.jsonl", "ws.jsonl"):
                fp = p / name
                fp.write_text("\n".join(v2_combo) + "\n", encoding="utf-8")
                paths.append(fp)
            paired = sg.evaluate_paired_v2_files(*paths)
            self.assertTrue(paired["joint_pass"])
            rc = sg.main([
                "--no-stim-real", str(paths[0]),
                "--no-stim-sim", str(paths[1]),
                "--with-stim-real", str(paths[2]),
                "--with-stim-sim", str(paths[3]),
            ])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
