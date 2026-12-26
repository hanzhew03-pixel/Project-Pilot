import unittest
from tools.corner_contact import Map,matrix,corners,probe
from tools.urban_arena import PUBLIC


class CornerContact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()
        cls.rows=list(matrix(cls.scene))

    def test_coverage(self):
        self.assertEqual(len(self.rows),2240)
        self.assertEqual(len({tuple(r.values())[:6] for r in self.rows}),2240)
        self.assertEqual(len({r["building"] for r in self.rows}),40)
        self.assertEqual({r["outcome"] for r in self.rows},{"stop","along_x","along_y"})

    def test_exact_dual_hit(self):
        for r in self.rows:
            if r["offset"]==0 and r["brake"]=="none":
                self.assertEqual((r["vx"],r["vy"]),(0,0))
                self.assertAlmostEqual(r["escape"],PUBLIC.air_accel/60)

    def test_glancing_contact(self):
        for r in self.rows:
            if r["offset"]:
                target=(180*r["dx"],0) if r["offset"]>0 else (0,180*r["dy"])
                self.assertEqual((r["vx"],r["vy"]),target)
                self.assertIsNone(r["escape"])

    def test_pre_contact(self):
        for r in self.rows:
            if r["brake"]!="none":
                target=(0,180*r["dy"]) if r["brake"]=="x" else (180*r["dx"],0)
                self.assertEqual((r["vx"],r["vy"]),target)

    def test_start_inside(self):
        name,dx,dy,x,y=next(corners(self.scene))
        bad=(name,dx,dy,x+3*dx,y+3*dy)
        self.assertEqual(probe(self.scene,bad,0,False)["outcome"],"obstructed")
