import unittest
from tests.test_jump_compare import trace
from tools.jump_energy import fit,evaluate


class EnergyFit(unittest.TestCase):
    def test_known_answer(self):
        for g,v in ((750,340),(800,340),(600,298)):
            data=[(v*t-g*t*t/2,v-g*t) for t in (.05,.14,.31,.45,.63,.79)]
            r=fit(data)
            self.assertAlmostEqual(r["gravity"],g)
            self.assertAlmostEqual(r["launch_speed"],v)
            self.assertAlmostEqual(r["duration"],2*v/g)
            self.assertAlmostEqual(r["worst_height"],0)
            self.assertEqual(fit([(h,-s) for h,s in data]),r)

    def test_all_groups_and_prefix(self):
        r=evaluate(trace())
        self.assertFalse(r["independent"] or r["training_allowed"])
        for key in ("up","down","all","omit_one"):
            for g in r["parameters"][key]["gravity"]:
                self.assertAlmostEqual(g,600)
        self.assertLess(r["absolute_clock_gap"]["duration"][2],1e-9)

    def test_time_perturbation(self):
        a=evaluate(trace())
        b=evaluate(trace(patch={21:{"time_s":100+21*.1083+.003}}))
        self.assertEqual(a["parameters"],b["parameters"])
        self.assertGreater(b["absolute_clock_gap"]["gravity"][2],.1)

    def test_velocity_reset(self):
        with self.assertRaises(ValueError):
            evaluate(trace(patch={21:{"velocity":[0,0,300]}}))

    def test_degenerate_or_invalid(self):
        for data in ([(1,2)]*5,[(1,2),(2,3),(3,4)],[(2,4),(3,2)],
                     [(0,4),(2,3),(4,1)],[(1,4),(2,float("inf")),(4,1)]):
            with self.assertRaises(ValueError):
                fit(data)
