"""Synthetic analytic tests for sweep_reference, imported from the same directory."""

import unittest

from tools.sweep_reference import (
    CHARACTER_HALF_WIDTH,
    CROUCH_HEIGHT,
    HORIZONTAL_RUN_SPEED,
    SIMULATION_HZ,
    STANDING_HEIGHT,
    Z_UP,
    sweep,
)


class SweepReferenceTests(unittest.TestCase):
    def assert_hit(self, hit, time, axis, normal):
        self.assertIsNotNone(hit)
        actual_time, actual_axis, actual_normal = hit
        self.assertAlmostEqual(actual_time, time, delta=1e-12)
        self.assertEqual((actual_axis, actual_normal), (axis, normal))

    def test_face_entries_and_normals_in_both_directions(self):
        lo = (-1.0, -1.0, -1.0)
        hi = (1.0, 1.0, 1.0)
        cases = (
            ((-2.0, 0.0, 0.0), (4.0, 0.0, 0.0), 0, -1),
            ((2.0, 0.0, 0.0), (-4.0, 0.0, 0.0), 0, 1),
            ((0.0, -2.0, 0.0), (0.0, 4.0, 0.0), 1, -1),
            ((0.0, 2.0, 0.0), (0.0, -4.0, 0.0), 1, 1),
            ((0.0, 0.0, -2.0), (0.0, 0.0, 4.0), 2, -1),
            ((0.0, 0.0, 2.0), (0.0, 0.0, -4.0), 2, 1),
        )
        for point, delta, axis, normal in cases:
            with self.subTest(point=point, delta=delta):
                self.assert_hit(sweep(point, delta, lo, hi), 0.25, axis, normal)

    def test_initial_inside_and_zero_displacement(self):
        lo = (-1.0, -1.0, -1.0)
        hi = (1.0, 1.0, 1.0)
        for delta in ((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (-10.0, 0.0, 0.0)):
            with self.subTest(delta=delta):
                self.assertEqual(sweep((0.0, 0.0, 0.0), delta, lo, hi), (0.0, None, 0))
        self.assertIsNone(sweep((2.0, 0.0, 0.0), (0.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((1.0, 0.0, 0.0), (0.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((1.0, 1.0, 1.0), (0.0, 0.0, 0.0), lo, hi))

    def test_boundary_starts_need_inward_motion(self):
        lo = (-1.0, -1.0, -1.0)
        hi = (1.0, 1.0, 1.0)
        self.assert_hit(sweep((-1.0, 0.0, 0.0), (4.0, 0.0, 0.0), lo, hi), 0.0, 0, -1)
        self.assert_hit(sweep((0.0, 1.0, 0.0), (0.0, -4.0, 0.0), lo, hi), 0.0, 1, 1)
        self.assertIsNone(sweep((-1.0, 0.0, 0.0), (-4.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((1.0, 0.0, 0.0), (4.0, 0.0, 0.0), lo, hi))

    def test_parallel_axes(self):
        lo = (4.0, -1.0, -1.0)
        hi = (6.0, 1.0, 1.0)
        self.assert_hit(sweep((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), lo, hi), 0.4, 0, -1)
        self.assertIsNone(sweep((0.0, 2.0, 0.0), (10.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((0.0, 1.0, 0.0), (10.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), lo, hi))

    def test_simultaneous_entries_prefer_x_then_y_then_z(self):
        cases = (
            ((0.0, 0.0, 0.0), (10.0, 10.0, 0.0), (2.0, 2.0, -1.0), (3.0, 3.0, 1.0), 0, -1),
            ((0.0, 0.0, 0.0), (10.0, 0.0, 10.0), (2.0, -1.0, 2.0), (3.0, 1.0, 3.0), 0, -1),
            ((0.0, 0.0, 0.0), (0.0, 10.0, 10.0), (-1.0, 2.0, 2.0), (1.0, 3.0, 3.0), 1, -1),
            ((0.0, 0.0, 0.0), (10.0, 10.0, 10.0), (2.0, 2.0, 2.0), (3.0, 3.0, 3.0), 0, -1),
        )
        for point, delta, lo, hi, axis, normal in cases:
            with self.subTest(delta=delta, axis=axis):
                self.assert_hit(sweep(point, delta, lo, hi), 0.2, axis, normal)
        self.assert_hit(
            sweep((0.0, 0.0, 0.0), (0.9, 0.3, 0.0), (0.3, 0.1, -1.0), (0.4, 0.2, 1.0)),
            1.0 / 3.0,
            0,
            -1,
        )

    def test_grazing_is_not_entry(self):
        lo = (1.0, 0.0, -1.0)
        hi = (3.0, 1.0, 1.0)
        self.assertIsNone(sweep((0.0, 1.0, 0.0), (4.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((0.0, 2.0, 0.0), (4.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((0.0, 1.0, 0.0), (2.0, -2.0, 0.0), lo, hi))

    def test_endpoint_only_contact_is_not_entry(self):
        lo = (4.0, -1.0, -1.0)
        hi = (6.0, 1.0, 1.0)
        self.assertIsNone(sweep((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), lo, hi))
        self.assertIsNone(sweep((10.0, 0.0, 0.0), (-4.0, 0.0, 0.0), lo, hi))
        hit = sweep((0.0, 0.0, 0.0), (6.0, 0.0, 0.0), (2.0, -1.0, -1.0), (6.0, 1.0, 1.0))
        self.assert_hit(hit, 1.0 / 3.0, 0, -1)

    def test_corner_entry_is_strictly_open(self):
        self.assert_hit(
            sweep((0.0, 0.0, 0.0), (4.0, 4.0, 4.0), (2.0, 2.0, 2.0), (3.0, 3.0, 3.0)),
            0.5,
            0,
            -1,
        )
        self.assertIsNone(sweep((2.0, 2.0, 2.0), (0.0, 0.0, 0.0), (2.0, 2.0, 2.0), (3.0, 3.0, 3.0)))
        self.assertIsNone(sweep((0.0, 0.0, 0.0), (2.0, 2.0, 2.0), (2.0, 2.0, 2.0), (3.0, 3.0, 3.0)))

    def test_extreme_speed_thin_wall(self):
        speed = 1e100
        scale = 1e-100
        expected = scale / speed
        positive = sweep(
            (0.0, 0.0, 0.0),
            (speed, 0.0, 0.0),
            (scale, -1.0, -1.0),
            (1.000001 * scale, 1.0, 1.0),
        )
        self.assertIsNotNone(positive)
        time, axis, normal = positive
        self.assertGreater(time, 0.0)
        self.assertLess(time, 1.0)
        self.assertAlmostEqual(time / expected, 1.0, places=12)
        self.assertEqual((axis, normal), (0, -1))

        negative = sweep(
            (0.0, 0.0, 0.0),
            (-speed, 0.0, 0.0),
            (-1.000001 * scale, -1.0, -1.0),
            (-scale, 1.0, 1.0),
        )
        self.assertIsNotNone(negative)
        time, axis, normal = negative
        self.assertGreater(time, 0.0)
        self.assertLess(time, 1.0)
        self.assertAlmostEqual(time / expected, 1.0, places=12)
        self.assertEqual((axis, normal), (0, 1))

    def test_original_fictional_city_tick_fixture(self):
        # Lantern Court is an original, analytic-only fictional fixture.
        point = (0.0, 0.0, CROUCH_HEIGHT)
        delta = (HORIZONTAL_RUN_SPEED / SIMULATION_HZ, 0.0, 0.0)
        lo = (2.0, -CHARACTER_HALF_WIDTH, 0.0)
        hi = (4.0, CHARACTER_HALF_WIDTH, STANDING_HEIGHT)
        step_time = 2.0 / delta[0]
        self.assert_hit(sweep(point, delta, lo, hi), step_time, 0, -1)
        self.assertEqual(Z_UP, 2)

    def test_empty_box_and_invalid_vectors(self):
        self.assertIsNone(sweep((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 1.0, 1.0)))
        with self.assertRaises(ValueError):
            sweep((0.0, 0.0), (1.0, 0.0, 0.0), (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0))
        with self.assertRaises(ValueError):
            sweep((float('nan'), 0.0, 0.0), (1.0, 0.0, 0.0), (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0))


if __name__ == '__main__':
    unittest.main()
