"""Analytic unit tests for the original offline wall-contact model."""

import math
import unittest

from tools.wall_contact import (
    ACTOR_CROUCH_HEIGHT,
    ACTOR_HALF_WIDTH,
    ACTOR_HEIGHT,
    RUN_SPEED,
    SIMULATION_HZ,
    TICK_DT,
    Z_UP,
    kick,
    wall_frame,
)


class WallContactTests(unittest.TestCase):
    def assertVectorAlmostEqual(self, actual, expected):
        self.assertEqual(len(actual), 2)
        self.assertEqual(len(expected), 2)
        for index in range(2):
            self.assertTrue(
                math.isclose(
                    actual[index],
                    expected[index],
                    rel_tol=1e-12,
                    abs_tol=1e-9,
                ),
                msg=f"component {index}: {actual[index]} != {expected[index]}",
            )

    def test_arena_constants(self):
        self.assertEqual(SIMULATION_HZ, 60)
        self.assertAlmostEqual(TICK_DT, 1.0 / 60.0)
        self.assertTrue(Z_UP)
        self.assertEqual(RUN_SPEED, 260.0)
        self.assertEqual(ACTOR_HALF_WIDTH, 12.0)
        self.assertEqual(ACTOR_HEIGHT, 64.0)
        self.assertEqual(ACTOR_CROUCH_HEIGHT, 36.0)

    def test_wall_normal_is_normalized(self):
        frame = wall_frame(25.0, 40.0, 0.0, 5.0)
        self.assertVectorAlmostEqual(frame.normal, (0.0, 1.0))

        frame = wall_frame(25.0, 40.0, -20.0, 0.0)
        self.assertVectorAlmostEqual(frame.normal, (-1.0, 0.0))

    def test_diagonal_wall_decomposes_and_reconstructs_velocity(self):
        frame = wall_frame(180.0, 20.0, 3.0, 4.0)

        self.assertVectorAlmostEqual(frame.normal, (0.6, 0.8))
        self.assertVectorAlmostEqual(frame.normal_velocity, (74.4, 99.2))
        self.assertVectorAlmostEqual(
            frame.tangential_velocity,
            (105.6, -79.2),
        )
        self.assertVectorAlmostEqual(frame.rebuilt_velocity, (180.0, 20.0))
        self.assertVectorAlmostEqual(
            (
                frame.normal_velocity[0] + frame.tangential_velocity[0],
                frame.normal_velocity[1] + frame.tangential_velocity[1],
            ),
            (180.0, 20.0),
        )

    def test_kick_preserves_tangent_and_sets_positive_outward_normal(self):
        normal = (3.0, 4.0)
        velocity = (180.0, 20.0)
        impulse = 40.0
        result = kick(*velocity, *normal, impulse)

        self.assertVectorAlmostEqual(result, (129.6, -47.2))
        frame = wall_frame(*result, *normal)
        self.assertVectorAlmostEqual(frame.normal_velocity, (24.0, 32.0))
        self.assertVectorAlmostEqual(
            frame.tangential_velocity,
            (105.6, -79.2),
        )

    def test_kick_replaces_inward_normal_velocity(self):
        self.assertVectorAlmostEqual(
            kick(-200.0, 35.0, 1.0, 0.0, 90.0),
            (90.0, 35.0),
        )
        self.assertVectorAlmostEqual(
            kick(20.0, -30.0, 0.0, 1.0, 45.0),
            (20.0, 45.0),
        )

    def test_mirrored_walls_and_velocities(self):
        velocity = (170.0, -45.0)
        normal = (0.6, 0.8)
        impulse = 80.0

        original = kick(*velocity, *normal, impulse)
        mirror_x = kick(-velocity[0], velocity[1], -normal[0], normal[1], impulse)
        mirror_y = kick(velocity[0], -velocity[1], normal[0], -normal[1], impulse)
        mirror_xy = kick(-velocity[0], -velocity[1], -normal[0], -normal[1], impulse)

        self.assertVectorAlmostEqual(mirror_x, (-original[0], original[1]))
        self.assertVectorAlmostEqual(mirror_y, (original[0], -original[1]))
        self.assertVectorAlmostEqual(mirror_xy, (-original[0], -original[1]))

        original_frame = wall_frame(*velocity, *normal)
        mirrored_frame = wall_frame(-velocity[0], velocity[1], -normal[0], normal[1])
        self.assertVectorAlmostEqual(
            mirrored_frame.normal,
            (-original_frame.normal[0], original_frame.normal[1]),
        )
        self.assertVectorAlmostEqual(
            mirrored_frame.normal_velocity,
            (-original_frame.normal_velocity[0], original_frame.normal_velocity[1]),
        )
        self.assertVectorAlmostEqual(
            mirrored_frame.tangential_velocity,
            (
                -original_frame.tangential_velocity[0],
                original_frame.tangential_velocity[1],
            ),
        )

    def test_diagonal_normal_reversal_changes_outward_kick_direction(self):
        impulse = 50.0
        positive = kick(100.0, -40.0, 1.0, 1.0, impulse)
        negative = kick(100.0, -40.0, -1.0, -1.0, impulse)
        scale = math.sqrt(0.5)

        positive_normal_speed = positive[0] * scale + positive[1] * scale
        negative_normal_speed = -negative[0] * scale - negative[1] * scale
        self.assertAlmostEqual(positive_normal_speed, impulse)
        self.assertAlmostEqual(negative_normal_speed, impulse)
        self.assertVectorAlmostEqual(
            wall_frame(*positive, 1.0, 1.0).tangential_velocity,
            wall_frame(*negative, -1.0, -1.0).tangential_velocity,
        )

    def test_normal_and_velocity_multiscale_invariance(self):
        for normal_scale in (1e-6, 1.0, 1e6):
            for velocity_scale in (1e-3, 1.0, 1e3):
                with self.subTest(
                    normal_scale=normal_scale,
                    velocity_scale=velocity_scale,
                ):
                    normal = (3.0 * normal_scale, 4.0 * normal_scale)
                    velocity = (180.0 * velocity_scale, 20.0 * velocity_scale)
                    frame = wall_frame(*velocity, *normal)

                    self.assertVectorAlmostEqual(frame.normal, (0.6, 0.8))
                    self.assertVectorAlmostEqual(
                        frame.normal_velocity,
                        (74.4 * velocity_scale, 99.2 * velocity_scale),
                    )
                    self.assertVectorAlmostEqual(
                        frame.tangential_velocity,
                        (105.6 * velocity_scale, -79.2 * velocity_scale),
                    )
                    self.assertVectorAlmostEqual(frame.rebuilt_velocity, velocity)

                    impulse = 40.0 * velocity_scale
                    self.assertVectorAlmostEqual(
                        kick(*velocity, *normal, impulse),
                        (129.6 * velocity_scale, -47.2 * velocity_scale),
                    )

    def test_zero_normal_is_rejected(self):
        for normal in ((0.0, 0.0), (-0.0, 0.0)):
            with self.subTest(normal=normal):
                with self.assertRaisesRegex(ValueError, "nonzero"):
                    wall_frame(100.0, 20.0, *normal)
                with self.assertRaisesRegex(ValueError, "nonzero"):
                    kick(100.0, 20.0, *normal, 30.0)

    def test_nonfinite_inputs_are_rejected(self):
        for value in (math.inf, -math.inf, math.nan):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    wall_frame(value, 0.0, 1.0, 0.0)
                with self.assertRaises(ValueError):
                    wall_frame(0.0, 0.0, value, 0.0)
                with self.assertRaises(ValueError):
                    kick(0.0, 0.0, 1.0, 0.0, value)

    def test_impulse_must_be_positive(self):
        for impulse in (0.0, -1.0):
            with self.subTest(impulse=impulse):
                with self.assertRaisesRegex(ValueError, "positive"):
                    kick(100.0, 20.0, 1.0, 0.0, impulse)


if __name__ == "__main__":
    unittest.main()
