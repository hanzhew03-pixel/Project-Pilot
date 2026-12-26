import io
import unittest
from tools.landing_panel import coverage,plan,run,scene,export,PROFILES


class LandingPanel(unittest.TestCase):
    def test_touch(self):
        self.assertEqual(coverage((0,0,1),[((12,-12,0),(30,12,1))]),0)
        self.assertEqual(coverage((0,0,1),[((-12,-12,0),(12,12,.999))]),0)

    def test_overlap(self):
        cubes=[((-12,-12,-2),(0,12,0)),((-6,0,-1),(12,12,0))]
        for boxes in (cubes,cubes[::-1],cubes+cubes):
            self.assertEqual(coverage((0,0,0),boxes),.75)

    def test_seam(self):
        cubes=[((-12,-12,-1),(0,12,0)),((0,-12,-1),(12,12,0))]
        self.assertEqual(coverage((0,0,0),cubes),1)
        self.assertEqual(coverage((12,12,0),cubes),.25)
        self.assertEqual(coverage((0,0,0),[]),0)

    def test_record(self):
        row=run(("legacy","switchback",False,30))
        self.assertEqual(row["end"],"finish")
        hit=next(x for x in row["contacts"] if x["tick"]==952)
        self.assertAlmostEqual(hit["initial"],.24225267305266365)
        self.assertAlmostEqual(hit["after3"],.7824901822571443)
        self.assertAlmostEqual(hit["after6"],1.)

    def test_does_not_change_timing(self):
        self.assertEqual(len(set(plan())),72)
        for p,n,r,h in plan()[::19]:
            end=scene().play(n,r,physics=PROFILES[p],hz=h)
            row=run((p,n,r,h))
            self.assertEqual((row["end"],row["ticks"]),(end.end,end.tick))

    def test_reject_incomplete(self):
        with self.assertRaises(RuntimeError):
            export([dict(end="fall",contacts=[])],io.StringIO())
