import math
import unittest

from tools.action_tape import (
    CHARACTER_HALF_WIDTH,
    CHARACTER_HEIGHT,
    CROUCH_HEIGHT,
    RUN_SPEED,
    TICK_HZ,
    UP_AXIS,
    replay,
)


class ActionTapeTests(unittest.TestCase):
    def test_synthetic_movement_assumptions(self):
        self.assertEqual(TICK_HZ, 60)
        self.assertEqual(UP_AXIS, 'z')
        self.assertEqual(RUN_SPEED, 260.0)
        self.assertEqual(CHARACTER_HALF_WIDTH, 12.0)
        self.assertEqual(CHARACTER_HEIGHT, 64.0)
        self.assertEqual(CROUCH_HEIGHT, 36.0)

    def test_replay_expands_actions_and_presses_jump_once(self):
        tape = [
            (2, 1, 0, 90, True, False),
            (2, -1, 0, -90, False, True),
        ]
        self.assertEqual(replay(tape), [
            (1, 0, 90, True, False),
            (1, 0, 90, False, False),
            (-1, 0, -90, False, True),
            (-1, 0, -90, False, True),
        ])

    def test_input_containers_are_not_modified(self):
        first = [2, 1, 0, 15, True, False]
        second = [1, 0, -1, -30, False, True]
        tape = [first, second]

        self.assertEqual(len(replay(tape)), 3)
        self.assertIs(tape[0], first)
        self.assertIs(tape[1], second)
        self.assertEqual(tape, [
            [2, 1, 0, 15, True, False],
            [1, 0, -1, -30, False, True],
        ])

    def test_limit_caps_cumulative_duration(self):
        tape = [
            (3, 1, 0, 0, True, False),
            (4, 0, 1, 0, True, True),
        ]
        frames = replay(tape, limit=5)

        self.assertEqual(len(frames), 5)
        self.assertEqual(
            [frame[3] for frame in frames],
            [True, False, False, True, False],
        )
        self.assertEqual(
            [frame[4] for frame in frames],
            [False, False, False, True, True],
        )

    def test_zero_limit_still_validates_actions(self):
        self.assertEqual(replay([(1, 0, 0, 0, True, False)], limit=0), [])
        with self.assertRaises(ValueError):
            replay([(1, float('nan'), 0, 0, False, False)], limit=0)

    def test_extreme_durations_and_limits_use_actual_frame_counts(self):
        huge = 10 ** 100
        expected = [
            (1, 0, 0, True, False),
            (1, 0, 0, False, False),
            (1, 0, 0, False, False),
        ]
        self.assertEqual(replay([(huge, 1, 0, 0, True, False)], limit=3), expected)
        self.assertEqual(len(replay([(2, 0, 0, 0, False, False)], limit=huge)), 2)

    def test_two_jump_segments_keep_independent_press_edges(self):
        adjacent = replay([
            (1, 0, 0, 0, True, False),
            (1, 0, 0, 0, True, False),
        ])
        self.assertEqual([frame[3] for frame in adjacent], [True, True])

        spaced = replay([
            (2, 0, 0, 0, True, False),
            (2, 0, 0, 0, True, False),
        ])
        self.assertEqual([frame[3] for frame in spaced], [True, False, True, False])

    def test_jump_is_only_pressed_on_each_segment_first_tick(self):
        frames = replay([
            (3, 0, 0, 0, True, False),
            (2, 0, 0, 0, False, False),
            (1, 0, 0, 0, True, False),
        ])
        self.assertEqual(
            [frame[3] for frame in frames],
            [True, False, False, False, False, True],
        )

    def test_numeric_fields_reject_booleans_non_finite_and_other_types(self):
        bad_values = (
            True, False, float('nan'), float('inf'), float('-inf'),
            '1', None, 1 + 0j,
        )
        for position in (1, 2, 3):
            for value in bad_values:
                with self.subTest(position=position, value=value):
                    action = [1, 0, 0, 0, False, False]
                    action[position] = value
                    if isinstance(value, float) and not math.isfinite(value):
                        expected_error = ValueError
                    else:
                        expected_error = TypeError
                    with self.assertRaises(expected_error):
                        replay([action])

    def test_jump_and_crouch_require_actual_booleans(self):
        for position in (4, 5):
            for value in (0, 1, 0.0, 1.0, 'false', None):
                with self.subTest(position=position, value=value):
                    action = [1, 0, 0, 0, False, False]
                    action[position] = value
                    with self.assertRaises(TypeError):
                        replay([action])

    def test_duration_and_limit_reject_non_integers_and_booleans(self):
        for value in (True, False, 1.0, '2', None):
            with self.subTest(kind='duration', value=value):
                action = [1, 0, 0, 0, False, False]
                action[0] = value
                with self.assertRaises(TypeError):
                    replay([action])
            with self.subTest(kind='limit', value=value):
                with self.assertRaises(TypeError):
                    replay([], limit=value)

        for value in (0, -1, -(10 ** 100)):
            with self.subTest(duration=value):
                with self.assertRaises(ValueError):
                    replay([(value, 0, 0, 0, False, False)])
        for value in (-1, -(10 ** 100)):
            with self.subTest(limit=value):
                with self.assertRaises(ValueError):
                    replay([], limit=value)

    def test_tape_and_action_shapes_are_validated(self):
        for action in ((), (1, 0, 0, 0, False), (1, 0, 0, 0, False, False, 0)):
            with self.subTest(action=action), self.assertRaises(ValueError):
                replay([action])
        for action in (None, 1, '123456', b'123456'):
            with self.subTest(action=action), self.assertRaises(TypeError):
                replay([action])
        for tape in (None, 1, 'not a tape'):
            with self.subTest(tape=tape), self.assertRaises(TypeError):
                replay(tape)

    def test_actions_beyond_the_output_limit_are_still_validated(self):
        tape = [
            (2, 0, 0, 0, False, False),
            (1, 0, float('nan'), 0, False, False),
        ]
        with self.assertRaises(ValueError):
            replay(tape, limit=1)

    def test_finite_controls_are_preserved_without_clamping(self):
        action = (1, 1.25, -2.5, 721.25, False, False)
        self.assertEqual(replay([action]), [(1.25, -2.5, 721.25, False, False)])


if __name__ == '__main__':
    unittest.main()
