import math
import unittest

from motion import velocity


CFG = {
    "sv_friction": 4.0,
    "stopspeed": 100.0,
    "accel": 500.0,
    "wall_decay": 2.0,
}


class VelocityTests(unittest.TestCase):
    def assertRate(self, actual, expected):
        self.assertGreaterEqual(actual, 0.0)
        self.assertAlmostEqual(actual, expected)

    def test_accel_is_bounded_and_clamped(self):
        self.assertRate(velocity(10.0, 300.0, 0.1, CFG), 60.0)
        self.assertRate(velocity(300.0, 100.0, 0.1, CFG), 250.0)
        self.assertRate(velocity(10.0, 20.0, 1.0, CFG), 20.0)
        self.assertRate(velocity(20.0, 10.0, 1.0, CFG), 10.0)

    def test_zero_wish_friction_and_nonnegative_boundary(self):
        self.assertRate(velocity(200.0, 0.0, 0.1, CFG), 120.0)
        self.assertRate(velocity(50.0, 0.0, 0.1, CFG), 10.0)
        self.assertRate(velocity(10.0, 0.0, 1.0, CFG), 0.0)
        self.assertRate(velocity(0.0, 0.0, 0.1, CFG), 0.0)

    def test_wish_switch_and_zero_time(self):
        self.assertRate(velocity(200.0, 0.0, 0.0, CFG), 200.0)
        self.assertRate(velocity(200.0, 0.001, 0.0, CFG), 200.0)
        self.assertRate(velocity(200.0, 1.0, 0.1, CFG), 150.0)

    def test_wall_exponential_takes_priority(self):
        self.assertRate(velocity(200.0, 20.0, 0.5, CFG, wall=True),
                       20.0 + 180.0 * math.exp(-1.0))
        self.assertRate(velocity(200.0, 0.0, 0.5, CFG, wall=True),
                       200.0 * math.exp(-1.0))
        self.assertRate(velocity(20.0, 100.0, 0.0, CFG, wall=True), 20.0)


if __name__ == "__main__":
    unittest.main()
