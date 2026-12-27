import unittest
from tests.test_jump_compare import trace
from tools.jump_phase import fit,evaluate


class ClockFit(unittest.TestCase):
    def test_irregular_and_shifted(self):
        for origin in (0,12000.5):
            r=fit([(origin+t,298*t-300*t*t) for t in (.04,.13,.33,.48,.64,.71,.91)])
            self.assertAlmostEqual(r["gravity"],600)
            self.assertAlmostEqual(r["launch_speed"],298)
            self.assertAlmostEqual(r["start"],origin)
            self.assertAlmostEqual(r["end"],origin+298/300)
            self.assertAlmostEqual(r["apex"],298**2/1200)

    def test_six_and_no_lookahead(self):
        r=evaluate(trace())
        self.assertEqual((r["windows"],r["omissions"]),(6,54))
        self.assertFalse(r["independent"] or r["training_allowed"])
        self.assertLess(r["omitted_height_abs"][2],1e-8)
        self.assertLess(r["profiles"]["single_jump_candidate"]["worst_relative"]["gravity"],1e-8)
        self.assertGreater(r["profiles"]["public"]["worst_relative"]["launch_speed"],.1)

    def test_velocity_is_not_a_predictor(self):
        self.assertEqual(evaluate(trace()),evaluate(trace(patch={21:{"velocity":[0,0,37]}})))

    def test_bad_points(self):
        for z in ((1,2,3,4,5),(5,4,3,2,1),(1,4,2,0,1),(1,3,float("nan"),3,1),
                  (3,2,1,2,3),(1,2,3,4)):
            with self.assertRaises(ValueError):
                fit([(i*.1,h) for i,h in enumerate(z)])
        with self.assertRaises(ValueError):
            fit([(0,2)]*6)

    def test_still_air_without_peak(self):
        with self.assertRaises(ValueError):
            fit([(t,298*t-300*t*t) for t in (.01,.10,.2,.3,.4)])
