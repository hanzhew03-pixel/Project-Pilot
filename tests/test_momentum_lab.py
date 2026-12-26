from dataclasses import replace
import unittest

from tools.momentum_lab import Map,chain,slide,wall,PUBLIC,fixture,PULSE
from tools.pilot_sim import Action
from tools.roof_drill import PROFILES


class MomentumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=Map()

    def test_wall_range(self):
        self.assertFalse(wall(self.c,179)["events"])
        for v in (180,240,319,320,350):
            result=wall(self.c,v)
            self.assertEqual(result["touch_ticks"],54)
            for t,speed in enumerate(result["speeds"][:55]):
                self.assertAlmostEqual(speed,max(v,min(320,v+6*t)))

    def test_four_directions_and_kick_order(self):
        for side in (-1,1):
            for sign in (-1,1):
                for t in (1,7,14,54):
                    r=wall(self.c,240,side,sign,t)
                    self.assertEqual(r["kick_velocity"],
                                     (sign*min(240+6*t,320),side*175,327.5))
                    self.assertEqual(r["events"][-2:],[(t,"wall_jump"),(t,"wall_end")])

    def test_threshold_entry_is_not_charged_twice(self):
        for v in (265.,265.001,265.74,265.75):
            result=slide(self.c,v)
            self.assertGreater(result["active_ticks"],1)
            self.assertAlmostEqual(result["speeds"][2],v-1.5)
        for v in (260,264.999):
            self.assertEqual(slide(self.c,v)["active_ticks"],0)

    def test_threshold_exit(self):
        r=slide(self.c,300)
        self.assertEqual(r["active_ticks"],180)
        self.assertEqual(r["speeds"][180],165)
        self.assertEqual(r["exit_speed"],164.25)

    def test_same_tick_jump(self):
        env=fixture(self.c,(-1050,-1260,0),(265,0,0),PUBLIC)
        state=env.step(Action(jump=True,crouch=True))
        self.assertEqual(state.events,("slide_jump","jump"))
        self.assertFalse(state.sliding)
        self.assertEqual(state.speed,264.25)
        for _ in range(10):
            self.assertFalse(env.step(Action(jump=True,crouch=True)).events)

    def test_wait_and_drag(self):
        for delay in (0,1,3,6):
            r=chain(self.c,delay)
            for row in r["transfers"]:
                self.assertTrue(row["slide"])
                self.assertEqual(row["at"]-row["arrival"],1+delay)
                self.assertAlmostEqual(row["landing"]-row["takeoff"],.75*(1+delay))
        self.assertFalse(chain(self.c,12)["transfers"][-1]["slide"])

    def test_repeat_strafe(self):
        for p in PROFILES.values():
            r=chain(self.c,physics=p,repeat_strafe=True)["transfers"]
            self.assertTrue(all(a["takeoff"]<b["takeoff"] for a,b in zip(r,r[1:])))
            self.assertTrue(all(t["takeoff"]<430 for t in r))

    def test_hold_forward_control(self):
        r=chain(self.c,strafe=False,duck=False,hold_forward=True)
        self.assertEqual([x["takeoff"] for x in r["transfers"]],[260]*4)

    def test_isolated_hypotheses(self):
        p=replace(PUBLIC,wall_accel=180,wall_speed=270,slide_in=255,slide_drag=30)
        self.assertEqual(wall(self.c,physics=p)["speeds"][1],243)
        self.assertEqual(wall(self.c,physics=p)["speeds"][20],270)
        self.assertEqual(slide(self.c,260,p)["first"],259.5)
        self.assertEqual(slide(self.c,260)["active_ticks"],0)

    def test_invalid_configuration(self):
        for data in (dict(wall_speed=431),dict(wall_speed=0),dict(wall_accel=-1),
                     dict(slide_in=165),dict(slide_drag=float("nan")),
                     dict(slide_drag=-1),dict(slide_out=True),dict(slide_out=0)):
            with self.assertRaises(ValueError):
                replace(PUBLIC,**data)

    def test_first_slide_and_rearm(self):
        env=fixture(self.c,(-1050,-1260,0),(260,0,0),PULSE)
        s=env.step(Action(crouch=True))
        self.assertEqual(s.events,("slide_boost","slide_start"))
        self.assertEqual(s.speed,279.25)
        self.assertEqual(s.next_slide_boost,120)
        for _ in range(125):
            s=env.step(Action(crouch=True))
            self.assertNotIn("slide_boost",s.events)
        self.assertEqual(env.reset().next_slide_boost,0)

    def test_one_before_exact_and_after_cooldown(self):
        for t in (119,120,121):
            env=fixture(self.c,(-1050,-1260,0),(260,0,0),PULSE)
            env.state=replace(env.state,tick=t,next_slide_boost=120)
            s=env.step(Action(crouch=True,jump=True))
            self.assertEqual("slide_boost" in s.events,t>=120)
            self.assertEqual(s.speed,279.25 if t>=120 else 259.25)
            self.assertEqual(s.events[-2:],("slide_jump","jump"))

    def test_landing_consumes_boost_only_once(self):
        pulse=chain(self.c,physics=PULSE,strafe=False)["transfers"]
        self.assertEqual([r["boosted"] for r in pulse],[True,False,False,True])
        self.assertEqual([r["takeoff"] for r in pulse],[279.25,278.5,277.75,297.])
        self.assertTrue(all(r["slide"] for r in pulse))

    def test_jump_cancel_and_velocity_cap(self):
        env=fixture(self.c,(-1050,-1260,0),(426,0,0),PULSE)
        s=env.step(Action(crouch=True,jump=True))
        self.assertAlmostEqual(s.speed,429.25)
        self.assertFalse(s.sliding or s.landing_slide)
        self.assertFalse(env.step(Action(crouch=True,jump=True)).events)

    def test_inactive_default_and_bad_cooldown(self):
        self.assertEqual(PUBLIC.slide_boost,0)
        for kwargs in (dict(slide_cooldown_ticks=True),dict(slide_cooldown_ticks=-1),
                       dict(slide_boost=-.1),dict(slide_boost=float("inf"))):
            with self.assertRaises(ValueError):
                replace(PUBLIC,**kwargs)

    def test_delayed_boost_is_on_contact_not_jump(self):
        a=chain(self.c,3,physics=PULSE)["transfers"][0]
        self.assertEqual(a["boost_tick"],a["arrival"]+1)
        self.assertEqual(a["at"]-a["boost_tick"],3)
        self.assertAlmostEqual(a["takeoff"]-a["landing"],17)
