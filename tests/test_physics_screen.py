import unittest

from tools.physics_screen import screen


class PhysicsScreenTests(unittest.TestCase):
    def test_public_against_ballistic_solution(self):
        result = screen()
        self.assertEqual(result["run_peak"], 260)
        self.assertEqual(result["stop_tick"], 13)
        self.assertEqual(result["jump_ticks"], 55)
        # Independent exact ballistic heights in forty-eighths of a unit.
        z = [(272 * n - 5 * n * n) / 48 for n in range(55)]
        self.assertAlmostEqual(result["apex"], max(z))
        worst = min(max(z[phase::7]) for phase in range(7))
        self.assertAlmostEqual(result["min_sampled_apex"], worst)
        self.assertAlmostEqual(result["gap_to_highest"], 2.1)
