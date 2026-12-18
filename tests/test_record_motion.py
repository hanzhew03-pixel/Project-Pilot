import json
from pathlib import Path
import tempfile
import unittest

from tests.test_motion import frame
from tests.test_jump_batch import trace
from tools.record_motion import records, save
from tools.stage_extra_probe import add_extra
from tools.stage_jump_probe import render, SOURCE, SCRIPT


class RecordMotionTests(unittest.TestCase):
    def test_acceleration_and_ground(self):
        out = list(records(trace(), jump_batch=True))
        self.assertEqual(len(out), 1170)
        self.assertEqual(out[120]["derived"]["sampled_changes"]["grounded"], [True, False])
        self.assertAlmostEqual(out[130]["derived"]["acceleration_xyz"][2], -750)
        self.assertGreater(out[130]["derived"]["z_from_last_ground"], 0)
        self.assertIsNone(out[0]["derived"]["acceleration_xyz"])
        self.assertNotIn("jump_down", out[120]["observed"])

    def test_turn(self):
        a = frame(0, yaw_deg=179, pitch_deg=-20)
        b = frame(1, velocity=[0, 260, 0], yaw_deg=-179, pitch_deg=-10)
        d = list(records([a, b], 2))[1]["derived"]
        self.assertEqual(d["speed_rate_xy"], 0)
        self.assertEqual(d["lateral_accel"], 2600)
        self.assertEqual(d["along_accel"], -2600)
        self.assertEqual(d["heading_rate_deg_s"], 900)
        self.assertEqual(d["yaw_rate_deg_s"], 20)
        self.assertEqual(d["pitch_rate_deg_s"], 100)
        self.assertEqual(d["acceleration_xyz"], [-2600, 2600, 0])

    def test_gap(self):
        rows = [frame(0, grounded=True), frame(1, time_s=.2), frame(2, time_s=.25,
                velocity=[250, 0, 0], wall_running=True)]
        _, a, b = [r["derived"] for r in records(rows, 2)]
        self.assertIsNone(a["acceleration_xyz"])
        self.assertEqual(a["sampled_changes"], {})
        self.assertIsNone(b["z_from_last_ground"])
        self.assertAlmostEqual(b["speed_rate_xy"], -200)
        self.assertEqual(b["observed_state_s"]["wall_running"], 0)

    def test_sidecar(self):
        first = next(trace())
        extra = json.dumps(dict(session="test", seq=0, time_s=100, eye_raw=[1,2,3],
                                crouched=True, jump_down=False))
        out = list(records([first], extra=[extra]))[0]
        self.assertTrue(out["observed"]["crouched"])
        self.assertIsNone(out["derived"]["yaw_rate_deg_s"])
        for bad in ([], [extra, extra], [extra.replace("test", "wrong")]):
            with self.assertRaises(ValueError):
                list(records([first], extra=bad))

    def test_staging(self):
        base = render((SOURCE / SCRIPT).read_text(encoding="utf-8"))
        self.assertNotIn("PP_EXTRA_1", base)
        extended = add_extra(base)
        self.assertEqual(extended.count("PP_EXTRA_1"), 1)
        self.assertIn("player.EyeAngles()", extended)
        with self.assertRaises(ValueError):
            add_extra(extended)

    def test_save(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"new.jsonl"
            with self.assertRaises(ValueError):
                save([next(trace()), "{}"], p)
            self.assertFalse(p.exists())
            self.assertEqual(save([next(trace())], p), 1)
            with self.assertRaises(FileExistsError):
                save([next(trace())], p)
