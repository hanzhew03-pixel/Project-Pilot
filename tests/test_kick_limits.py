import unittest
from dataclasses import replace
from math import hypot
from tools.kick_limits import Map,wall,BOUNDARY,MAX_SPEED
from tools.urban_arena import PUBLIC


class TestKicks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city=Map()

    def test_cap(self):
        for speed in (BOUNDARY-.001,BOUNDARY,BOUNDARY+.001,400,430):
            for axis in (0,1):
                for sign in (-1,1):
                    for side in (-1,1):
                        v=wall(self.city,speed,side,sign,7,normal_axis=axis)["kick_velocity"]
                        self.assertAlmostEqual(v[axis]/v[1-axis],175*side/(speed*sign))
                        self.assertAlmostEqual(hypot(*v[:2]),min(hypot(speed,175),MAX_SPEED))
                        self.assertAlmostEqual(v[2],327.5)
                        if speed>BOUNDARY:
                            self.assertLess(abs(v[axis]),175)
                        else:
                            self.assertAlmostEqual(abs(v[axis]),175)

    def test_acceleration_and_saturation_same_tick(self):
        physics=replace(PUBLIC,wall_speed=430,wall_accel=600)
        v=wall(self.city,390,detach=1,physics=physics)["kick_velocity"]
        self.assertAlmostEqual(v[0]/v[1],-400/175)
        self.assertAlmostEqual(hypot(*v[:2]),430)

    def test_wall_end(self):
        for axis,last in ((0,53),(1,52)):
            self.assertIsNotNone(wall(self.city,430,detach=last,normal_axis=axis)["kick_velocity"])
            self.assertIsNone(wall(self.city,430,detach=last+1,normal_axis=axis)["kick_velocity"])

    def test_validate(self):
        for bad in (dict(detach=True),dict(side=True),dict(normal_axis=2),
                    dict(detach=3.5),dict(velocity=float("nan")),dict(velocity=True)):
            with self.assertRaises(ValueError):
                wall(self.city,**bad)
