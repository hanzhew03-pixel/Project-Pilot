"""Unit tests for decision cadence and action holding."""

import unittest

from tools.cadence import SUPPORTED_HZ, hold, schedule


class ScheduleTests(unittest.TestCase):
    def test_supported_rates_and_phases(self) -> None:
        cases = (
            (10, 0, 13, [0, 6, 12]),
            (15, 2, 10, [2, 6]),
            (20, 1, 8, [1, 4, 7]),
            (30, 1, 6, [1, 3, 5]),
            (60, 0, 4, [0, 1, 2, 3]),
        )
        for hz, phase, ticks, expected in cases:
            with self.subTest(hz=hz, phase=phase, ticks=ticks):
                self.assertEqual(schedule(hz, phase, ticks), expected)

    def test_phase_is_the_first_possible_decision(self) -> None:
        self.assertEqual(schedule(15, 3, 12), [3, 7, 11])
        self.assertEqual(schedule(30, 1, 1), [])
        self.assertEqual(schedule(60, 0, 0), [])

    def test_all_supported_rates_have_exact_60_hz_stride(self) -> None:
        for hz in SUPPORTED_HZ:
            stride = 60 // hz
            with self.subTest(hz=hz):
                self.assertEqual(schedule(hz, stride - 1, stride), [stride - 1])

    def test_integer_inputs_are_required(self) -> None:
        for invalid in (True, False, 10.0, "10", None):
            with self.subTest(parameter="hz", value=invalid):
                with self.assertRaises(TypeError):
                    schedule(invalid, 0, 10)
        for invalid in (True, False, 0.0, "0", None):
            with self.subTest(parameter="phase", value=invalid):
                with self.assertRaises(TypeError):
                    schedule(30, invalid, 10)
            with self.subTest(parameter="ticks", value=invalid):
                with self.assertRaises(TypeError):
                    schedule(30, 0, invalid)

    def test_hz_range_is_validated(self) -> None:
        for hz in (0, 5, 12, 45, 61):
            with self.subTest(hz=hz):
                with self.assertRaises(ValueError):
                    schedule(hz, 0, 10)

    def test_phase_and_tick_ranges_are_validated(self) -> None:
        for phase in (-1, 2, 3):
            with self.subTest(phase=phase):
                with self.assertRaises(ValueError):
                    schedule(30, phase, 10)
        with self.assertRaises(ValueError):
            schedule(10, 6, 10)
        with self.assertRaises(ValueError):
            schedule(30, 0, -1)


class HoldTests(unittest.TestCase):
    def test_holds_continuous_components_and_pulses_jump(self) -> None:
        actions = [
            {"move_x": 1.0, "move_z": -0.25, "jump": True},
            {"move_x": -0.5, "move_z": 0.5, "jump": False},
        ]
        expected = [
            {"move_x": 1.0, "move_z": -0.25, "jump": True},
            {"move_x": 1.0, "move_z": -0.25, "jump": False},
            {"move_x": 1.0, "move_z": -0.25, "jump": False},
            {"move_x": -0.5, "move_z": 0.5, "jump": False},
            {"move_x": -0.5, "move_z": 0.5, "jump": False},
            {"move_x": -0.5, "move_z": 0.5, "jump": False},
        ]
        self.assertEqual(hold(actions, 3), expected)
        self.assertEqual(
            actions,
            [
                {"move_x": 1.0, "move_z": -0.25, "jump": True},
                {"move_x": -0.5, "move_z": 0.5, "jump": False},
            ],
        )

    def test_absent_jump_is_not_added(self) -> None:
        self.assertEqual(
            hold([{"steer": 0.25}, {"steer": -0.75}], 2),
            [
                {"steer": 0.25},
                {"steer": 0.25},
                {"steer": -0.75},
                {"steer": -0.75},
            ],
        )

    def test_accepts_generators_and_empty_sequences(self) -> None:
        actions = (action for action in ({"axis": 1}, {"axis": -1, "jump": True}))
        self.assertEqual(
            hold(actions, 2),
            [
                {"axis": 1},
                {"axis": 1},
                {"axis": -1, "jump": True},
                {"axis": -1, "jump": False},
            ],
        )
        self.assertEqual(hold([], 4), [])

    def test_stride_one_preserves_each_decision(self) -> None:
        actions = [{"jump": True}, {"jump": True}]
        self.assertEqual(hold(actions, 1), [{"jump": True}, {"jump": True}])

    def test_nested_values_are_independent_and_input_is_unchanged(self) -> None:
        axis = [2, -3]
        actions = [{"axis": axis, "jump": True}]
        frames = hold(actions, 2)

        self.assertEqual(frames[0]["axis"], axis)
        self.assertEqual(frames[1]["axis"], axis)
        self.assertIsNot(frames[0]["axis"], axis)
        self.assertIsNot(frames[0]["axis"], frames[1]["axis"])

        frames[0]["axis"][0] = 99
        self.assertEqual(axis, [2, -3])
        self.assertEqual(frames[1]["axis"], [2, -3])
        self.assertTrue(actions[0]["jump"])

    def test_invalid_stride_is_rejected(self) -> None:
        for stride in (True, False, 1.0, "1", None):
            with self.subTest(stride=stride):
                with self.assertRaises(TypeError):
                    hold([], stride)
        for stride in (0, -1):
            with self.subTest(stride=stride):
                with self.assertRaises(ValueError):
                    hold([], stride)

    def test_invalid_actions_are_rejected(self) -> None:
        for actions in (None, 3, "jump", b"jump"):
            with self.subTest(actions=actions):
                with self.assertRaises(TypeError):
                    hold(actions, 2)
        with self.assertRaises(TypeError):
            hold([{"jump": True}, 3], 2)


if __name__ == "__main__":
    unittest.main()
