'''Analytic unit tests for route_graph.'''

import unittest
from decimal import Decimal

from tools.route_graph import edges


class RouteGraphTests(unittest.TestCase):
    def test_empty_and_single_platforms(self):
        self.assertEqual(edges([], 100.0, 20.0, 10.0, 0.0), [])
        self.assertEqual(
            edges([(0.0, 100.0, 0.0)], 100.0, 20.0, 10.0, 0.0), []
        )

    def test_slower_horizontal_speed_is_allowed(self):
        platforms = [(0.0, 100.0, 0.0), (110.0, 200.0, 0.0)]
        self.assertEqual(
            edges(platforms, 100.0, 20.0, 10.0, 0.0), [(0, 1), (1, 0)]
        )

    def test_horizontal_speed_is_an_upper_bound(self):
        platforms = [(0.0, 10.0, 0.0), (100.0, 110.0, 0.0)]
        self.assertEqual(edges(platforms, 50.0, 20.0, 10.0, 0.0), [])
        self.assertEqual(
            edges(platforms, 90.0, 20.0, 10.0, 0.0), [(0, 1), (1, 0)]
        )

    def test_launch_and_landing_margins_are_inclusive(self):
        platforms = [(0.0, 20.0, 0.0), (100.0, 120.0, 0.0)]
        self.assertEqual(
            edges(platforms, 90.0, 20.0, 10.0, 5.0), [(0, 1), (1, 0)]
        )
        self.assertEqual(edges(platforms, 89.999, 20.0, 10.0, 5.0), [])
        self.assertEqual(
            edges([(0.0, 10.0, 0.0), (20.0, 40.0, 0.0)], 100.0, 20.0, 10.0, 5.1),
            [],
        )

    def test_descending_root_is_used(self):
        platforms = [(0.0, 10.0, 0.0), (100.0, 110.0, 20.0)]
        self.assertEqual(
            edges(platforms, 50.0, 20.0, 30.0, 0.0), [(0, 1), (1, 0)]
        )

    def test_target_above_jump_apex_is_unreachable(self):
        platforms = [(0.0, 10.0, 0.0), (100.0, 110.0, 30.0)]
        self.assertEqual(edges(platforms, 100.0, 20.0, 30.0, 0.0), [(1, 0)])

    def test_zero_vertical_velocity_can_only_fall(self):
        platforms = [(0.0, 10.0, 20.0), (100.0, 110.0, 0.0)]
        self.assertEqual(edges(platforms, 100.0, 20.0, 0.0, 0.0), [(0, 1)])

    def test_zero_horizontal_speed_is_valid_but_cannot_cross_gap(self):
        platforms = [(0.0, 10.0, 0.0), (20.0, 30.0, 0.0)]
        self.assertEqual(edges(platforms, 0.0, 20.0, 10.0, 0.0), [])

    def test_original_indices_are_sorted(self):
        platforms = [
            (200.0, 210.0, 0.0),
            (0.0, 10.0, 0.0),
            (100.0, 110.0, 0.0),
        ]
        self.assertEqual(
            edges(platforms, 100.0, 20.0, 10.0, 0.0),
            [(0, 2), (1, 2), (2, 0), (2, 1)],
        )

    def test_intermediate_platforms_are_not_assumed_to_be_obstacles(self):
        platforms = [
            (0.0, 10.0, 0.0),
            (80.0, 100.0, 100.0),
            (180.0, 190.0, 0.0),
        ]
        self.assertEqual(
            edges(platforms, 200.0, 20.0, 10.0, 0.0),
            [(0, 2), (1, 0), (1, 2), (2, 0)],
        )

    def test_overlapping_platforms_are_rejected(self):
        with self.assertRaises(ValueError):
            edges([(0.0, 10.0, 0.0), (5.0, 15.0, 1.0)], 100.0, 20.0, 10.0, 0.0)
        with self.assertRaises(ValueError):
            edges([(0.0, 10.0, 0.0), (0.0, 10.0, 0.0)], 100.0, 20.0, 10.0, 0.0)

    def test_invalid_platforms_are_rejected(self):
        invalid_platforms = (
            [(0.0, 10.0)],
            [(0.0, 10.0, 0.0, 1.0)],
            [(10.0, 0.0, 0.0)],
            [(0.0, 0.0, 0.0)],
            [(False, 10.0, 0.0)],
            [('0', 10.0, 0.0)],
            ['not a platform'],
            None,
            3,
        )
        for platforms in invalid_platforms:
            with self.subTest(platforms=platforms):
                with self.assertRaises(ValueError):
                    edges(platforms, 100.0, 20.0, 10.0, 0.0)

    def test_nonfinite_platform_values_are_rejected(self):
        bad_values = (float('nan'), float('inf'), float('-inf'))
        for bad in bad_values:
            for position in range(3):
                triple = [0.0, 10.0, 0.0]
                triple[position] = bad
                with self.subTest(bad=bad, position=position):
                    with self.assertRaises(ValueError):
                        edges([tuple(triple)], 100.0, 20.0, 10.0, 0.0)

    def test_invalid_scalar_values_are_rejected(self):
        invalid_scalars = (
            (-1.0, 20.0, 10.0, 0.0),
            (100.0, 0.0, 10.0, 0.0),
            (100.0, -20.0, 10.0, 0.0),
            (100.0, 20.0, -1.0, 0.0),
            (100.0, 20.0, 10.0, -1.0),
            ('100', 20.0, 10.0, 0.0),
            (100.0, True, 10.0, 0.0),
        )
        for values in invalid_scalars:
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    edges([], *values)

    def test_nonfinite_scalar_values_are_rejected(self):
        for bad in (float('nan'), float('inf'), float('-inf')):
            for position in range(4):
                values = [100.0, 20.0, 10.0, 0.0]
                values[position] = bad
                with self.subTest(bad=bad, position=position):
                    with self.assertRaises(ValueError):
                        edges([], *values)

    def test_decimal_analytic_values_are_supported(self):
        platforms = [
            (Decimal('0'), Decimal('10'), Decimal('0')),
            (Decimal('20'), Decimal('30'), Decimal('0')),
        ]
        self.assertEqual(
            edges(
                platforms,
                Decimal('100'),
                Decimal('20'),
                Decimal('10'),
                Decimal('0'),
            ),
            [(0, 1), (1, 0)],
        )

    def test_edges_is_repeatable_and_does_not_mutate_input(self):
        platforms = [(0.0, 10.0, 0.0), (20.0, 30.0, 0.0)]
        snapshot = list(platforms)
        first = edges(platforms, 100.0, 20.0, 10.0, 0.0)
        second = edges(platforms, 100.0, 20.0, 10.0, 0.0)
        self.assertEqual(first, second)
        self.assertEqual(platforms, snapshot)
        self.assertEqual(first, [(0, 1), (1, 0)])
