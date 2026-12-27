from dataclasses import replace
from unittest import TestCase
from tools.momentum_lab import fixture
from tools.pilot_sim import Action
from tools.urban_arena import PUBLIC
from tools.wall_chain import scenes


def step(rate,v=(0,0,0),action=Action(forward=1),z=0):
    p=replace(PUBLIC,straight_accel=rate)
    env=fixture(scenes()["isolated"],(0,0,z),v,p)
    return env.step(action)


class Accel(TestCase):
    def test_rest_and_cap(self):
        self.assertEqual(PUBLIC.straight_accel,1200)
        self.assertEqual(step(1200).speed,20)
        self.assertEqual(step(3000).speed,50)
        self.assertEqual(step(3000,(230,0,0)).speed,260)
        self.assertEqual(step(3000,(260,0,0)).speed,260)

    def test_direction(self):
        for deg in (90,135,-90,180):
            a=Action(forward=1,yaw_deg=deg)
            first=step(3000,action=a)
            self.assertAlmostEqual(first.speed,50)
            self.assertAlmostEqual(step(3000,first.vel,a).speed,100)
        self.assertAlmostEqual(step(3000,action=Action(forward=1,right=1)).speed,50)

    def test_no_change_other_modes(self):
        for v,a in [((-40,0,0),Action(forward=1)),((0,40,0),Action(forward=1)),
                    ((290,0,0),Action(forward=1)),((100,0,0),Action()),
                    ((0,0,0),Action(forward=1,crouch=True)),
                    ((0,0,0),Action(forward=1,jump=True)),((0,0,0),Action(forward=.5))]:
            self.assertEqual(step(3000,v,a),step(1200,v,a))
        self.assertEqual(step(3000,z=50),step(1200,z=50))

    def test_invalid_acceleration(self):
        for v in (True,None,0,-1,5001,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                replace(PUBLIC,straight_accel=v)
