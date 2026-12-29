"""Unit tests for symmetric 10-maneuver motion-90-v1 extraction (gate_extract11.py)."""
import math
from pathlib import Path
import sys
import unittest
import numpy as np

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for p in (str(_HERE), str(_REPO)):
    if p not in sys.path:
        sys.path.insert(0, p)

from geometry import Geometry, Grid
from motion import Arena
import gate_extract11 as gx
from tools import motion_gate


def _box_world():
    """Simple floor + tall vertical wall at x=100 for deterministic 10-maneuver tests."""
    tris = []
    # Floor at z=0, x in [-400, 400], y in [-400, 1200]
    tris.append(np.array([[-400, -400, 0], [400, -400, 0], [400, 1200, 0]], float))
    tris.append(np.array([[-400, -400, 0], [400, 1200, 0], [-400, 1200, 0]], float))
    # Vertical wall at x=100 facing -X, y in [-400, 1200], z in [0, 400]
    tris.append(np.array([[100, -400, 0], [100, -400, 400], [100, 1200, 400]], float))
    tris.append(np.array([[100, -400, 0], [100, 1200, 400], [100, 1200, 0]], float))
    arr = np.asarray(tris, float)
    arr.flags.writeable = False
    g = Geometry.__new__(Geometry)
    g.tri = arr
    g.grid = Grid(arr)
    g.source_ids = np.arange(len(arr), dtype=np.int32)
    g.layers = {"off": None}
    g.bounds = np.array([arr.min((0, 1)), arr.max((0, 1))], float)
    return g


