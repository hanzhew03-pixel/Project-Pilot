import unittest
from itertools import combinations

from tools.long_course import LEVELS, SPLITS, STARTS, attempt, build, start
from tools.parkour import guide
from tools.route_course import evaluate


class LongCourseTests(unittest.TestCase):
    def test_splits_and_geometry(self):
        for a, b in combinations(SPLITS.values(), 2):
            self.assertTrue(set(a).isdisjoint(b))
        for level, legs in LEVELS.items():
            t = build(level, 2)
            self.assertEqual(t, build(level, 2))
            self.assertNotEqual(t, build(level, 3))
            self.assertEqual(len(t.landings), 2 * legs)
            self.assertEqual(len(t.course.boxes), 3 * legs)
        back = build("switchback", 300)
        self.assertLess(back.targets[5][1][0], back.targets[3][1][0])

    def test_reachable_and_ordered(self):
        for level, seed in (("terrace", 0), ("viaduct", 100), ("switchback", 300)):
            t = build(level, seed)
            for yaw, speed in STARTS:
                with self.subTest(level=level, yaw=yaw):
                    r = attempt(t, guide, yaw, speed)
                    self.assertEqual(r["end"], "finish", r)
                    self.assertEqual(r["gates"], len(t.targets))
                    self.assertIsNone(r["next_gate"])

    def test_extended_scoring_is_opt_in(self):
        trial = build("switchback", 301)
        names = tuple(k for k, _ in trial.targets)
        with self.assertRaises(ValueError):
            evaluate(names, (), limit_s=45)
        wrong = [(1, names[1]), (2, names[0]), (3, names[0])]
        self.assertEqual(evaluate(names, wrong, limit_s=45, extended=True).completed, 1)
        sim = start(trial, 30, 260)
        self.assertEqual(sim.observe()["speed"], 260)
        self.assertEqual(sim.env.result().total, 12)
        self.assertEqual(sim.reset()["speed"], 0)
