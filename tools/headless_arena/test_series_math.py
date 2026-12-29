import math
import unittest
from series_math import spans, world_axis

class WorldAxisTests(unittest.TestCase):
    def test_known_values(self):
        cases = ((0, 2, 0, (1.0, 0.0)), (90, 0, 2, (1.0, 0.0)),
                 (180, 1, 0, (-1.0, 0.0)), (0, 3, 4, (0.6, -0.8)),
                 (-90, 1, 0, (0.0, -1.0)))
        for yaw, f, r, expected in cases:
            with self.subTest(yaw=yaw, f=f, r=r):
                actual = world_axis(yaw, f, r)
                self.assertIsInstance(actual, tuple)
                self.assertTrue(all(isinstance(v, float) for v in actual))
                self.assertAlmostEqual(actual[0], expected[0])
                self.assertAlmostEqual(actual[1], expected[1])

    def test_normalization(self):
        for args in ((37, -2, 3), (123, 0.25, -4.5), (-271, 2, 2)):
            with self.subTest(args=args):
                self.assertAlmostEqual(math.hypot(*world_axis(*args)), 1.0)

    def test_zero_vector(self):
        for args in ((0, 0.0, 0.0), (45, 0, 0), (23, -0.0, 0.0)):
            with self.subTest(args=args):
                self.assertEqual(world_axis(*args), (0.0, 0.0))

    def test_nonfinite_values(self):
        cases = ((math.nan, 1, 0), (math.inf, 1, 0), (-math.inf, 1, 0),
                 (0, math.nan, 1), (0, math.inf, 0), (0, -math.inf, 0),
                 (0, 1, math.nan), (0, 0, math.inf), (0, 0, -math.inf))
        for args in cases:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    world_axis(*args)

class SpansTests(unittest.TestCase):
    def test_valid_spans(self):
        self.assertEqual(spans(1, [0]), [(0, 1)])
        self.assertEqual(spans(7, [0, 2, 5]), [(0, 2), (2, 5), (5, 7)])
        self.assertEqual(spans(4, [0, 1, 2, 3]),
                         [(0, 1), (1, 2), (2, 3), (3, 4)])

    def test_invalid_counts(self):
        for n in (0, -1, False, True, 2.0, '2', None):
            with self.assertRaises(ValueError): spans(n, [0])

    def test_invalid_starts(self):
        cases = ([], [1], [-1], [False], [0, True], [0, 0],
                 [0, 2, 1], [0, 1.0], ['0'], [0, 4], (0,), None)
        for starts in cases:
            with self.assertRaises(ValueError): spans(4, starts)

if __name__ == '__main__':
    unittest.main()