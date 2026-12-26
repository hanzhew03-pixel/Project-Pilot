import unittest

from tools.parkour import Keys, guide
from tools.roof_curriculum import courses, run
from tools.roof_stress import Scenario, play, panel, DelayedGuide


class DelayTests(unittest.TestCase):
    def setUp(self):
        self.line = courses()[0]
        self.trial = self.line.trial()

    def test_reject_bad_timing(self):
        for case in [(7, 0, 1, 0), (20, 3, 1, 0), (20, -1, 0, 0),
                     (30, 0, 61, 0), (60, 0, True, 0), (10, 0, 0, 181)]:
            with self.assertRaises(ValueError):
                Scenario(*case)

    def test_baseline_equivalence(self):
        for rate in (10, 20, 30, 60):
            case = Scenario(rate, 0, 0, 0)
            result = play(self.trial, case)
            base = run(self.line, rate=rate)
            for k in ("end", "ticks", "gates", "events"):
                self.assertEqual(result[k], base[k])
            self.assertEqual(result["requests"], result["applied"])

    def test_apply_after_delay(self):
        case = Scenario(20, 2, 4, 0)
        r = play(self.trial, case, policy=lambda _: Keys(w=True), record=True)
        self.assertEqual(r["end"], "fall")
        self.assertEqual(next(f[0] for f in r["trace"] if f[2]), 6)
        self.assertTrue(all(not f[2] for f in r["trace"] if f[0] < 6))
        self.assertEqual(r["ticks"], run(self.line, policy=lambda _: Keys(w=True))["ticks"] + 6)

    def test_calls_and_replay(self):
        calls = []
        def policy(obs):
            calls.append(1)
            return guide(obs)
        c = Scenario(20, 1, 2, 7)
        first = play(self.trial, c, policy=policy, record=True)
        self.assertEqual(first["requests"], len(calls))
        self.assertEqual(first, play(self.trial, c, record=True))
        self.assertEqual(len(calls), len(range(c.phase, first["ticks"], 3)))

    def test_panel(self):
        data = panel(20, 0, 0, subset=[self.line])
        self.assertEqual((data["n"], data["outcomes"]), (6, {"finish": 6}))
        self.assertIsNone(data["first_failure"])
        with self.assertRaises(ValueError):
            panel(20, 0, 0, phases=(0, 0))

    def test_compensation_uses_only_outstanding_ticks(self):
        for delay in (0, 1, 2, 3, 4, 7, 12):
            controller = DelayedGuide(Scenario(20, 0, delay, 0))
            obs = dict(goal=(10, 10, 0), velocity=(0, 0, 0), can_stand=True,
                       high=100, low=100, floor=0, grounded=True)
            self.assertEqual(controller(obs).yaw, 1)
            self.assertEqual(sum(controller.turns), 6*min(delay, 3))
            controller(obs)
            self.assertEqual(sum(controller.turns), 6*min(delay, 6))

    def test_compensation_determinism_and_held_input(self):
        for delay in (1, 5, 9, 12):
            case = Scenario(20, 1, delay, -30)
            def run_one():
                return play(self.trial, case, policy=DelayedGuide, record=True)
            a = run_one()
            self.assertEqual(a, run_one())
            self.assertEqual(a["end"], "finish")
            self.assertEqual(next(x[0] for x in a["trace"] if x[4]), delay+1)