class GateExtractTests(unittest.TestCase):
    def setUp(self):
        self.arena = Arena(_box_world(), mode="off")

    def test_all_ten_maneuvers_extract_and_score_perfectly_on_arena_self_pairs(self):
        a = self.arena
        extracted = {}

        # 1. sprint
        tr_sprint = gx.record_arena_rollout(
            a, [dict(direction=(1, 0), sprint=True) for _ in range(20)],
            start_feet=(-200, 0, 0),
        )
        extracted["sprint"] = gx.extract_sprint(tr_sprint)
        self.assertAlmostEqual(extracted["sprint"].record["speed"], 260.0, delta=0.5)
        self.assertAlmostEqual(extracted["sprint"].record["accel_time"], 260.0 / 2500.0, delta=1e-4)

        # 2. brake
        tr_brake = gx.record_arena_rollout(
            a, [dict(direction=(0, 0)) for _ in range(20)],
            start_feet=(-200, 0, 0), start_vel=(260.0, 0.0, 0.0),
        )
        extracted["brake"] = gx.extract_brake(tr_brake)
        self.assertAlmostEqual(extracted["brake"].record["stop_time"], 260.0 / 1500.0, delta=1e-4)

        # 3. freefall
        tr_fall = gx.record_arena_rollout(
            a, [dict(direction=(0, 0)) for _ in range(45)],
            start_feet=(-200, 0, 120.0), start_vel=(0.0, 0.0, 0.0),
        )
        extracted["freefall"] = gx.extract_freefall(tr_fall)
        self.assertAlmostEqual(extracted["freefall"].record["gravity"], a.cfg["gravity"], delta=50.0)

        # 4. jump
        steps_jump = [dict(direction=(0, 0), jump=True)] + [dict(direction=(0, 0)) for _ in range(90)]
        tr_jump = gx.record_arena_rollout(a, steps_jump, start_feet=(-200, 0, 0))
        extracted["jump"] = gx.extract_jump(tr_jump)
        self.assertGreater(extracted["jump"].record["apex"], 40.0)

        # 5. double_jump
        steps_dj = (
            [dict(direction=(0, 0), jump=True)]
            + [dict(direction=(0, 0)) for _ in range(18)]
            + [dict(direction=(0, 0), jump=True)]
            + [dict(direction=(0, 0)) for _ in range(120)]
        )
        tr_dj = gx.record_arena_rollout(a, steps_dj, start_feet=(-200, 0, 0))
        extracted["double_jump"] = gx.extract_double_jump(tr_dj)
        self.assertGreater(extracted["double_jump"].record["apex"], extracted["jump"].record["apex"])

        # 6. air_turn (pure airborne window after jump with sideways steer)
        tr_air_all = gx.record_arena_rollout(
            a,
            [dict(direction=(1, 0), sprint=True, jump=True, view_yaw=0.0)]
            + [dict(direction=(0, 1), view_yaw=0.0) for _ in range(18)],
            start_feet=(-200, 0, 0), start_vel=(260.0, 0.0, 0.0),
        )
        extracted["air_turn"] = gx.extract_air_turn(tr_air_all[2:])
        self.assertGreater(extracted["air_turn"].record["turn_degrees"], 5.0)

        # 7. slide
        tr_slide = gx.record_arena_rollout(
            a,
            [dict(direction=(1, 0), sprint=True, crouch=True) for _ in range(25)]
            + [dict(direction=(1, 0), sprint=True, crouch=False) for _ in range(3)],
            start_feet=(-300, 0, 0), start_vel=(260.0, 0.0, 0.0),
        )
        extracted["slide"] = gx.extract_slide(tr_slide)
        self.assertGreater(extracted["slide"].record["distance"], 50.0)

        # 8. wall_run (along wall at x=100, moving +Y)
        tr_wall = gx.record_arena_rollout(
            a,
            [dict(direction=(0, 1), sprint=True, wall_side=(1, 0, 0)) for _ in range(25)],
            start_feet=(82.0, 0.0, 60.0), start_vel=(0.0, 300.0, 20.0),
        )
        extracted["wall_run"] = gx.extract_wall_run(tr_wall)
        self.assertGreater(extracted["wall_run"].record["distance"], 80.0)

        # 9. wall_kick
        steps_kick = (
            [dict(direction=(0, 1), sprint=True, wall_side=(1, 0, 0)) for _ in range(6)]
            + [dict(direction=(0, 1), sprint=True, wall_side=(1, 0, 0), jump=True)]
            + [dict(direction=(0, 0)) for _ in range(60)]
        )
        tr_kick = gx.record_arena_rollout(
            a, steps_kick, start_feet=(82.0, 0.0, 60.0), start_vel=(0.0, 300.0, 0.0),
        )
        extracted["wall_kick"] = gx.extract_wall_kick(tr_kick)
        self.assertGreater(extracted["wall_kick"].record["outward_speed"], 150.0)

        # 10. collision (oblique impact into wall at x=100)
        ang = math.radians(25.0)
        tr_col = gx.record_arena_rollout(
            a,
            [dict(direction=(1, 0), sprint=True, view_yaw=25.0) for _ in range(8)],
            start_feet=(60.0, 0.0, 0.0), start_vel=(260.0 * math.cos(ang), 260.0 * math.sin(ang), 0.0),
        )
        extracted["collision"] = gx.extract_collision(tr_col)
        self.assertGreater(extracted["collision"].record["tangential_speed"], 50.0)

        # Every single one of the 10 maneuvers must match tools.motion_gate schema & score 1.0!
        self.assertEqual(set(extracted.keys()), set(motion_gate.REQUIRED.keys()))
        for skill, ext in extracted.items():
            res = gx.pair_with_direction_check(ext, ext)
            self.assertEqual(res["score"], 1.0, f"{skill} failed self-pair")
            self.assertTrue(res["event_match"], f"{skill} event mismatch")
            self.assertTrue(res["direction_ok"], f"{skill} direction check failed")

        # End-to-end build_session_row check with all 10 traces
        traces = {
            "sprint": tr_sprint,
            "brake": tr_brake,
            "freefall": tr_fall,
            "jump": tr_jump,
            "double_jump": tr_dj,
            "air_turn": tr_air_all[2:],
            "slide": tr_slide,
            "wall_run": tr_wall,
            "wall_kick": tr_kick,
            "collision": tr_col,
        }
        row, audit = gx.build_session_row("s00", "src_00", "rev-sim", traces, traces)
        self.assertTrue(audit["all_directions_ok"])
        self.assertEqual(set(row["pairs"].keys()), set(motion_gate.REQUIRED.keys()))
        # Verify row is structurally accepted by tools.motion_gate.evaluate (blocked only because observed=1/46)
        manifest = {
            "protocol": motion_gate.VERSION,
            "revision": "rev-sim",
            "sessions": [f"s{i:02d}" for i in range(motion_gate.TRIALS)],
            "excluded": ["tuning_00"],
            "frozen": True,
            "reviewed": True,
        }
        eval_res = motion_gate.evaluate(manifest, [row])
        self.assertEqual(eval_res["observed"], 1)
        self.assertEqual(eval_res["joint_passes"], 1)
        self.assertEqual(eval_res["event_mismatches"], 0)
        self.assertEqual(eval_res["status"], "blocked")

    def test_opposite_direction_air_turn_is_rejected_despite_identical_magnitudes(self):
        a = self.arena
        left_turn = gx.record_arena_rollout(
            a,
            [dict(direction=(1, 0), sprint=True, jump=True, view_yaw=0.0)]
            + [dict(direction=(0, 1), view_yaw=0.0) for _ in range(15)],
            start_feet=(-200, 0, 0), start_vel=(260.0, 0.0, 0.0),
        )
        right_turn = gx.record_arena_rollout(
            a,
            [dict(direction=(1, 0), sprint=True, jump=True, view_yaw=0.0)]
            + [dict(direction=(0, -1), view_yaw=0.0) for _ in range(15)],
            start_feet=(-200, 0, 0), start_vel=(260.0, 0.0, 0.0),
        )
        ext_l = gx.extract_air_turn(left_turn[2:])
        ext_r = gx.extract_air_turn(right_turn[2:])
        # Magnitudes are identical, so raw_magnitude_score is 1.0,
        # but direction_ok MUST be False and combined score MUST be 0.0!
        paired = gx.pair_with_direction_check(ext_l, ext_r)
        self.assertAlmostEqual(paired["raw_magnitude_score"], 1.0, places=6)
        self.assertFalse(paired["direction_ok"])
        self.assertEqual(paired["score"], 0.0)

    def test_missing_transitions_and_non_monotonic_times_fail_closed(self):
        # Non-monotonic time
        s0 = gx.TraceSample(0.1, (0, 0, 0), (100, 0, 0), True)
        s1 = gx.TraceSample(0.1, (10, 0, 0), (100, 0, 0), True)
        with self.assertRaises(ValueError):
            gx.extract_sprint([s0, s1])

        # Freefall that never lands
        air = [gx.TraceSample(i * 0.05, (0, 0, 200 - i), (0, 0, -50 * i), False) for i in range(4)]
        with self.assertRaises(ValueError):
            gx.extract_freefall(air)

        # Head-on collision yields exact 0.0 tangential speed (allowed by motion_gate)
        tr_headon = gx.record_arena_rollout(
            self.arena,
            [dict(direction=(1, 0), sprint=True) for _ in range(8)],
            start_feet=(60.0, 0.0, 0.0), start_vel=(260.0, 0.0, 0.0),
        )
        col = gx.extract_collision(tr_headon)
        self.assertEqual(col.record["tangential_speed"], 0.0)
        score, match = motion_gate.trial_score("collision", col.record, col.record)
        self.assertEqual((score, match), (1.0, True))


if __name__ == "__main__":
    unittest.main()
