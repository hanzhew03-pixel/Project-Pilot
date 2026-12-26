"""Unit tests using synthetic landing-session records."""

import unittest

from tools.landing_stats import summarize

_Z = 1.959963984540054


def _expected_wilson(successes: int, total: int) -> tuple[float, float]:
    z_squared = _Z * _Z
    proportion = successes / total
    denominator = 1.0 + z_squared / total
    center = (proportion + z_squared / (2.0 * total)) / denominator
    margin = (
        _Z
        * (
            proportion * (1.0 - proportion) / total
            + z_squared / (4.0 * total * total)
        )
        ** 0.5
        / denominator
    )
    return max(0.0, center - margin), min(1.0, center + margin)


class LandingStatsTests(unittest.TestCase):
    def test_empty_input_has_no_routes(self) -> None:
        self.assertEqual(summarize([]), {})

    def test_routes_are_summarized_independently(self) -> None:
        records = [
            (10, "canal", True, 120, 2),
            (11, "canal", False, 80, 1),
            (12, "canal", True, 100, 0),
            (13, "tower", False, 200, 3),
        ]

        result = summarize(records)
        canal = result["canal"]
        lower, upper = _expected_wilson(2, 3)
        self.assertEqual(canal["total"], 3)
        self.assertEqual(canal["successes"], 2)
        self.assertAlmostEqual(canal["wilson_lower"], lower, places=12)
        self.assertAlmostEqual(canal["wilson_upper"], upper, places=12)
        self.assertEqual(canal["successful_steps_median"], 110)
        self.assertEqual(canal["collisions_sum"], 3)

        tower = result["tower"]
        self.assertEqual(tower["total"], 1)
        self.assertEqual(tower["successes"], 0)
        self.assertIsNone(tower["successful_steps_median"])
        self.assertEqual(tower["collisions_sum"], 3)

    def test_wilson_bounds_at_zero_and_one_success(self) -> None:
        result = summarize(
            [
                (1, "complete", True, 40, 0),
                (2, "failed", False, 20, 2),
            ]
        )
        z_squared = _Z * _Z

        complete = result["complete"]
        self.assertAlmostEqual(complete["wilson_lower"], 1 / (1 + z_squared), places=12)
        self.assertAlmostEqual(complete["wilson_upper"], 1.0, places=12)
        self.assertEqual(complete["successful_steps_median"], 40)

        failed = result["failed"]
        self.assertAlmostEqual(failed["wilson_lower"], 0.0, places=12)
        self.assertAlmostEqual(failed["wilson_upper"], z_squared / (1 + z_squared), places=12)
        self.assertIsNone(failed["successful_steps_median"])

    def test_duplicate_session_route_pair_is_rejected(self) -> None:
        records = [
            (7, "canal", True, 20, 0),
            (7, "canal", False, 30, 1),
        ]
        with self.assertRaises(ValueError):
            summarize(records)

    def test_session_id_may_be_reused_on_another_route(self) -> None:
        result = summarize(
            [
                (7, "north", True, 10, 0),
                (7, "south", False, 20, 1),
            ]
        )
        self.assertEqual(set(result), {"north", "south"})
        self.assertEqual(result["north"]["total"], 1)
        self.assertEqual(result["south"]["total"], 1)

    def test_invalid_fields_are_rejected(self) -> None:
        cases = (
            ([(True, "route", True, 1, 0)], TypeError),
            ([(1.5, "route", True, 1, 0)], TypeError),
            ([(1, 7, True, 1, 0)], TypeError),
            ([(1, "route", 1, 1, 0)], TypeError),
            ([(1, "route", True, True, 0)], TypeError),
            ([(1, "route", True, 1, False)], TypeError),
            ([(1, "", True, 1, 0)], ValueError),
            ([(1, "route", True, 0, 0)], ValueError),
            ([(1, "route", True, 1, -1)], ValueError),
            ([(1, "route", True, 1)], ValueError),
        )
        for records, error_type in cases:
            with self.subTest(records=records):
                with self.assertRaises(error_type):
                    summarize(records)

    def test_input_is_not_modified(self) -> None:
        records = [
            (1, "route", True, 10, 0),
            (2, "route", False, 20, 1),
        ]
        snapshot = list(records)

        summarize(records)

        self.assertEqual(records, snapshot)


if __name__ == "__main__":
    unittest.main()
