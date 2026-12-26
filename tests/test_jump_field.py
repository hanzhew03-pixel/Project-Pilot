import tempfile
import unittest
from pathlib import Path

from tests.test_jump_compare import trace
from tools.jump_field import evaluate,read_six,timing,interpolate
from tools.motion_bench import maneuver,PROFILES
from tools.pilot_sim import HZ


class FieldTests(unittest.TestCase):
    def test_known_answer(self):
        r=evaluate(trace())
        self.assertFalse(r["independent"])
        self.assertFalse(r["training_allowed"])
        for g in r["gravity_secant"]:
            self.assertAlmostEqual(g,600)
        for v in r["implied_launch"]:
            self.assertAlmostEqual(v,298)
        c=r["profiles"]["single_jump_candidate"]
        self.assertEqual(c["sample_count"],54)
        self.assertEqual(c["air_mismatch"],0)
        self.assertEqual(c["possible_windows"],6)
        self.assertEqual(c["continuous_windows"],6)
        self.assertEqual(c["sampled_windows"],6)
        self.assertAlmostEqual(c["historical"]["z_mae"],0)
        self.assertGreater(c["z_mae"],0)

    def test_no_read_ahead(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"six.txt"
            src=trace()
            p.write_bytes("".join(next(src)+"\n" for _ in range(168)).encode()+b"\xff")
            self.assertEqual(evaluate(read_six(p))["jumps"],6)

    def test_truncated_or_changed(self):
        with self.assertRaises(ValueError):
            evaluate(["{}"])
        with self.assertRaises(ValueError):
            evaluate(trace(patch={20:dict(jump_pressed=False),21:dict(jump_pressed=True)}))

    def test_bracket_endpoints(self):
        w=[{"time_s":i} for i in (0,1,9,10)]
        self.assertEqual(timing(w,8),0)
        self.assertEqual(timing(w,9),1)
        self.assertEqual(timing(w,10),0)

    def test_velocity_reset(self):
        p=PROFILES["single_jump_candidate"]
        states=maneuver("jump",p)
        landing=states[-1].tick/HZ
        self.assertEqual(interpolate(states,landing,p.ground_takeoff),(0.,0.,False))
        z,v,air=interpolate(states,landing-1e-6,p.ground_takeoff)
        self.assertTrue(air and z>0)
        self.assertLess(v,-290)
