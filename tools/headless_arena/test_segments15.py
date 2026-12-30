import unittest

import numpy as np

from segments15 import advance


def _infinite_x_wall_trace(p, d):
    p = np.asarray(p, dtype=float)
    d = np.asarray(d, dtype=float)

    if d[0] >= 0.0:
        return None

    t = -p[0] / d[0]
    if t < 0.0 or t > 1.0:
        return None

    return float(t), np.array([1.0, 0.0, 0.0])


def _finite_x_wall_trace(p, d):
    p = np.asarray(p, dtype=float)
    d = np.asarray(d, dtype=float)

    if d[0] >= 0.0:
        return None

    t = -p[0] / d[0]
    if t < 0.0 or t > 1.0:
        return None

    crossing = p + t * d
    if abs(crossing[1]) > 1.0 or abs(crossing[2]) > 1.0:
        return None

    return float(t), np.array([1.0, 0.0, 0.0])


class AdvanceTests(unittest.TestCase):
    def assertVectorAlmostEqual(self, actual, expected):
        np.testing.assert_allclose(
            np.asarray(actual),
            np.asarray(expected),
            rtol=0.0,
            atol=1e-8,
        )

    def test_accessible_side_allows_free_motion(self):
        origin = np.array([1.0, 2.0, 3.0])
        legs = [
            (
                np.array([2.0, -1.0, 0.5]),
                np.array([4.0, 5.0, 6.0]),
            )
        ]

        position, velocity, collisions = advance(
            origin, legs, _infinite_x_wall_trace, 0.1
        )

        self.assertVectorAlmostEqual(position, [3.0, 1.0, 3.5])
        self.assertVectorAlmostEqual(velocity, [4.0, 5.0, 6.0])
        self.assertEqual(collisions, 0)

    def test_x_zero_plane_blocks_inward_motion_and_velocity(self):
        origin = np.array([2.0, 1.0, -1.0])
        legs = [
            (
                np.array([-5.0, 0.0, 0.0]),
                np.array([-3.0, 4.0, 5.0]),
            )
        ]

        position, velocity, collisions = advance(
            origin, legs, _infinite_x_wall_trace, 0.25
        )

        self.assertVectorAlmostEqual(position, [0.25, 1.0, -1.0])
        self.assertVectorAlmostEqual(velocity, [0.0, 4.0, 5.0])
        self.assertEqual(collisions, 1)

    def test_collision_preserves_outward_normal_velocity(self):
        origin = np.array([1.0, 0.0, 0.0])
        legs = [
            (
                np.array([-2.0, 0.0, 0.0]),
                np.array([3.0, 4.0, -1.0]),
            )
        ]

        position, velocity, collisions = advance(
            origin, legs, _infinite_x_wall_trace, 0.1
        )

        self.assertVectorAlmostEqual(position, [0.1, 0.0, 0.0])
        self.assertVectorAlmostEqual(velocity, [3.0, 4.0, -1.0])
        self.assertEqual(collisions, 1)

    def test_collision_slides_along_tangent(self):
        origin = np.array([1.0, 2.0, -1.0])
        legs = [
            (
                np.array([-3.0, 4.0, 2.0]),
                np.array([-2.0, 5.0, 6.0]),
            )
        ]

        position, velocity, collisions = advance(
            origin, legs, _infinite_x_wall_trace, 0.2
        )

        self.assertVectorAlmostEqual(position, [0.2, 6.0, 1.0])
        self.assertVectorAlmostEqual(velocity, [0.0, 5.0, 6.0])
        self.assertEqual(collisions, 1)

    def test_polyline_hits_plane_then_moves_away(self):
        origin = np.array([1.0, 0.0, 0.0])
        legs = [
            (
                np.array([-3.0, 1.0, 0.0]),
                np.array([-2.0, 3.0, 0.0]),
            ),
            (
                np.array([2.0, 2.0, 0.0]),
                np.array([4.0, 5.0, 0.0]),
            ),
        ]

        position, velocity, collisions = advance(
            origin, legs, _infinite_x_wall_trace, 0.25
        )

        self.assertVectorAlmostEqual(position, [2.25, 3.0, 0.0])
        self.assertVectorAlmostEqual(velocity, [4.0, 5.0, 0.0])
        self.assertEqual(collisions, 1)

    def test_finite_plane_blocks_direct_path_but_not_detour(self):
        origin = np.array([2.0, 0.0, 0.0])
        direct_legs = [
            (
                np.array([-4.0, 0.0, 0.0]),
                np.array([-1.0, 0.0, 0.0]),
            )
        ]
        detour_legs = [
            (
                np.array([0.0, 3.0, 0.0]),
                np.array([0.0, 1.0, 0.0]),
            ),
            (
                np.array([-4.0, -3.0, 0.0]),
                np.array([1.0, -1.0, 0.0]),
            ),
        ]

        direct_position, direct_velocity, direct_collisions = advance(
            origin, direct_legs, _finite_x_wall_trace, 0.1
        )
        detour_position, detour_velocity, detour_collisions = advance(
            origin, detour_legs, _finite_x_wall_trace, 0.1
        )

        self.assertVectorAlmostEqual(direct_position, [0.1, 0.0, 0.0])
        self.assertVectorAlmostEqual(direct_velocity, [0.0, 0.0, 0.0])
        self.assertEqual(direct_collisions, 1)

        self.assertVectorAlmostEqual(detour_position, [-2.0, 0.0, 0.0])
        self.assertVectorAlmostEqual(detour_velocity, [1.0, -1.0, 0.0])
        self.assertEqual(detour_collisions, 0)

    def test_empty_legs_return_origin_and_zero_velocity(self):
        origin = np.array([1.0, 2.0, 3.0])

        position, velocity, collisions = advance(
            origin, [], _infinite_x_wall_trace, 0.2
        )

        self.assertVectorAlmostEqual(position, [1.0, 2.0, 3.0])
        self.assertVectorAlmostEqual(velocity, [0.0, 0.0, 0.0])
        self.assertEqual(collisions, 0)

    def test_zero_displacement_leg_does_not_move_or_collide(self):
        origin = np.array([2.0, 1.0, 3.0])
        terminal_velocity = np.array([-1.0, 2.0, 3.0])
        legs = [(np.zeros(3), terminal_velocity)]

        position, velocity, collisions = advance(
            origin, legs, _infinite_x_wall_trace, 0.2
        )

        self.assertVectorAlmostEqual(position, [2.0, 1.0, 3.0])
        self.assertVectorAlmostEqual(velocity, [-1.0, 2.0, 3.0])
        self.assertEqual(collisions, 0)

    def test_origin_and_leg_inputs_are_not_mutated(self):
        origin = np.array([1.0, 2.0, 3.0])
        legs = [
            (
                np.array([-3.0, 1.0, 2.0]),
                np.array([-4.0, 5.0, 6.0]),
            ),
            (
                np.array([2.0, -1.0, 0.5]),
                np.array([3.0, -2.0, 4.0]),
            ),
        ]
        original_origin = origin.copy()
        original_legs = [(d.copy(), v.copy()) for d, v in legs]

        advance(origin, legs, _infinite_x_wall_trace, 0.2)

        np.testing.assert_array_equal(origin, original_origin)
        for leg, original_leg in zip(legs, original_legs):
            np.testing.assert_array_equal(leg[0], original_leg[0])
            np.testing.assert_array_equal(leg[1], original_leg[1])


if __name__ == "__main__":
    unittest.main()
