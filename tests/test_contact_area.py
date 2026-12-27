from unittest import TestCase
from tools.contact_area import union_area,area
from tools.landing_panel import coverage


class Contact(TestCase):
    def test_overlap(self):
        self.assertEqual(union_area([(0,4,0,2),(1,3,-2,4),(0,4,0,2)]),16)
        self.assertEqual(union_area([(0,0,1,2)]),0)
        for r in ((1,0,1,2),(0,1,2,1),(0,float("inf"),1,2),(True,1,2,3)):
            with self.assertRaises(ValueError):
                union_area([r])

    def test_crouch_border(self):
        wall=[((12,-12,36),(13,12,70))]
        self.assertEqual(area((0,0,0),wall,(0,-1,0),True),0)
        self.assertEqual(area((0,0,0),wall,(0,-1,0)),28/64)

    def test_edge_and_sign(self):
        boxes=[((-13,-12,0),(-12,12,64))]
        self.assertEqual(area((0,0,0),boxes,(0,1,0)),1)
        self.assertEqual(area((0,0,0),boxes,(0,-1,0)),0)
        self.assertEqual(area((0,24,0),boxes,(0,1,0)),0)
        self.assertEqual(area((0,12,0),boxes,(0,1,0)),.5)

    def test_collinear_seam(self):
        boxes=[((-20,12,0),(0,15,64)),((-2,12,0),(20,15,64))]
        self.assertEqual(area((0,0,0),boxes,(1,-1,0)),1)

    def test_foot_agrees_with_sweep(self):
        boxes=[((-10,-20,-3),(6,9,0)),((-9,-3,-1),(10,18,0)),((-40,-40,-3),(40,40,-1))]
        for x in range(-25,26):
            p=(x,x/3,0)
            self.assertAlmostEqual(area(p,boxes),coverage(p,boxes))
