"""Unit tests for substep11 candidate air-steering and wallrun kinematics."""
import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from geometry import Geometry, Grid
from motion import Arena, CONFIG, load
import substep11
from test_geometry import world

CANDIDATE = CONFIG.with_name("config_candidate_substep11.json")


def _tall_wall_world():
    g = Geometry.__new__(Geometry)
    g.tri = np.array([
        [[-500, -500, 0], [500, -500, 0], [0, 500, 0]],
        [[100, -200, 0], [100, 400, 0], [100, 400, 400]],
        [[100, -200, 0], [100, 400, 400], [100, -200, 400]],
    ], float)
    g.grid = Grid(g.tri)
    g.source_ids = np.arange(3)
    g.layers = {"off": None}
    return g


def _native_144_air(v0, duration, cfg, schedule):
    """Reference native 144 Hz post-step air-steering loop."""
    dt = 1.0 / 144.0
    n = int(round(duration * 144))
    s5 = cfg["series"]
    v = np.asarray(v0, dtype=float).copy()
    pos = np.zeros(2, dtype=float)
    for k in range(n):
        direction, yaw = schedule.sample(k * dt)
        wish = np.asarray(substep11.world_axis(yaw, direction[0], direction[1]), dtype=float)
        push = min(max(0.0, s5["projection"] - float(v @ wish)), s5["air_accel"] * dt) if wish.any() else 0.0
        v = v + push * wish
        pos += v * dt
    return pos, v


def _native_144_wall(v_tan0, vz0, target, duration, cfg, level=None):
    """Reference native 144 Hz post-step wallrun loop."""
    dt = 1.0 / 144.0
    n = int(round(duration * 144))
    vt = float(v_tan0)
    vz = float(vz0)
    x = 0.0
    z = 0.0
    decay = cfg["wall_decay"] if target else cfg["wall_idle_decay"]
    sink = level["sink"] if level else cfg["wall_down_speed"]
    rc = level["rise_cutoff"] if level else None
    rd = level["rise_decay"] if level else None
    for _ in range(n):
        vt = target + (vt - target) * math.exp(-decay * dt)
        vz = substep11.wall_vertical_exact_step(vz, dt, cfg["wall_vertical_decay"], sink, rc, rd)
        x += vt * dt
        z += vz * dt
    return x, z, vt, vz


