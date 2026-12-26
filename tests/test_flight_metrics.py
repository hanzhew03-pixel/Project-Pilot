"""Hand calculations and boundary checks for flight_metrics."""

import math
import unittest
from fractions import Fraction

from tools.flight_metrics import jump_metrics


class MetricsTestCase(unittest.TestCase):
    def assert_metrics_close(self, actual, expected):
        self.assertEqual(set(actual), set(expected))
        for name, expected_value in expected.items():
            self.assertTrue(
                math.isclose(
                    actual[name],
                    expected_value,
                    rel_tol=1e-12,
                    abs_tol=0.0,
                ),
                f"{name}: {actual[name]!r} != {expected_value!r}",
            )


class HandCalculationTests(MetricsTestCase):
    def test_level_landing(self):
        actual = jump_metrics(10.0, 20.0)
        expected = {
            "apex_movement": 520.0,
            "t_apex": 2.0,
            "t_land": 4.0,
            "impact_speed": 20.0,
        }
        self.assert_metrics_close(actual, expected)

    def test_lower_landing_with_rational_inputs(self):
        # z(t)=2t-t^2/2: apex z=1, landing z=-3, landing velocity=-4.
        actual = jump_metrics(Fraction(2), Fraction(2), Fraction(3))
        expected = {
            "apex_movement": 260.0,
            "t_apex": 1.0,
            "t_land": 3.0,
            "impact_speed": 4.0,
        }
        self.assert_metrics_close(actual, expected)

    def test_fractional_gravity(self):
        actual = jump_metrics(9.8, 14.0)
        expected = {
            "apex_movement": 371.42857142857144,
            "t_apex": 1.4285714285714286,
            "t_land": 2.857142857142857,
            "impact_speed": 14.0,
        }
        self.assert_metrics_close(actual, expected)


class BoundaryTests(MetricsTestCase):
    def test_default_drop_matches_explicit_zero(self):
        level = jump_metrics(10.0, 20.0)
        self.assertEqual(level, jump_metrics(10.0, 20.0, 0.0))
        self.assertEqual(level, jump_metrics(10.0, 20.0, -0.0))

    def test_tiny_positive_drop_is_accepted(self):
        actual = jump_metrics(2.0, 2.0, 1e-12)
        self.assertGreater(actual["t_land"], 2.0)
        self.assertGreater(actual["impact_speed"], 2.0)
        self.assertTrue(all(math.isfinite(v) for v in actual.values()))

    def test_large_finite_inputs_avoid_intermediate_overflow(self):
        actual = jump_metrics(1e308, 1e308, 1e308)
        expected = {
            "apex_movement": 260.0,
            "t_apex": 1.0,
            "t_land": 2.732050807568877,
            "impact_speed": 1.732050807568877e308,
        }
        self.assert_metrics_close(actual, expected)

    def test_small_finite_inputs_avoid_intermediate_underflow(self):
        actual = jump_metrics(1e-308, 1e-308, 1e-308)
        expected = {
            "apex_movement": 260.0,
            "t_apex": 1.0,
            "t_land": 2.732050807568877,
            "impact_speed": 1.732050807568877e-308,
        }
        self.assert_metrics_close(actual, expected)


class ValidationTests(unittest.TestCase):
    def test_rejects_nonpositive_g(self):
        for g in (0, -0.0, -1.0):
            with self.subTest(g=g), self.assertRaises(ValueError):
                jump_metrics(g, 20.0)

    def test_rejects_nonpositive_v0(self):
        for v0 in (0, -0.0, -1.0):
            with self.subTest(v0=v0), self.assertRaises(ValueError):
                jump_metrics(10.0, v0)

    def test_rejects_negative_drop(self):
        for drop in (-1e-12, -1.0):
            with self.subTest(drop=drop), self.assertRaises(ValueError):
                jump_metrics(10.0, 20.0, drop)

    def test_rejects_nonfinite_inputs(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            cases = (
                (value, 20.0, 0.0),
                (10.0, value, 0.0),
                (10.0, 20.0, value),
            )
            for arguments in cases:
                with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                    jump_metrics(*arguments)

    def test_rejects_bool_for_every_argument(self):
        cases = (
            (True, 20.0, 0.0),
            (False, 20.0, 0.0),
            (10.0, True, 0.0),
            (10.0, False, 0.0),
            (10.0, 20.0, True),
            (10.0, 20.0, False),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments), self.assertRaises(TypeError):
                jump_metrics(*arguments)

    def test_rejects_non_real_inputs(self):
        cases = (
            ("10", 20.0, 0.0),
            (10.0, "20", 0.0),
            (10.0, 20.0, "0"),
            (None, 20.0, 0.0),
            (10.0, None, 0.0),
            (10.0, 20.0, None),
            (1 + 0j, 20.0, 0.0),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments), self.assertRaises(TypeError):
                jump_metrics(*arguments)

    def test_rejects_unrepresentable_integer(self):
        with self.assertRaises(ValueError):
            jump_metrics(10 ** 1000, 1.0)

    def test_rejects_overflowing_results(self):
        with self.assertRaises(OverflowError):
            jump_metrics(1e-300, 1e300)


if __name__ == "__main__":
    unittest.main()
