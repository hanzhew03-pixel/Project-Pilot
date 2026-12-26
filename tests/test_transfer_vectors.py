"""Run the reviewed subset of six independent synthetic challenges on Breakwater."""
import json
from math import hypot, floor, sin, radians
from pathlib import Path
import unittest

from tools.breakwater import Map
from tools.contact_sampling import analyze
from tools.momentum_lab import fixture, PULSE
from tools.pilot_sim import Action, _blocked
from tools.urban_arena import PUBLIC
from tools.wall_approach import approach


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()
        cls.data=json.loads(Path(__file__).with_name("transfer_vectors.json").read_bytes())

    def test_complementary_angle(self):
        for theta,sign,tangent,starts,after in self.data["wall"]:
            # Vector angle from the inward normal, runner angle from tangent.
            self.assertAlmostEqual(sign*260*sin(radians(theta)),tangent,places=4)
            run=approach(self.scene,90-theta,direction=sign,record=True)
            t=run["contact_tick"]
            self.assertAlmostEqual(sign*run["contact_speed"],tangent,places=4)
            self.assertEqual(run["start_tick"] is not None,starts)
            self.assertAlmostEqual(sign*run["trace"][t+1][0],after,places=4)

    def test_slide_exit_equality(self):
        for v0,press in self.data["slide"]:
            runner=fixture(self.scene,(-1050,-1260,0),(v0,0,0),PUBLIC)
            last=floor((v0-165)/.75)
            for i in range(240):
                s=runner.step(Action(crouch=True,jump=i==press))
                can_slide=v0>=265 and i<=last
                if i==press:
                    self.assertEqual("slide_jump" in s.events,can_slide)
                    self.assertFalse(s.sliding)
                    break
                self.assertEqual(s.sliding,can_slide and i<last)
                if not s.sliding:
                    break
            else:
                self.fail("missing slide termination")

    def test_single_tick_pulses(self):
        # The nominal 13/14 contact and first gain are adjacent single-tick pulses.
        run=dict(trace=[(260.,i==14) for i in range(26)],contact_tick=13,
                 contact_speed=260.,start_tick=14)
        phases=analyze(run,(6,7))
        for phase,miss_contact,miss_gain in self.data["sampling"]:
            row=phases[phase]
            self.assertEqual(not row["contact_sample"],miss_contact)
            self.assertEqual(row["first_wall"] is None,miss_gain)

    def test_horizontal_pulse_only(self):
        for ticks in self.data["cooldown"]:
            a=fixture(self.scene,(-1050,-1260,0),(260,0,0),PULSE)
            from dataclasses import replace
            a.state=replace(a.state,tick=ticks,next_slide_boost=120,sliding=ticks==200)
            s=a.step(Action(crouch=True,jump=True))
            expect=ticks in (120,121)
            self.assertEqual("slide_boost" in s.events,expect)
            self.assertAlmostEqual(s.speed,259.25+20*expect)
            self.assertEqual(s.vel[2],327.5)

    def test_projection_and_speed_are_distinct(self):
        for v,move in self.data["air"]+[[[429.99,0,4],[0,1]]]:
            x,y,z=v
            mag=hypot(*move)
            u,w=(a/max(1.,mag) for a in move)
            env=fixture(self.scene,(-1050,-1260,100),tuple(v),PUBLIC)
            s=env.step(Action(forward=u,right=w))
            gain=min(500/60,max(0,90-u*x-w*y))
            x,y=x+u*gain,y+w*gain
            scale=min(1.,430/hypot(x,y))
            self.assertAlmostEqual(s.vel[0],x*scale)
            self.assertAlmostEqual(s.vel[1],y*scale)
            self.assertAlmostEqual(s.vel[2],z-750/60)
            self.assertLessEqual(s.speed,430+1e-10)

    def test_passage_clearance(self):
        for key in self.scene.data["streets"]:
            x,y=self.scene.data["buildings"][key]["center"]
            for dx,z,margin in self.data["corridor"]:
                self.assertAlmostEqual(min(58-abs(dx),z,40-z),margin)
                p=(x+dx,y,z)
                near=self.scene.spatial.near(p)[0]
                self.assertEqual(_blocked(p,near),margin<0)
                self.assertEqual(_blocked(p,self.scene.spatial.hulls[0]),margin<0)
