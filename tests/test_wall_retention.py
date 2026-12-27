import unittest
from math import exp
from dataclasses import replace
from tools.wall_chain import scenes
from tools.urban_arena import _contact
from tools.momentum_lab import wall,fixture
from tools.pilot_sim import Action
from tools.roof_drill import CANDIDATE


P=replace(CANDIDATE,wall_speed=380,wall_decay=4.,wall_limit=90,wall_entry_ticks=7)


def held(speed=200,vz=0,ticks=1,p=P):
    env=fixture(scenes()["isolated"],(1250,201,100),(speed,0,vz),p)
    face=_contact(env.state.pos,env.hulls[0])
    env.state=replace(env.state,wall=face,used_wall=face,wall_ticks=ticks)
    return env


class Retain(unittest.TestCase):
    def test_neutral_and_resume(self):
        env=held()
        for i in range(30):
            s=env.step(Action())
            self.assertIsNotNone(s.wall)
            self.assertAlmostEqual(s.speed,200*exp(-4*(i+1)/60))
        a=env.step(Action(forward=1))
        self.assertGreater(a.speed,s.speed)
        self.assertIsNotNone(a.wall)
        self.assertNotIn("wall_start",a.events)

    def test_fresh_contact_unchanged(self):
        env=fixture(scenes()["isolated"],(1250,201,100),(12,0,0),P)
        self.assertIsNone(env.step(Action(1)).wall)
        self.assertIsNone(held(p=CANDIDATE).step(Action()).wall)

    def test_reverse_and_outward(self):
        for a in (Action(-1),Action(1,1),Action(crouch=True)):
            self.assertIn("wall_end",held().step(a).events)

    def test_timeout(self):
        env=held(ticks=89)
        self.assertEqual(env.step(Action()).wall_ticks,90)
        self.assertIn("wall_end",env.step(Action(1)).events)
        self.assertIsNone(env.step(Action(1)).wall)

    def test_entry_gravity_boundary(self):
        early=held(vz=200,ticks=6).step(Action())
        late=held(vz=200,ticks=7).step(Action())
        self.assertAlmostEqual(early.vel[2],200-800/60)
        self.assertAlmostEqual(late.vel[2],200-432/60)
        kick=held(vz=200,ticks=6).step(Action(1,jump=True))
        self.assertEqual(kick.vel[2],330)
        self.assertIn("wall_jump",kick.events)

    def test_downward_recovery(self):
        self.assertLess(held(vz=-85).step(Action()).vel[2],-85)
        state=held(vz=-85).step(Action(1))
        self.assertLess(state.vel[2],-60)
        self.assertGreater(state.vel[2],-85)

    def test_analytic_kick(self):
        for sign in (-1,1):
            r=wall(scenes()["isolated"],230,1,sign,20,P)
            self.assertAlmostEqual(r["kick_velocity"][0]*sign,380-150*exp(-4*20/60))

    def test_validation(self):
        for key,x in (("wall_decay",-1),("wall_decay",float("nan")),("wall_limit",0),
                      ("wall_limit",181),("wall_entry_ticks",91),("wall_entry_ticks",True)):
            with self.assertRaises(ValueError):
                replace(P,**{key:x})
