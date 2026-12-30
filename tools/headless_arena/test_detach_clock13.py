import unittest

from detach_clock13 import classify


class TestDetachClock13(unittest.TestCase):
    def test_no_rising_edge_returns_none(self):
        cases = (
            (0.0, False, None, 1.0, True),
            (0.0, False, 0.0, 1.0, False),
            (1.0, False, -0.5, 1.0, True),
            (2.0, False, 1.0, 1.0, False),
        )
        for case in cases:
            with self.subTest(case=case):
                self.assertIsNone(classify(*case))

    def test_age_inside_window_returns_kick(self):
        for available in (True, False):
            with self.subTest(available=available):
                self.assertEqual(classify(0.25, True, None, 1.0, available), 'kick')
        self.assertEqual(classify(0, True, 0, 1, False), 'kick')
        self.assertEqual(classify(-0.0, True, 0.0, 1.0, True), 'kick')

    def test_tolerance_boundary_returns_double_when_available(self):
        window = 1.0
        boundary = window - 1e-12
        for age in (boundary, window, window + 0.25):
            with self.subTest(age=age):
                self.assertEqual(classify(age, True, None, window, True), 'double')

    def test_outside_window_returns_none_without_double(self):
        window = 1.0
        boundary = window - 1e-12
        for age in (boundary, window, window + 0.25):
            with self.subTest(age=age):
                self.assertIsNone(classify(age, True, None, window, False))

    def test_below_tolerance_boundary_returns_kick(self):
        age = 1.0 - 1e-12 - 1e-9
        self.assertGreaterEqual(age, 0.0)
        for available in (True, False):
            with self.subTest(available=available):
                self.assertEqual(classify(age, True, None, 1.0, available), 'kick')

    def test_negative_offset_can_restore_kick(self):
        for available in (True, False):
            with self.subTest(available=available):
                self.assertEqual(classify(0.8, True, -0.4, 0.5, available), 'kick')
        for available, expected in ((True, 'double'), (False, None)):
            with self.subTest(available=available):
                self.assertEqual(classify(1.0, True, -0.2, 0.8, available), expected)

    def test_positive_offset_can_finish_window(self):
        for available, expected in ((True, 'double'), (False, None)):
            with self.subTest(available=available):
                self.assertEqual(classify(0.2, True, 0.3, 0.5, available), expected)
        self.assertEqual(classify(0.2, True, 0.1, 0.5, False), 'kick')

    def test_none_offset_matches_zero(self):
        cases = (
            (0.25, 1.0, True, 'kick'),
            (0.25, 1.0, False, 'kick'),
            (1.0, 1.0, True, 'double'),
            (1.0, 1.0, False, None),
        )
        for age, window, available, expected in cases:
            with self.subTest(age=age, available=available, offset=None):
                self.assertEqual(classify(age, True, None, window, available), expected)
            for offset in (0, 0.0, -0.0):
                with self.subTest(age=age, available=available, offset=offset):
                    self.assertEqual(classify(age, True, offset, window, available), expected)

    def test_floating_point_accumulation_uses_tolerance(self):
        accumulated = 0.0
        for _ in range(10):
            accumulated += 0.1
        self.assertLess(accumulated, 1.0)
        for available, expected in ((True, 'double'), (False, None)):
            with self.subTest(available=available):
                self.assertEqual(classify(accumulated, True, None, 1.0, available), expected)
        self.assertEqual(classify(0.0, True, accumulated, 1.0, True), 'double')
        self.assertIsNone(classify(0.0, True, accumulated, 1.0, False))
        self.assertEqual(classify(0.1 + 0.2, True, 0.0, 0.3, True), 'double')

    def test_invalid_age_raises_value_error(self):
        bad_ages = (
            -1,
            -1e-12,
            float('nan'),
            float('inf'),
            float('-inf'),
            True,
            False,
            '0.0',
            None,
            0j,
        )
        for age in bad_ages:
            with self.subTest(age=age):
                with self.assertRaises(ValueError):
                    classify(age, True, None, 1.0, True)

    def test_invalid_offset_and_window_raise_value_error(self):
        bad_offsets = (
            float('nan'),
            float('inf'),
            float('-inf'),
            True,
            False,
            '0.0',
            0j,
        )
        for offset in bad_offsets:
            with self.subTest(offset=offset):
                with self.assertRaises(ValueError):
                    classify(0.0, True, offset, 1.0, True)

        bad_windows = (
            0,
            0.0,
            -1.0,
            float('nan'),
            float('inf'),
            float('-inf'),
            True,
            False,
            '1.0',
            None,
            0j,
        )
        for window in bad_windows:
            with self.subTest(window=window):
                with self.assertRaises(ValueError):
                    classify(0.0, True, None, window, True)

    def test_invalid_boolean_flags_and_no_edge_validation(self):
        bad_flags = (None, 0, 1, 2, 'true')
        for flag in bad_flags:
            with self.subTest(edge=flag):
                with self.assertRaises(ValueError):
                    classify(0.0, flag, None, 1.0, True)
            with self.subTest(available=flag):
                with self.assertRaises(ValueError):
                    classify(0.0, True, None, 1.0, flag)

        invalid_when_no_edge = (
            (-1.0, False, None, 1.0, True),
            (0.0, False, float('nan'), 1.0, True),
            (0.0, False, None, 0.0, True),
            (0.0, False, None, 1.0, 1),
        )
        for args in invalid_when_no_edge:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    classify(*args)


if __name__ == '__main__':
    unittest.main()
