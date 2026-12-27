from unittest import TestCase
from tools.flight_clock import clock,evaluate
from tests.test_control_history import batch
from tests.test_jump_compare import trace


class FlightClock(TestCase):
    def test_known_jitter(self):
        r=clock([(10,180),(10.11,120),(10.19,60),(10.30,0)])
        self.assertAlmostEqual(r["drift_ms"],0)
        self.assertAlmostEqual(r["min_peak_ms"],10)
        self.assertEqual(r["reversals"],2)
        self.assertAlmostEqual(r["delta_ms"][1],20)

    def test_drift(self):
        r=clock([(10,180),(10.12,120),(10.24,60)])
        self.assertAlmostEqual(r["drift_ms"],-40)
        self.assertAlmostEqual(r["min_peak_ms"],20)
        self.assertEqual(r["reversals"],0)

    def test_groups_distinct(self):
        result=evaluate(batch(),trace())
        for key,n in (("six_jumps_055",48),("four_jumps_052",32),("ledge_052",5)):
            row=result[key]
            self.assertEqual(row["intervals"],n)
            self.assertEqual(row["over_one_tick"],0)
            self.assertAlmostEqual(row["abs_interval_ms"][2],0)
        self.assertFalse(result["training_allowed"])

    def test_boundary(self):
        for data in ([],[(0,1),(.1,0),(.1,-1)],[(0,1),(.1,0),(.2,0)],
                     [(0,1),(.1,float("nan")),(.2,-1)]):
            with self.assertRaises(ValueError):
                clock(data)
