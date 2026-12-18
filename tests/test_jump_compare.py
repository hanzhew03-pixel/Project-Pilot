import json
import unittest
from tools.jump_compare import STARTS, compare


def trace(g=600, launch=298, patch=None):
    for i in range(168):
        k = next((i-s for s in STARTS if 0 < i-s <= 9), 0)
        t = k*.1083-.05
        row = dict(version=1, session="test", source="server", map="mp_angel_city",
                   seq=i, time_s=100+i*.1083, grounded=not k, wall_running=False,
                   position=[0, 0, 50+(launch*t-g*t*t/2 if k else 0)],
                   velocity=[0, 0, launch-g*t if k else 0],
                   jump_pressed=k == 1, forward=0, right=0)
        yield json.dumps(row | (patch or {}).get(i, {}))
    raise AssertionError("read past diagnostic prefix")


class JumpCompareTests(unittest.TestCase):
    def test_candidate(self):
        for row in compare(trace()):
            d = row["candidate"]
            for key in ("z_mae", "vz_mae", "apex_equivalent_mae"):
                self.assertAlmostEqual(d[key], 0)
            self.assertTrue(d["launch_in_window"] and d["landing_in_window"])
            self.assertAlmostEqual(row["public"]["final_vz_bias"], -150*.8664)

    def test_launch_independent_of_propagation(self):
        d = compare(trace(launch=305))[0]["candidate"]
        self.assertAlmostEqual(d["z_mae"], 0)
        self.assertGreater(d["apex_equivalent_mae"], 3)

    def test_reject(self):
        for patch in (dict(grounded=True), dict(forward=1), dict(jump_pressed=True)):
            with self.assertRaises(ValueError):
                compare(trace(patch={25:patch}))
