from dataclasses import replace
from math import sqrt
from random import Random
import unittest
import xml.etree.ElementTree as ET

from tools.breakwater import Map, Spatial, compare
from tools.breakwater_plan import sculta,plan
from tools.parkour import _ray
from tools.urban_arena import Arena
from tools.pilot_sim import Action
from tools.motion_bench import maneuver,measure,PROFILES,REQUIRED


class BreakwaterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city=Map()

    def test_plan(self):
        self.assertEqual(len(self.city.trials),20)
        self.assertEqual(len(self.city.spatial.boxes),213)
        self.assertEqual(len(sculta(self.city).splitlines()),213)
        ET.fromstring(plan(self.city))

    def test_physics_all_profiles(self):
        for p in PROFILES.values():
            for k in REQUIRED:
                x=maneuver(k,p,scene=self.city)
                y=maneuver(k,p,scene=self.city,indexed=False)
                self.assertEqual(x,y)
                got=measure(k,x)
                ref=measure(k,maneuver(k,p))
                self.assertEqual(got["events"],ref["events"])
                for name in REQUIRED[k]:
                    self.assertAlmostEqual(got[name],ref[name],places=6)
                if k=="freefall":
                    self.assertAlmostEqual(got["duration"],sqrt(300/p.gravity))

    def test_wrong_scene(self):
        trial,_=self.city.trials["steps",True]
        with self.assertRaises(ValueError):
            Arena(trial,spatial=Spatial(trial.course.boxes[:-1]))

    def test_portals(self):
        for key in self.city.data["streets"]:
            for rev in (True,False):
                trial,yaw=self.city.trials[key,rev]
                for off in (0,55,-55,80,-80):
                    x,y,z=trial.course.spawn
                    s=replace(trial.course,spawn=(x+off,y,z))
                    goals=tuple((n,(a+off,b,c)) for n,(a,b,c) in trial.targets)
                    arena=Arena(replace(trial,course=s,targets=goals),spatial=self.city.spatial)
                    for _ in range(180):
                        state=arena.step(Action(forward=1,yaw_deg=yaw))
                        if state.end:
                            break
                    self.assertEqual(state.end,"finish" if abs(off)<58 else "")
                    if abs(off)>58:
                        self.assertLess(state.speed,1e-10)  # residual cos(90 degrees)
                        self.assertLess(abs(state.pos[1]-y),40)

    def test_reference(self):
        self.assertEqual(compare(self.city,"b11_arcade",True).end,"finish")

    def test_ray_candidates(self):
        r=Random(147)
        index=self.city.spatial
        for _ in range(180):
            x,y,z=[r.randrange(-10,18)*128 for _ in range(3)]
            origin=(x,y,z)
            visible=index.visible(origin)
            for d in [(1,0,0),(0,-1,0),(-.6,.8,0),(0,0,-1)]:
                self.assertEqual(_ray(origin,d,index.boxes),_ray(origin,d,visible))

    def test_empty_cache_boundary(self):
        index=self.city.spatial
        for i in range(-15,24):
            for delta in (-1e-7,0,1e-7):
                p=(i*128+delta,0,0)
                for actual,full in zip(index.near(p),index.hulls):
                    for lo,hi in full:
                        if lo[0]<=p[0]+8 and hi[0]>=p[0]-8 and lo[1]<=8 and hi[1]>=-8:
                            self.assertIn((lo,hi),actual)

    def test_course_reset(self):
        a,yaw=self.city.runner("spiral")
        b,_=self.city.runner("spiral")
        self.assertIs(a.env.spatial,b.env.spatial)
        r=a.reset(yaw)
        from tools.parkour import Keys
        a.step(Keys(w=True,jump=True))
        self.assertEqual(b.env.state.tick,0)
        self.assertEqual(r,a.reset(yaw))