class SubstepConfigTests(unittest.TestCase):
    def test_candidate_config_preserves_verified_constants(self):
        base = load(CONFIG)
        cand = load(CANDIDATE)
        for key in (
            "gravity", "walk", "sprint", "crouch", "jump",
            "wall_speed", "wall_decay", "wall_idle_decay",
            "wall_vertical_decay", "wall_down_speed", "wall_limit",
            "kick_up", "kick_out", "kick_along", "kick_inward",
            "level_wall", "wall_down_curve", "wall_pitch",
            "series", "start_accel", "start_hz", "brake_decel", "brake_hz",
        ):
            self.assertEqual(cand[key], base[key], f"verified constant changed: {key}")
        self.assertEqual(cand["air_substep"]["rate"], 144)
        self.assertEqual(cand["air_substep"]["yaw_mode"], "hold")
        self.assertTrue(cand["air_substep"]["standing_lurch"])
        self.assertEqual(cand["wall_substep"]["rate"], 144)
        self.assertTrue(cand["wall_substep"]["midstep_entry"])
        self.assertEqual(cand["wall_substep"]["idle_vertical"], "gravity")

    def test_invalid_substep_configs_rejected(self):
        base = json.loads(CANDIDATE.read_bytes())
        bad_cases = [
            ("air_substep", {"rate": 0, "input_delay": 0.0, "yaw_mode": "linear"}),
            ("air_substep", {"rate": 144, "input_delay": -0.01, "yaw_mode": "linear"}),
            ("air_substep", {"rate": 144, "input_delay": True, "yaw_mode": "linear"}),
            ("air_substep", {"rate": 144, "input_delay": 0.0, "yaw_mode": "spline"}),
            ("air_substep", {"rate": 144, "input_delay": 0.0, "standing_lurch": 1}),
            ("air_substep", {"rate": 144, "delay_bounds": [0.056, 0.014]}),
            ("wall_substep", {"rate": -144, "midstep_entry": True}),
            ("wall_substep", {"rate": 144, "midstep_entry": 1}),
            ("wall_substep", {"rate": 144, "idle_vertical": "freeze"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for section, value in bad_cases:
                cfg = json.loads(json.dumps(base))
                cfg[section] = value
                path = Path(tmp) / "bad.json"
                path.write_text(json.dumps(cfg), encoding="utf-8")
                with self.subTest(section=section, value=value), self.assertRaises(ValueError):
                    load(path)


class CausalInputScheduleTests(unittest.TestCase):
    def test_strict_causality_no_future_leak(self):
        # 1. Adjacent right-endpoint regression (Codex PR #2 review counterexample):
        #    at t=0.07 with delay=0.04 (t_eff=0.03), sample at t=0.10 lies in the future!
        def sample_edge(yaw, mode):
            rows = [(0.0, (1, 0), 0.0), (0.1, (1, 0), yaw)]
            return substep11.CausalInputSchedule(rows, delay=0.04, yaw_mode=mode).sample(0.07)[1]

        self.assertEqual(sample_edge(90.0, "hold"), sample_edge(-90.0, "hold"))
        self.assertEqual(sample_edge(90.0, "hold"), 0.0)
        self.assertEqual(sample_edge(90.0, "linear"), sample_edge(-90.0, "linear"))
        self.assertEqual(sample_edge(90.0, "linear"), 0.0)

        # 2. Zero-delay observation stream never leaks adjacent future endpoint.
        s0a = substep11.CausalInputSchedule([(0.0, (1, 0), 0.0), (0.1, (1, 0), 90.0)], delay=0.0, yaw_mode="linear")
        s0b = substep11.CausalInputSchedule([(0.0, (1, 0), 0.0), (0.1, (1, 0), -90.0)], delay=0.0, yaw_mode="linear")
        for t in (0.0, 0.02, 0.05, 0.099999):
            self.assertEqual(s0a.sample(t), s0b.sample(t))
            self.assertEqual(s0a.sample(t)[1], 0.0)

        # 3. Hold mode is strictly effective-time causal (<= t - delay) even if a sample
        #    has arrived between t_eff and t.
        sh1 = substep11.CausalInputSchedule([(0.0, (1, 0), 0.0), (0.05, (1, 0), 90.0)], delay=0.04, yaw_mode="hold")
        sh2 = substep11.CausalInputSchedule([(0.0, (1, 0), 0.0), (0.05, (1, 0), -90.0)], delay=0.04, yaw_mode="hold")
        self.assertEqual(sh1.sample(0.07), sh2.sample(0.07))
        self.assertEqual(sh1.sample(0.07)[1], 0.0)

        # 4. Buffered wall-clock linear mode interpolates ONLY when BOTH endpoints <= t.
        sb = substep11.CausalInputSchedule([(0.0, (1, 0), 0.0), (0.05, (1, 0), 50.0), (0.2, (1, 0), 150.0)],
                                           delay=0.04, yaw_mode="linear")
        # At t=0.07 (t_eff=0.03), both 0.0 and 0.05 are <= 0.07 -> interpolates to 30.0.
        self.assertAlmostEqual(sb.sample(0.07)[1], 30.0, places=9)
        # At t=0.14 (t_eff=0.10), right endpoint 0.2 > 0.14 -> holds 50.0 without peeking!
        self.assertEqual(sb.sample(0.14)[1], 50.0)

    def test_planned_schedule_separated_from_causal_stream(self):
        # PlannedInputSchedule explicitly interpolates pre-given command targets.
        planned = substep11.PlannedInputSchedule(
            [(0.0, (1, 0), 0.0), (0.1, (1, 0), 90.0)], delay=0.04, yaw_mode="linear",
        )
        self.assertAlmostEqual(planned.sample(0.07)[1], 27.0, places=9)
        # Shortest-arc wrapping across +-180 deg.
        wrap = substep11.PlannedInputSchedule(
            [(0.0, (1, 0), 170.0), (0.1, (1, 0), -170.0)], delay=0.0, yaw_mode="linear",
        )
        direction, yaw = wrap.sample(0.05)
        self.assertEqual(direction, (1.0, 0.0))
        self.assertAlmostEqual(math.remainder(yaw - 180.0, 360.0), 0.0, places=9)

    def test_hold_mode_and_pre_delay_state(self):
        sched = substep11.CausalInputSchedule(
            [(0.0, (0, -1), 25.0), (0.1, (0, -1), 90.0)],
            delay=0.035, yaw_mode="hold", pre_direction=(1, 0), pre_yaw=0.0,
        )
        self.assertEqual(sched.sample(0.0), ((1.0, 0.0), 0.0))
        self.assertEqual(sched.sample(0.034), ((1.0, 0.0), 0.0))
        self.assertEqual(sched.sample(0.035), ((0.0, -1.0), 25.0))
        self.assertEqual(sched.sample(0.134), ((0.0, -1.0), 25.0))
        self.assertEqual(sched.sample(0.135), ((0.0, -1.0), 90.0))

    def test_rejects_bad_schedules(self):
        for bad in ([], [(0.1, (1, 0), 0.0), (0.05, (1, 0), 10.0)],
                    [(0.0, (1, float("nan")), 0.0)], [(0.0, (1, 0), float("inf"))]):
            with self.assertRaises(ValueError):
                substep11.CausalInputSchedule(bad)
        with self.assertRaises(ValueError):
            substep11.CausalInputSchedule([(0.0, (1, 0), 0.0)], delay=-0.01)


class AirSteeringSubstepTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load(CANDIDATE)

    def test_60hz_carried_grid_matches_native_144hz_exactly(self):
        # 0.50 s = 30 ticks @ 60 Hz = 72 ticks @ 144 Hz (exact common multiple).
        for label, samples, delay in [
            ("W-ramp d=0", [(0.0, (1, 0), 0.0), (0.5, (1, 0), 120.0)], 0.0),
            ("W-ramp d=35ms", [(0.0, (1, 0), 0.0), (0.5, (1, 0), 120.0)], 0.035),
            ("A-ramp d=20ms", [(0.0, (0, -1), 0.0), (0.5, (0, -1), 75.0)], 0.020),
            ("step-hold d=14ms", [(0.0, (0, -1), 0.0), (0.5, (0, -1), 0.0)], 0.014),
        ]:
            if "hold" in label:
                sched = substep11.CausalInputSchedule(samples, delay=delay, yaw_mode="hold")
            else:
                sched = substep11.PlannedInputSchedule(samples, delay=delay, yaw_mode="linear")
            ref_pos, ref_vel = _native_144_air((260.0, 0.0), 0.5, self.cfg, sched)
            res = substep11.simulate_air_turn((260.0, 0.0), 0.5, self.cfg, sched, rate=144, coarse_hz=60)
            with self.subTest(label=label):
                np.testing.assert_allclose(res["final_pos"], ref_pos, atol=1e-11)
                np.testing.assert_allclose(res["final_vel"], ref_vel, atol=1e-11)
                self.assertTrue(res["turned"])

    def test_60hz_vs_144hz_and_causal_delay_sensitivity(self):
        samples = [(0.0, (1, 0), 0.0), (0.4, (1, 0), 120.0)]
        sched0 = substep11.PlannedInputSchedule(samples, delay=0.0, yaw_mode="linear")
        r60 = substep11.simulate_air_turn((260.0, 0.0), 0.4, self.cfg, sched0, rate=60, coarse_hz=60)
        r144 = substep11.simulate_air_turn((260.0, 0.0), 0.4, self.cfg, sched0, rate=144, coarse_hz=60)
        # On a W continuous ramp, coarse 60 Hz discretization differs measurably from 144 Hz.
        self.assertGreater(abs(r60["lateral_distance"] - r144["lateral_distance"]), 0.05)

        def run_with_delay(d):
            s = substep11.PlannedInputSchedule(samples, delay=d, yaw_mode="linear",
                                               pre_direction=(1, 0), pre_yaw=0.0)
            return substep11.simulate_air_turn((260.0, 0.0), 0.4, self.cfg, s, rate=144, coarse_hz=60)

        env = substep11.delay_envelope(run_with_delay, delay_bounds=(0.014, 0.056), nominal_delay=0.035)
        lat = env["metrics"]["lateral_distance"]
        # Larger delay monotonically reduces lateral distance on a W-ramp.
        self.assertGreater(run_with_delay(0.014)["lateral_distance"],
                           run_with_delay(0.035)["lateral_distance"])
        self.assertGreater(run_with_delay(0.035)["lateral_distance"],
                           run_with_delay(0.056)["lateral_distance"])
        self.assertLess(lat["min"], lat["nominal"])
        self.assertLess(lat["nominal"], lat["max"])
        self.assertGreater(lat["relative_half_span"], 0.10)  # Short ramp exceeds 10% gate!

    def test_arena_air_substep_matches_standalone_and_preserves_double_jump(self):
        # Verify explicit yaw_mode='linear' pre-planned full-step ramp matches PlannedInputSchedule.
        linear_cfg = json.loads(CANDIDATE.read_bytes())
        linear_cfg["air_substep"]["yaw_mode"] = "linear"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "linear.json"
            p.write_text(json.dumps(linear_cfg), encoding="utf-8")
            env = Arena(world(), p, mode="off")
            env.reset([-200, 0, 0])
            env.vel[0] = 260.0
            # Takeoff on tick 0 with view_yaw=0, then 24 airborne ticks (0.40s) ramping 0 -> 120 deg.
            env.step((1, 0), sprint=True, jump=True, view_yaw=0.0)
            x0, y0 = env.feet[0], env.feet[1]
            v0 = env.vel[:2].copy()
            for k in range(1, 25):
                env.step((1, 0), view_yaw=120.0 * k / 24.0)
            sched = substep11.PlannedInputSchedule(
                [(0.0, (1, 0), 0.0), (0.4, (1, 0), 120.0)], delay=0.0, yaw_mode="linear",
            )
            ref = substep11.simulate_air_turn(v0, 0.4, self.cfg, sched, rate=144, coarse_hz=60)
            np.testing.assert_allclose(env.feet[:2] - np.array([x0, y0]), ref["final_pos"], atol=1e-10)
            np.testing.assert_allclose(env.vel[:2], ref["final_vel"], atol=1e-10)

            # Double jump still fires cleanly with air_substep active.
            env.step((1, 0), jump=True, view_yaw=120.0)
            self.assertIn("double", env.events)
            self.assertAlmostEqual(env.vel[2], self.cfg["double_up"] - self.cfg["gravity"] / 60.0)

    def test_standing_side_edge_lurch_with_view_yaw_and_no_retrigger(self):
        # Candidate enables verified air_response.turn_curve lurch on standing W->A/D edge
        # even when view_yaw is provided (including small simultaneous mouse offset ~2.4 deg).
        for yaw_deg, expected_y_sign in [(0.0, 1.0), (2.41, 1.0)]:
            env = Arena(world(), CANDIDATE, mode="off")
            env.reset([-200, 0, 0])
            env.vel[0] = 260.0
            env.step((1, 0), sprint=True, jump=True, view_yaw=0.0)
            for _ in range(5):  # ~90 ms after jump
                env.step((1, 0), view_yaw=0.0)
            # Switch W -> A on a standing side_edge: triggers verified lurch (~158.7, +154.8).
            env.step((0, -1), view_yaw=yaw_deg)
            with self.subTest(yaw_deg=yaw_deg):
                self.assertIn("lurch", env.events)
                self.assertGreater(env.vel[1] * expected_y_sign, 150.0)
                if yaw_deg == 0.0:
                    self.assertAlmostEqual(env.vel[0], 158.7, places=6)
                    self.assertAlmostEqual(env.vel[1], 154.8, places=6)
                v_after = env.vel[:2].copy()
                # Holding A on next step (no new side_edge) must NOT re-trigger lurch.
                env.step((0, -1), view_yaw=yaw_deg)
                self.assertNotIn("lurch", env.events)
                np.testing.assert_allclose(env.vel[:2], v_after, atol=1e-6)

        # Baseline CONFIG (without air_substep) remains bit-for-bit unchanged.
        base = Arena(world(), CONFIG, mode="off")
        base.reset([-200, 0, 0])
        base.vel[0] = 260.0
        base.step((1, 0), sprint=True, jump=True, view_yaw=0.0)
        for _ in range(5):
            base.step((1, 0), view_yaw=0.0)
        base.step((0, -1), view_yaw=0.0)
        self.assertNotIn("lurch", base.events)
        self.assertLess(abs(base.vel[1]), 15.0)

        # Collinear forward (+1) returns None (zero drag).
        self.assertIsNone(substep11.standing_air_lurch(
            np.array([260.0, 0.0]), np.array([1.0, 0.0]), self.cfg, 0.10,
        ))
        # Reverse continuity: 179.999 deg and 180.0 deg agree smoothly (no norm(perp) jump)
        # across both clamped (f > 0.5) and unclamped (f < 0.5) air_age regimes.
        for age in (0.15, 0.302, 0.363, 0.40):
            v179 = substep11.standing_air_lurch(
                np.array([260.0, 0.0]),
                np.array([math.cos(math.radians(179.999)), math.sin(math.radians(179.999))]),
                self.cfg, age,
            )
            v180 = substep11.standing_air_lurch(
                np.array([260.0, 0.0]), np.array([-1.0, 0.0]), self.cfg, age,
            )
            with self.subTest(reverse_age=age):
                self.assertIsNotNone(v179)
                self.assertIsNotNone(v180)
                self.assertLess(float(np.linalg.norm(v179 - v180)), 0.1)
        # Exact 90-deg turn_curve knots: early plateau clamped (|dv|=185.0, |v|=221.7)
        # and late decay unclamped (|v|=260.0).
        v_early = substep11.standing_air_lurch(
            np.array([260.0, 0.0]), np.array([0.0, 1.0]), self.cfg, 0.15,
        )
        self.assertAlmostEqual(v_early[0], 158.7, places=5)
        self.assertAlmostEqual(v_early[1], 154.8, places=5)
        v_late = substep11.standing_air_lurch(
            np.array([260.0, 0.0]), np.array([0.0, 1.0]), self.cfg, 0.302,
        )
        self.assertAlmostEqual(v_late[0], 195.6, delta=0.2)
        self.assertAlmostEqual(v_late[1], 171.5, delta=0.2)
        self.assertAlmostEqual(float(np.linalg.norm(v_late)), 260.0, places=5)
        # Wide pre-rotated same-side (+25/+45 deg, fixed14/wide14) and opposite-side (-30 deg,
        # opposite14) transitions preserve exact A/D mirror symmetry and chord impulse cap <= max_dv.
        max_dv = math.hypot(158.7 - 260.0, 154.8)
        for yaw_deg, age in ((12.5, 0.15), (25.0, 0.316), (45.0, 0.325), (-30.0, 0.270)):
            v_left = substep11.standing_air_lurch(
                np.array([260.0, 0.0]), np.array(substep11.world_axis(yaw_deg, 0, -1)), self.cfg, age,
            )
            v_right = substep11.standing_air_lurch(
                np.array([260.0, 0.0]), np.array(substep11.world_axis(-yaw_deg, 0, 1)), self.cfg, age,
            )
            with self.subTest(yaw_deg=yaw_deg, age=age):
                self.assertIsNotNone(v_left)
                self.assertIsNotNone(v_right)
                self.assertAlmostEqual(v_left[0], v_right[0], places=10)
                self.assertAlmostEqual(v_left[1], -v_right[1], places=10)
                self.assertLessEqual(float(np.linalg.norm(v_left - np.array([260.0, 0.0]))), max_dv + 1e-9)
                self.assertLessEqual(float(np.linalg.norm(v_left)), 260.0 + 1e-9)
        # Fixed14 45-deg sanity: at age=0.325, post-lurch speed stays near ~250 HU/s (not ~200).
        v_f45 = substep11.standing_air_lurch(
            np.array([260.0, 0.0]), np.array(substep11.world_axis(45.0, 0, -1)), self.cfg, 0.325,
        )
        self.assertGreater(float(np.linalg.norm(v_f45)), 245.0)
        # Outside turn_curve window (> 0.436 + 0.5/60) does not trigger standing lurch.
        self.assertIsNone(substep11.standing_air_lurch(
            np.array([260.0, 0.0]), np.array([0.0, 1.0]), self.cfg, 0.60,
        ))


class WallrunSubstepTests(unittest.TestCase):
    def setUp(self):
        self.base_cfg = load(CONFIG)
        self.cand_cfg = load(CANDIDATE)

    def test_rise_cutoff_exact_crossing(self):
        sink = 58.0
        # Choose dt so vz=130 crosses rise_cutoff=120 mid-step.
        t_cross = math.log((130.0 + sink) / (120.0 + sink)) / 5.3
        dt = t_cross + 0.01
        expected = (120.0 + sink) * math.exp(-4.0 * 0.01) - sink
        actual = substep11.wall_vertical_exact_step(130.0, dt, 4.0, sink, 120.0, 5.3)
        self.assertAlmostEqual(actual, expected, places=12)

    def test_wall_substep_60hz_matches_native_144hz_exactly(self):
        level = self.cand_cfg["level_wall"]
        rx, rz, rvt, rvz = _native_144_wall(240.0, 210.0, 380.0, 0.50, self.cand_cfg, level=level)
        vt, vz = 240.0, 210.0
        x = z = age = 0.0
        state = None
        for _ in range(30):
            td, zd, vt, vz, used, hit_limit, state = substep11.wall_step_substep(
                vt, vz, 380.0, 1.0 / 60.0, self.cand_cfg,
                wall_age=age, level=level, state=state,
            )
            self.assertFalse(hit_limit)
            x += td
            z += zd
            age += used
        self.assertAlmostEqual(x, rx, places=11)
        self.assertAlmostEqual(z, rz, places=11)
        self.assertAlmostEqual(vt, rvt, places=11)
        self.assertAlmostEqual(vz, rvz, places=11)

    def test_60hz_trapezoidal_overestimates_height_vs_144hz_post_step(self):
        # Verify the report 112 finding on a full-height wall: 60 Hz trapezoidal
        # overpredicts height by ~0.36-0.55 HU across typical entry vz0 values.
        for vz0, lo_diff, hi_diff in [(60.0, 0.30, 0.45), (80.0, 0.35, 0.50), (210.0, 0.45, 0.65)]:
            e60 = Arena(_tall_wall_world(), CONFIG, mode="off")
            e144 = Arena(_tall_wall_world(), CANDIDATE, mode="off")
            for env in (e60, e144):
                env.reset([83.9, 0.0, 80.0])
                env.vel[:] = [0.0, 240.0, vz0]
                for _ in range(30):
                    env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
            dz60 = e60.feet[2] - 80.0
            dz144 = e144.feet[2] - 80.0
            diff = dz60 - dz144
            with self.subTest(vz0=vz0):
                self.assertGreater(diff, lo_diff)
                self.assertLess(diff, hi_diff)
                self.assertGreater(e60.feet[1] - e144.feet[1], 0.45)

    def test_midstep_entry_respects_kicked_from_same_wall_exclusion(self):
        env = Arena(_tall_wall_world(), CANDIDATE, mode="off")
        env.reset([82.8, 0.0, 60.0])
        env.vel[:] = [140.0, 220.0, 100.0]
        env.kicked_from = np.array([-1.0, 0.0, 0.0])
        env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        self.assertNotIn("wall", env.events)
        self.assertIsNone(env.wall_normal)

    def test_midstep_wall_entry_eliminates_freefall_tick_lag(self):
        # Wall plane is at x=100, half_x=16, skin=0.03125 -> contact feet x = 83.96875.
        # Place pilot at x=82.8 (1.17 HU from wall > wall_contact_margin=0.125)
        # approaching at vx=140 HU/s -> contacts wall at t_hit ≈ 8.35 ms (mid-step!).
        e_base = Arena(world(), CONFIG, mode="off")
        e_cand = Arena(world(), CANDIDATE, mode="off")
        for env in (e_base, e_cand):
            env.reset([82.8, 0.0, 60.0])
            env.vel[:] = [140.0, 220.0, 200.0]

        e_base.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        e_cand.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)

        # Baseline misses the wall on tick 0 and slides in freefall!
        self.assertNotIn("wall", e_base.events)
        self.assertIsNone(e_base.wall_normal)
        # Candidate attaches mid-step at exact contact instant (~8.35 ms)!
        self.assertIn("wall", e_cand.events)
        self.assertIsNotNone(e_cand.wall_normal)
        tr = e_cand.wall_transition
        self.assertIsNotNone(tr)
        self.assertEqual(tr["kind"], "entry")
        self.assertGreater(tr["time"], 0.005)
        self.assertLess(tr["time"], 1.0 / 60.0 - 0.005)
        self.assertGreater(tr["pre_vel"][0], 100.0)
        self.assertAlmostEqual(tr["contact_vel"][0], 0.0, places=9)
        # Candidate starts wall vertical decay immediately, so end-of-step vz is lower than freefall.
        self.assertLess(e_cand.vel[2], e_base.vel[2] - 3.0)
        # Contact height is ~1.6 HU lower than tick-1 baseline attach height!
        e_base.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        self.assertIn("wall", e_base.events)
        self.assertGreater(e_base.wall_transition["contact_feet"][2] - tr["contact_feet"][2], 1.2)

    def test_midstep_wall_limit_and_release_detach_transitions(self):
        env = Arena(world(), CANDIDATE, mode="off")
        env.reset([83.9, 0.0, 120.0])
        env.vel[:] = [0.0, 260.0, 100.0]
        # Attach at t=0.
        env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        self.assertEqual(env.wall_transition["kind"], "entry")
        # Release key while still on wall -> 'release' transition records both pre-idle
        # contact_vel and 1st-144Hz-idle-tick post_idle_vel.
        pre_vy, pre_vz = float(env.vel[1]), float(env.vel[2])
        env.step((0, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        tr_rel = env.wall_transition
        self.assertEqual(tr_rel["kind"], "release")
        self.assertAlmostEqual(tr_rel["contact_vel"][2], pre_vz, places=9)
        self.assertAlmostEqual(tr_rel["post_idle_time"], 1.0 / 144.0, places=12)
        self.assertAlmostEqual(tr_rel["post_idle_vel"][2], pre_vz - 600.0 / 144.0, places=9)
        self.assertAlmostEqual(tr_rel["post_idle_vel"][1], pre_vy * math.exp(-4.0 / 144.0), places=9)
        # Detach from wall -> 'detach' transition.
        env.step((0, 0), wall_side=None, view_yaw=90.0, view_pitch=0.0)
        self.assertEqual(env.wall_transition["kind"], "detach")

        # Mid-step wall_limit expiry: legacy double-only configuration (5 ms left < 16.67 ms).
        env.reset([83.9, 0.0, 120.0])
        env.vel[:] = [0.0, 300.0, 0.0]
        env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        env.cfg.pop('wall_detach',None)
        env.wall_age = env.cfg['wall_limit'] - .005
        env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        self.assertEqual(env.wall_transition["kind"], "limit")
        self.assertAlmostEqual(env.wall_transition["time"], 0.005, places=9)
        self.assertAlmostEqual(env.wall_transition["post_dt"], 1.0 / 60.0 - 0.005, places=9)
        self.assertIsNone(env.wall_normal)
        self.assertIsNotNone(env.kicked_from)
        self.assertTrue(env.double_available)
        # Holding wall_side on the next step must NOT spuriously re-attach to the expired wall.
        env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        self.assertNotIn("wall", env.events)
        self.assertIsNone(env.wall_normal)
        # Double jump remains available after natural timeout even without prior takeoff jump.
        env.step((1, 0), jump=True, wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
        self.assertIn("double", env.events)

    def test_wall_substep_exact_timeout_pre_step_jump_and_active_yaw_precedence(self):
        # 1. Exact-frame timeout with jump_offset < 0 stays attached and fires wall kick.
        env = Arena(_tall_wall_world(), CANDIDATE, mode="off")
        env.cfg["wall_limit"] = 1.75
        env.reset([83.96, 0.0, 120.0])
        env.vel[:] = [0.0, 350.0, 0.0]
        env.wall_age = sum(1.0 / 60.0 for _ in range(104))
        env.step((1, 0), sprint=True, view_yaw=90.0, view_pitch=0.0, wall_side=(1, 0, 0))
        self.assertIsNotNone(env.wall_normal)
        # At exact wall_limit (105th boundary), jump_offset = -0.001 precedes timeout -> kick!
        env.step((1, 0), sprint=True, jump=True, jump_offset=-0.001,
                 view_yaw=90.0, view_pitch=0.0, wall_side=(1, 0, 0))
        self.assertIn("kick", env.events)
        self.assertEqual(env.wall_transition["kind"], "kick")
        self.assertTrue(env.double_available)

        # 2. Exact-frame timeout without jump prevents same-wall re-attach and preserves double jump.
        env.reset([83.96, 0.0, 120.0])
        env.vel[:] = [0.0, 350.0, 0.0]
        env.wall_age = sum(1.0 / 60.0 for _ in range(104))
        env.step((1, 0), sprint=True, view_yaw=90.0, view_pitch=0.0, wall_side=(1, 0, 0))
        env.step((1, 0), sprint=True, view_yaw=90.0, view_pitch=0.0, wall_side=(1, 0, 0))
        self.assertEqual(env.wall_transition["kind"], "limit")
        self.assertIsNone(env.wall_normal)
        self.assertTrue(env.double_available)
        env.step((1, 0), sprint=True, view_yaw=90.0, view_pitch=0.0, wall_side=(1, 0, 0))
        self.assertNotIn("wall", env.events)
        self.assertIsNone(env.wall_normal)

        # 3. Active view_yaw precedence: wallrun kick direction obeys caller-supplied active view_yaw
        #    without injecting any implicit passive wall yaw rotation onto measured view samples.
        env.reset([83.96, 0.0, 120.0])
        env.vel[:] = [0.0, 260.0, 0.0]
        for _ in range(30):
            env.step((1, 0), sprint=True, view_yaw=64.0, view_pitch=0.0, wall_side=(1, 0, 0))
        self.assertAlmostEqual(env._last_view_yaw, 64.0, places=9)
        env.step((1, 0), sprint=True, jump=True, view_yaw=64.0, view_pitch=0.0, wall_side=(1, 0, 0))
        self.assertIn("kick", env.events)
        # Inward 26 deg active yaw triggers kick_inward reduction (outward < 205 HU/s).
        self.assertLess(abs(env.vel[0]), self.cand_cfg["kick_out"] - 20.0)

    def test_wall_substep_exact_frame_timeout_boundary_150_and_175(self):
        # Match Codex 719e27b exact-frame floating-point boundary protection for both
        # 1.50 s (90 frames) and 1.75 s (105 frames) on both default and wall_substep paths.
        for cfg_path in (CONFIG, CANDIDATE):
            for limit in (1.5, 1.75):
                env = Arena(_tall_wall_world(), cfg_path, mode="off")
                env.cfg["wall_limit"] = limit
                env.reset([83.96, 0.0, 75.0])
                env.vel[:] = [0.0, 230.0, 10.0]
                env.wall_age = sum(1.0 / 60.0 for _ in range(round(limit * 60) - 1))
                with self.subTest(cfg=cfg_path.name, limit=limit):
                    env.step((1, 0), sprint=True, view_yaw=70.0, view_pitch=0.0, wall_side=(1, 0, 0))
                    self.assertIsNotNone(env.wall_normal)
                    env.step((1, 0), sprint=True, view_yaw=70.0, view_pitch=0.0, wall_side=(1, 0, 0))
                    self.assertIsNone(env.wall_normal)
                    self.assertNotIn("wall", env.events)
                    self.assertEqual(env.wall_transition["kind"], "limit")

    def test_verified_wall_kick_and_inward_direction_preserved(self):
        # Kick physics (including kick_inward) must match baseline identically.
        for yaw in (90.0, 75.0, 60.0):
            e_base = Arena(world(), CONFIG, mode="off")
            e_cand = Arena(world(), CANDIDATE, mode="off")
            for env in (e_base, e_cand):
                env.reset([83.9, 0.0, 80.0])
                env.vel[:] = [0.0, 245.0, 10.0]
                env.step((1, 0), wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
                env.vel[:] = [0.0, 245.0, 10.0]  # Identical pre-kick state!
                env.step((1, 0), jump=True, wall_side=(1, 0, 0), view_yaw=yaw, view_pitch=0.0)
            with self.subTest(yaw=yaw):
                self.assertIn("kick", e_cand.events)
                self.assertEqual(e_cand.wall_transition["kind"], "kick")
                np.testing.assert_allclose(e_cand.vel, e_base.vel, atol=1e-10)

    def test_idle_vertical_modes_differentiate_release_to_detach(self):
        # Compare default idle_vertical='gravity' vs candidate 'decay' on W-release segment.
        _, z_grav, _, vz_grav, _, _, _ = substep11.wall_step_substep(
            350.0, 20.0, 0.0, 0.10, self.cand_cfg, idle_vertical="gravity"
        )
        _, z_dec, _, vz_dec, _, _, _ = substep11.wall_step_substep(
            350.0, 20.0, 0.0, 0.10, self.cand_cfg, idle_vertical="decay"
        )
        self.assertLess(vz_grav, vz_dec)
        self.assertLess(z_grav, z_dec)

    def test_analyze_wall_segments_and_validation(self):
        events = [
            {"kind": "wall_start", "t": 1.00, "pos": [84.0, 0.0, 60.0], "vel": [0.0, 240.0, 180.0]},
            {"kind": "key_release", "t": 1.40, "pos": [84.0, 130.0, 82.0], "vel": [0.0, 350.0, -15.0]},
            {"kind": "wall_detach", "t": 1.50, "pos": [84.0, 159.0, 77.0], "vel": [0.0, 235.0, -65.0]},
        ]
        res = substep11.analyze_wall_segments(events)
        self.assertEqual(res["terminal_kind"], "wall_detach")
        self.assertAlmostEqual(res["entry_to_release"]["duration"], 0.40)
        self.assertAlmostEqual(res["entry_to_release"]["height_change"], 22.0)
        self.assertAlmostEqual(res["release_to_end"]["duration"], 0.10)
        self.assertAlmostEqual(res["release_to_end"]["height_change"], -5.0)
        self.assertAlmostEqual(res["total"]["height_change"], 17.0)

        # Reject out-of-order, duplicate, or missing terminal events.
        with self.assertRaises(ValueError):
            substep11.analyze_wall_segments([events[1], events[0], events[2]])
        with self.assertRaises(ValueError):
            substep11.analyze_wall_segments([events[0], events[0], events[2]])
        with self.assertRaises(ValueError):
            substep11.analyze_wall_segments([events[0], events[1]])


if __name__ == "__main__":
    unittest.main()
