"""Compare the movement kernel with an independent decimal rational oracle."""
import itertools
import random
import unittest

from tools.pilot_sim import _hit
from tools.sweep_reference import sweep


class SweepComparison(unittest.TestCase):
    def compare(self, p, d, lo, hi):
        expected = sweep(p, d, lo, hi)
        actual = _hit(p, d, lo, hi)
        if expected is None:
            # Runtime stops at arrival even at the exact end of a step.
            if actual is None:
                return
            self.assertEqual(actual[0], 1)
            expected = sweep(p, tuple(v*2 for v in d), lo, hi)
            self.assertIsNotNone(expected)
            self.assertEqual(expected[0], .5)
        elif expected[1] is None:
            self.assertIsNone(actual)  # embedded starts have no entering face
            return
        else:
            self.assertIsNotNone(actual, (p,d,lo,hi))
            self.assertEqual(actual[0], expected[0])
        _, axis, normal = expected
        self.assertEqual(min(actual[1]), axis)
        self.assertEqual(actual[1][axis], (lo if normal < 0 else hi)[axis])
        for i, face in actual[1].items():
            self.assertAlmostEqual(p[i] + d[i]*actual[0], face, places=9)

    def test_boundary_lattice(self):
        for p in itertools.product((-2,-1,0,1,2), repeat=3):
            for d in itertools.product((-1,0,1), repeat=3):
                self.compare(p, d, (-1,)*3, (1,)*3)

    def test_seeded_quarter_unit_grid(self):
        r = random.Random(7901)
        for _ in range(4096):
            lo = tuple(r.randint(-8, 8)/4 for _ in range(3))
            hi = tuple(v+r.randint(1, 24)/4 for v in lo)
            p = tuple(r.randint(-16, 16)/4 for _ in range(3))
            d = tuple(r.randint(-36, 36)/4 for _ in range(3))
            self.compare(p, d, lo, hi)

    def test_fast_thin_walls(self):
        for i in range(3):
            for sign in (-1,1):
                d = [0]*3
                p = [0]*3
                d[i], p[i] = sign*1000000, -sign*100
                self.compare(p, d, (-0.0001,)*3, (0.0001,)*3)
