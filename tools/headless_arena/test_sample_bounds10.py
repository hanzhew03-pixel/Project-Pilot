"""Unit tests for sample_bounds10.bracket."""

from decimal import Decimal
from fractions import Fraction
import unittest

from sample_bounds10 import bracket


class BracketTests(unittest.TestCase):
    def test_up_crossings_include_level_and_allow_equal_times(self):
        rows = [(2, 0.0), (2, 1.0), (3, 2.0), (4, 0.0), (5, 3.0)]
        self.assertEqual(
            bracket(rows, 1.0, True),
            [(0, 1, 2, 2), (3, 4, 4, 5)],
        )

    def test_down_crossings_include_level_and_allow_equal_times(self):
        rows = [(0, 2.0), (1, 1.0), (1, 0.0), (2, 2.0), (3, 1.0), (3, 0.0)]
        self.assertEqual(
            bracket(rows, 1.0, False),
            [(0, 1, 0, 1), (3, 4, 2, 3)],
        )

    def test_crossing_boundaries_are_directional(self):
        self.assertEqual(
            bracket([(0, 1), (1, 1), (2, 0), (3, 2)], 1, True),
            [(2, 3, 2, 3)],
        )
        self.assertEqual(bracket([(0, 1), (1, 0), (2, 1)], 1, False), [])

    def test_capture_order_is_preserved_without_sorting_or_mutation(self):
        rows = [(2, 0), (2, 2), (3, 0)]
        original = list(rows)
        self.assertEqual(bracket(rows, 1, True), [(0, 1, 2, 2)])
        self.assertEqual(rows, original)
        with self.assertRaises(ValueError):
            bracket([(1, 0), (0, 2)], 1, True)

    def test_invalid_levels_and_non_strict_up_raise_value_error(self):
        rows = [(0, 0), (1, 2)]
        for level in (True, False, float("nan"), float("inf"), -float("inf"), complex(1, 0), "1", None):
            with self.subTest(level=level), self.assertRaises(ValueError):
                bracket(rows, level, True)
        for up in (1, 0, "true", None):
            with self.subTest(up=up), self.assertRaises(ValueError):
                bracket(rows, 1, up)

    def test_invalid_row_containers_shapes_and_numbers_raise_value_error(self):
        invalid_rows = [
            [],
            ((0, 0), (1, 2)),
            [(0, 0), (1, 2, 3)],
            [(0, 0), (1,)],
            [(0, 0), [1, 2]],
            [(True, 0), (1, 2)],
            [(0, False), (1, 2)],
            [(float("nan"), 0), (1, 2)],
            [(0, float("inf")), (1, 2)],
        ]
        for rows in invalid_rows:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                bracket(rows, 1, True)

    def test_real_number_types_and_all_adjacent_crossings(self):
        rows = [
            (Decimal("0.0"), Fraction(0, 1)),
            (Decimal("1.0"), Fraction(2, 1)),
            (Decimal("1.0"), Fraction(0, 1)),
        ]
        self.assertEqual(
            bracket(rows, Decimal("1.0"), True),
            [(0, 1, Decimal("0.0"), Decimal("1.0"))],
        )
        self.assertEqual(
            bracket([(0, 0), (0, 2), (0, 0), (0, 2)], 1, True),
            [(0, 1, 0, 0), (2, 3, 0, 0)],
        )
