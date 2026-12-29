import math, unittest
from curve import distance_at_speed

class CurveTests(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(distance_at_speed(0, 2, 2), 0)
    def test_integer_steps(self):
        # dt=1/2; speeds 1,2,3,4 give (1+2+3+4)/2=5.
        self.assertEqual(distance_at_speed(4, 2, 2), 5)
    def test_fractional_step(self):
        # dt=1/2: 2*(1/2) + 3*(1/4) = 7/4.
        self.assertEqual(distance_at_speed(3, 4, 2), 1.75)
    def test_invalid_values(self):
        cases = [
            (-1, 1, 1), (1, 0, 1), (1, -1, 1), (1, 1, 0), (1, 1, -1),
            (math.nan, 1, 1), (math.inf, 1, 1), (-math.inf, 1, 1),
            (1, math.nan, 1), (1, math.inf, 1), (1, -math.inf, 1),
            (1, 1, math.nan), (1, 1, math.inf), (1, 1, -math.inf),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                distance_at_speed(*args)

if __name__ == "__main__": unittest.main()