import unittest
from dataclasses import replace
from itertools import product
from math import hypot
from tools.momentum_lab import fixture,wall
from tools.wall_chain import scenes
from tools.pilot_sim import Action
from tools.roof_drill import CANDIDATE
from tools.urban_arena import Arena,_contact


class KickOptions(unittest.TestCase):
    def setUp(self):
        self.scene=scenes()["city"]
        self.p=replace(CANDIDATE,kick_normal=205,kick_vertical=230,
                       horizontal_cap=500,held_kick_min=150)

    def test_orthogonal_faces(self):
        for axis,side,sign in product((0,1),(-1,1),(-1,1)):
            r=wall(self.scene,429,side,sign,1,self.p,axis)
            v=r["kick_velocity"]
            self.assertAlmostEqual(v[axis]*side,205)
            self.assertAlmostEqual(v[1-axis]*sign,429)
            self.assertAlmostEqual(v[2],220)

    def test_clip_both_components(self):
        v=wall(self.scene,490,1,1,1,self.p)["kick_velocity"]
        self.assertAlmostEqual(hypot(*v[:2]),500)
        self.assertAlmostEqual(v[0]/v[1],490/205)
        self.assertLess(v[1],205)

    def test_cannot_enter_below_minimum(self):
        r=wall(self.scene,160,1,1,1,self.p)
        self.assertIsNone(r["kick_velocity"])
        self.assertEqual(r["touch_ticks"],0)

    def test_not_an_automatic_kick(self):
        for action in (Action(1),Action(-1,jump=True),Action(1,jump=True,crouch=True)):
            env=fixture(self.scene,(1250,201,100),(160,0,0),self.p)
            face=_contact(env.state.pos,env.hulls[0])
            env.state=replace(env.state,wall=face,used_wall=face,wall_ticks=1)
            s=env.step(action)
            self.assertNotIn("wall_jump",s.events)
            self.assertIsNone(s.wall)

    def test_cap_checks_broadphase(self):
        env=fixture(self.scene,(1250,201,100),(200,0,0),self.p)
        class Narrow:
            reach=8
            boxes=self.scene.spatial.boxes
        with self.assertRaises(ValueError):
            Arena(env.trial,physics=self.p,spatial=Narrow())

    def test_validation(self):
        for key,bad in (("kick_normal",431),("kick_vertical",0),("horizontal_cap",721),
                        ("horizontal_cap",429),("held_kick_min",181),("held_kick_min",0)):
            for v in (bad,True,float("nan"),float("inf")):
                with self.assertRaises(ValueError):
                    replace(CANDIDATE,**{key:v})
