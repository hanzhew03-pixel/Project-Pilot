import unittest
from tools.breakwater import Map
from tools.hop_clock import matrix,run
from tools.momentum_lab import chain
from tools.roof_drill import PROFILES


class HopClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()
        cls.rows=list(matrix())

    def test_complete(self):
        self.assertEqual(len(self.rows),768)
        self.assertEqual(len({tuple(r.values())[:6] for r in self.rows}),768)

    def test_first_land_fixed(self):
        for p,tick in zip(("legacy","public","single_jump_candidate"),(83,87,92)):
            self.assertEqual({r["land"] for r in self.rows if r["profile"]==p and r["hop"]==1},{tick})

    def test_decision_grid(self):
        for r in self.rows:
            step=60//r["hz"]
            delay=(r["phase"]-r["land"])%step+step*r["miss"]
            self.assertEqual(r["jump"],r["land"]+delay+1)
            self.assertEqual(r["wait"],delay)

    def test_no_unmodelled_drag(self):
        for r in self.rows:
            self.assertEqual(r["slide"],r["duck"] and r["incoming"]>=265)
            loss=.75 if r["slide"] else 20
            self.assertAlmostEqual(r["outgoing"],max(0,r["incoming"]-loss*(1+r["wait"])))

    def test_oracle(self):
        for p,physics in PROFILES.items():
            for miss in (True,False):
                known=chain(self.scene,delay=int(miss),physics=physics)["transfers"]
                rows=run(self.scene,p,60,0,miss=miss)
                self.assertEqual([r["outgoing"] for r in rows],[t["takeoff"] for t in known])

    def test_threshold_cliff(self):
        rows=run(self.scene,"public",10,0,miss=True)
        self.assertEqual([r["slide"] for r in rows],[True]*3+[False])
        self.assertLess(rows[3]["incoming"],265)
        self.assertAlmostEqual(rows[3]["incoming"]-rows[3]["outgoing"],240)

    def test_reject_invalid(self):
        for params in [(10,6),(11,0),(60,-1),(True,0),(20,0,0),(10,0,False,False,True)]:
            with self.assertRaises((ValueError,TypeError)):
                run(self.scene,"public",*params)

    def test_guard_preserves_clock_and_speed(self):
        baseline=[r for r in self.rows if r["duck"]]
        improved=0
        for old,new in zip(baseline,matrix(True),strict=True):
            for k in ("profile","hz","phase","miss","hop","land","jump"):
                self.assertEqual(old[k],new[k])
            self.assertGreaterEqual(new["outgoing"],old["outgoing"])
            if new["run_in"]:
                self.assertEqual(new["hop"],4)
                self.assertTrue(new["miss"])
                self.assertEqual(new["hz"],10)
                self.assertEqual(new["outgoing"],260)
                improved+=1
            else:
                self.assertEqual(old["outgoing"],new["outgoing"])
        self.assertEqual(improved,12)
