import unittest
from tools.physics_confidence import lower95


class ConfidenceTests(unittest.TestCase):
    def test_all_pass(self):
        self.assertAlmostEqual(lower95(3, 3)**3, .05)
        self.assertLess(lower95(58, 58), .95)
        self.assertGreater(lower95(59, 59), .95)

    def test_both_tails(self):
        self.assertEqual(lower95(0, 12), 0)
        self.assertAlmostEqual(lower95(1, 10), 1 - .95**.1)
        p = lower95(9, 10)
        self.assertAlmostEqual(10*p**9*(1-p) + p**10, .05)
        self.assertLess(lower95(95, 100), .95)

    def test_invalid(self):
        for args in [(0, 0), (3, 2), (-1, 5), (True, 4), (2, 2.5)]:
            with self.assertRaises(ValueError):
                lower95(*args)
