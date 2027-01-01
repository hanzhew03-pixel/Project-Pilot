import copy
import sys
import unittest

from evidence16 import check_source

class CheckSourceTests(unittest.TestCase):
    RUN_ID = "run_16"

    def events(self, trial="t1", skill="build", start=0.0, end=1.0, run_id=None):
        run_id = self.RUN_ID if run_id is None else run_id
        return [(run_id, trial, skill, "start", start), (run_id, trial, skill, "end", end)]

    def expected(self, trial="t1", skill="build"):
        return [(trial, skill)]

    def reject(self, markers, expected, run_id=RUN_ID):
        with self.assertRaises(ValueError):
            check_source(markers, expected, run_id)

    def test_normal_and_immutability(self):
        expected = [("t1", "build"), ("t2", "build")]
        markers = self.events() + self.events("t2", "build", 2.0, 3.0)
        before = copy.deepcopy((markers, expected))
        self.assertIsNone(check_source(markers, expected, self.RUN_ID))
        self.assertEqual((markers, expected), before)
        bad_markers = markers[:1]
        bad_before = copy.deepcopy((bad_markers, expected))
        self.reject(bad_markers, expected)
        self.assertEqual((bad_markers, expected), bad_before)

    def test_collection_and_matching_errors(self):
        markers, expected = self.events(), self.expected()
        ordered_expected = [("t1", "build"), ("t2", "build")]
        reversed_items = self.events("t2", "build", 2.0, 3.0) + markers
        cases = (
            ("cross_run", self.events(run_id="another-run"), expected),
            ("missing_start", markers[1:], expected),
            ("missing_end", markers[:1], expected),
            ("duplicate_start", [markers[0], markers[0], markers[1]], expected),
            ("duplicate_end", [markers[0], markers[1], markers[1]], expected),
            ("duplicate_trial", markers + self.events(start=2.0, end=3.0), expected * 2),
            ("phase_order", list(reversed(markers)), expected),
            ("item_order", reversed_items, ordered_expected),
            ("missing_marker_item", markers, ordered_expected),
            ("extra_marker_item", markers + self.events("t2", "build", 2.0, 3.0), expected),
            ("wrong_skill", markers, self.expected(skill="test")),
        )
        for name, bad_markers, bad_expected in cases:
            with self.subTest(name=name):
                self.reject(bad_markers, bad_expected)

    def test_time_boundaries_and_values(self):
        for start, end in ((0, 1), (0.0, sys.float_info.min), (0.0, sys.float_info.max)):
            with self.subTest(valid=(start, end)):
                self.assertIsNone(check_source(self.events(start=start, end=end), self.expected(), self.RUN_ID))
        invalid = (
            (-1.0, 1.0), (0.0, -1.0), (0.0, 0.0), (1.0, 1.0), (2.0, 1.0),
            (float("nan"), 1.0), (0.0, float("nan")),
            (float("inf"), 1.0), (0.0, float("inf")),
            (float("-inf"), 1.0), (0.0, float("-inf")),
            (True, 1.0), (0.0, True), (False, 1.0), (0.0, False),
            ("0", 1.0), (0.0, None),
        )
        for start, end in invalid:
            with self.subTest(invalid=(start, end)):
                self.reject(self.events(start=start, end=end), self.expected())

    def test_invalid_inputs_raise_value_error(self):
        markers, expected = self.events(), self.expected()
        bad_phase = [(self.RUN_ID, "t1", "build", "pause", 0.0),
                      (self.RUN_ID, "t1", "build", "end", 1.0)]
        cases = (
            (None, expected, self.RUN_ID),
            (tuple(markers), expected, self.RUN_ID),
            ([(self.RUN_ID, "t1")], expected, self.RUN_ID),
            ([], expected, self.RUN_ID),
            (markers, None, self.RUN_ID),
            (markers, tuple(expected), self.RUN_ID),
            (markers, [("t1",)], self.RUN_ID),
            (markers, [], self.RUN_ID),
            (markers, expected, ""),
            (markers, expected, None),
            (markers, expected, 16),
            (bad_phase, expected, self.RUN_ID),
        )
        for bad_markers, bad_expected, bad_run_id in cases:
            with self.subTest(inputs=(bad_markers, bad_expected, bad_run_id)):
                self.reject(bad_markers, bad_expected, bad_run_id)
