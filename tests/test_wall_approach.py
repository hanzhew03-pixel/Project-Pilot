from math import radians, sin, cos, ceil, acos, degrees
import unittest

from tools.wall_approach import approach, Map


class ApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city=Map()

    def test_time_order(self):
        for angle in (5,15,30,45,46):
            r=approach(self.city,angle)
            self.assertEqual(r["contact_tick"],ceil(600/(260*sin(radians(angle)))))
            self.assertEqual(r["start_tick"],1+r["contact_tick"])
            self.assertAlmostEqual(r["contact_speed"],260*cos(radians(angle)))
            self.assertAlmostEqual(r["first_speed"],r["contact_speed"]+6)
            self.assertLessEqual(r["peak"],320)

    def test_directions(self):
        for angle in (15,30,45,60,90):
            base=approach(self.city,angle)
            for side in (-1,1):
                for direction in (-1,1):
                    self.assertEqual(approach(self.city,angle,side=side,direction=direction),base)

    def test_wall_start_requires_tangent_threshold(self):
        for v in (200,240,260,330):
            critical=degrees(acos(180/v))
            slow=approach(self.city,critical+.01,speed=v)
            fast=approach(self.city,critical-.01,speed=v)
            self.assertIsNotNone(slow["contact_tick"])
            self.assertIsNone(slow["start_tick"])
            self.assertIsNotNone(fast["start_tick"])

    def test_high_speed_is_not_clipped_by_wall_target(self):
        r=approach(self.city,20,speed=400)
        self.assertGreater(r["contact_speed"],320)
        self.assertEqual(r["first_speed"],r["contact_speed"])

    def test_no_contact_or_too_late(self):
        self.assertIsNone(approach(self.city,0)["contact_tick"])
        self.assertIsNone(approach(self.city,5,gap=40)["start_tick"])
        self.assertEqual(approach(self.city,90)["active_ticks"],0)

    def test_bad_inputs(self):
        for kw in (dict(speed=431),dict(speed=0),dict(direction=0),dict(side=True),
                   dict(gap=0),dict(gap=float("nan"))):
            with self.assertRaises(ValueError):
                approach(self.city,30,**kw)
