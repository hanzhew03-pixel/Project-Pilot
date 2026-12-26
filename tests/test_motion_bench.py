import unittest
from dataclasses import replace
from math import sqrt

from tools.motion_bench import maneuver, measure, suite, PROFILES, REQUIRED, DT

PUBLIC = PROFILES["public"]


class BenchTests(unittest.TestCase):
    def test_all_profiles_and_keys(self):
        for p in PROFILES.values():
            report = suite(p)
            self.assertEqual(set(report),set(REQUIRED))
            for k in REQUIRED:
                self.assertEqual(set(report[k]), {*REQUIRED[k],"events"})

    def test_analytic_vertical(self):
        for p in PROFILES.values():
            g,v = p.gravity,p.ground_takeoff
            fall = measure("freefall", maneuver("freefall", p))
            jump = measure("jump", maneuver("jump", p))
            self.assertAlmostEqual(fall["gravity"],g)
            self.assertAlmostEqual(fall["duration"], sqrt(300/g))
            self.assertAlmostEqual(fall["impact_speed"],sqrt(300*g))
            self.assertAlmostEqual(jump["launch_speed"],v)
            self.assertAlmostEqual(jump["duration"], 2*v/g)
            self.assertLessEqual(abs(jump["apex"]-v*v/(2*g)),g*DT**2/8+1e-9)

    def test_impulse_not_reset_speed(self):
        for p in PROFILES.values():
            d = measure("double_jump", maneuver("double_jump",p))
            self.assertAlmostEqual(d["second_impulse"],340-(p.ground_takeoff-.4*p.gravity))
            self.assertEqual(d["events"], ["jump","double","ground"])

    def test_break_before_contact_and_travel(self):
        trace = maneuver("collision", PUBLIC)
        c = measure("collision",trace)
        self.assertAlmostEqual(c["contact_time"],100/260)
        self.assertLess(c["contact_time"],trace[-1].tick*DT)
        self.assertEqual(c["travel"],100)
        self.assertEqual(c["tangential_speed"],0)

    def test_discrete_ground(self):
        r = suite(PUBLIC)
        self.assertEqual(r["sprint"]["speed"],260)
        self.assertAlmostEqual(r["sprint"]["distance"],234)
        self.assertAlmostEqual(r["brake"]["stop_time"],13/60)
        self.assertAlmostEqual(r["brake"]["stop_distance"],26)
        self.assertAlmostEqual(r["slide"]["duration"],181/60)
        self.assertAlmostEqual(r["slide"]["distance"],sum(300-.75*i for i in range(1,182))/60)

    def test_wall_direction(self):
        r = suite(PUBLIC)
        self.assertAlmostEqual(r["wall_run"]["duration"],.9)
        self.assertAlmostEqual(r["wall_run"]["height_change"],.5*.2*750*.9**2)
        self.assertAlmostEqual(r["wall_kick"]["outward_speed"],175)
        self.assertAlmostEqual(r["wall_kick"]["upward_speed"],340)
        x = maneuver("wall_kick",PUBLIC)
        x[7] = replace(x[7],vel=(276,175,x[7].vel[2]))
        with self.assertRaises(ValueError):
            measure("wall_kick",x)

    def test_air_turn(self):
        r = measure("air_turn",maneuver("air_turn",PUBLIC))
        self.assertAlmostEqual(r["exit_speed"],sqrt(240**2+90**2))
        self.assertGreater(r["lateral_distance"],0)
        self.assertAlmostEqual(r["turn_degrees"],20.55604521958)

    def test_reject_frames(self):
        for k in REQUIRED:
            x = maneuver(k,PUBLIC)
            for bad in (x[:-1], x[:2]+x[3:], x[:2]+x[1:]):
                with self.subTest(k=k), self.assertRaises(ValueError):
                    measure(k,bad)
            x[1] = replace(x[1],pos=(0,0,float("nan")))
            with self.assertRaises(ValueError):
                measure(k,x)

    def test_reject_event_order(self):
        x = maneuver("wall_kick",PUBLIC)
        x[7] = replace(x[7],events=x[7].events[::-1])
        with self.assertRaises(ValueError):
            measure("wall_kick",x)

    def test_reject_ballistic_discontinuity(self):
        for i in (1,12,25,33):
            x = maneuver("double_jump",PUBLIC)
            x[i] = replace(x[i],pos=(0,0,x[i].pos[2]+1))
            with self.assertRaises(ValueError):
                measure("double_jump",x)
