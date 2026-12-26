import unittest
from tools.wall_chain import run,PROFILES


class Transfer(unittest.TestCase):
    def test_clock_and_edges(self):
        trace=[]
        r=run(scene="isolated",trace=trace)
        self.assertEqual([(s.tick,s.events) for _,s in trace if s.events],[
            (33,("jump",)),(34,("wall_start",)),(44,("wall_jump","wall_end")),
            (101,("land","slide_start")),(103,("slide_jump","jump")),
            (157,("land","slide_start"))])
        self.assertEqual([s.tick for a,s in trace if a.jump],[33,44,103])
        self.assertEqual((r["run_speed"],r["tangent"],r["normal"]),(260,320,175))

    def test_free_coast(self):
        for profile in PROFILES:
            for detach in (35,65):
                for wait in (0,12):
                    r=run(profile,detach=detach,wait=wait,scene="isolated",assist=True)
                    self.assertEqual(r["hop"]-r["arrival"],1+wait)
                    self.assertAlmostEqual(r["kick"]-r["final"],(wait+1)*.75)
                    self.assertEqual((r["collision"],r["corrections"]),(0,0))
                    self.assertTrue(r["slide_jump"])

    def test_wall_acceleration(self):
        for side in (-1,1):
            for sign in (-1,1):
                early=run(side=side,sign=sign,detach=35,scene="isolated")
                late=run(side=side,sign=sign,detach=65,scene="isolated")
                self.assertLess(early["tangent"],late["tangent"])
                self.assertEqual(late["tangent"],320)
                self.assertEqual(early["normal"],175)

    def test_collision_then_friction(self):
        r=run(side=-1,wait=12)
        self.assertEqual(r["hits"],"94-x")
        self.assertEqual((r["incoming"],r["drag"],r["takeoff"]),(175,175,0))
        self.assertFalse(r["entry"])
        self.assertFalse(r["slide_jump"])
        self.assertAlmostEqual(r["collision"],r["kick"]-175)

    def test_ground_recovery_preserves_takeoff(self):
        t=[]
        r=run(side=-1,wait=12,trace=t,assist=True)
        self.assertEqual(r["corrections"],13)
        self.assertEqual((r["takeoff"],r["gain"]),(260,85))
        self.assertTrue(t[r["hop"]-1][0].jump)
        self.assertFalse(r["slide_jump"])
        self.assertAlmostEqual(r["kick"]+r["gain"]-r["drag"]-r["collision"],r["final"])

    def test_reject_invalid(self):
        for kw in (dict(side=0),dict(sign=True),dict(detach=34),dict(detach=66),
                   dict(wait=13),dict(wait=-1),dict(wait=1.)):
            with self.assertRaises(ValueError):
                run(**kw)
