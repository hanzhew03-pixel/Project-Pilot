import copy
import unittest

from tools.clock_hypotheses import compare_clock_units


def records(values, *, seq=None, received_ns=None):
    seq = list(range(len(values))) if seq is None else list(seq)
    if received_ns is None:
        received_ns = [i * 1_000_000_000 for i in range(len(values))]
    return [
        {"seq": seq[i], "time_raw": values[i], "received_ns": received_ns[i]}
        for i in range(len(values))
    ]


class ClockHypothesesTests(unittest.TestCase):
    def test_seconds_data_selects_seconds_candidate(self):
        result = compare_clock_units(records(range(31)), [])
        self.assertEqual(result["hypothesis"], "seconds_candidate")
        self.assertTrue(result["seconds"]["reliable"])
        self.assertFalse(result["milliseconds"]["reliable"])
        self.assertEqual(
            set(result["seconds"]), {"reliable", "issues"}
        )
        self.assertEqual(
            set(result["milliseconds"]), {"reliable", "issues"}
        )

    def test_milliseconds_data_selects_milliseconds_candidate(self):
        result = compare_clock_units(
            records([i * 1000 for i in range(31)]), []
        )
        self.assertEqual(result["hypothesis"], "milliseconds_candidate")
        self.assertFalse(result["seconds"]["reliable"])
        self.assertTrue(result["milliseconds"]["reliable"])

    def test_nonzero_start_is_supported(self):
        seconds = compare_clock_units(records(range(100, 131)), [])
        milliseconds = compare_clock_units(
            records([i for i in range(100_000, 130_001, 1000)]), []
        )
        self.assertEqual(seconds["hypothesis"], "seconds_candidate")
        self.assertEqual(
            milliseconds["hypothesis"], "milliseconds_candidate"
        )

    def test_other_multiplier_is_unknown(self):
        result = compare_clock_units(
            records([i * 2 for i in range(31)]), []
        )
        self.assertEqual(result["hypothesis"], "unknown")
        self.assertFalse(result["seconds"]["reliable"])
        self.assertFalse(result["milliseconds"]["reliable"])

    def test_correct_endpoints_but_middle_jump_is_unknown(self):
        step = 25.0 / 29
        values = [0.0, 5.0] + [
            5.0 + step * (i + 1) for i in range(29)
        ]
        self.assertEqual(values[0], 0.0)
        self.assertAlmostEqual(values[-1], 30.0)
        result = compare_clock_units(records(values), [])
        self.assertEqual(result["hypothesis"], "unknown")
        self.assertIn(
            "raw_interval_out_of_tolerance",
            result["seconds"]["issues"],
        )

    def test_duplicate_sequence_is_unknown(self):
        result = compare_clock_units(
            records(range(31), seq=list(range(30)) + [29]), []
        )
        self.assertEqual(result["hypothesis"], "unknown")
        for summary in (result["seconds"], result["milliseconds"]):
            self.assertIn(
                "seq_missing_duplicate_or_out_of_order",
                summary["issues"],
            )

    def test_batched_arrival_is_unknown(self):
        result = compare_clock_units(
            records(range(31), received_ns=[0] * 31), []
        )
        self.assertEqual(result["hypothesis"], "unknown")
        for summary in (result["seconds"], result["milliseconds"]):
            self.assertIn(
                "receive_batched_or_zero_interval", summary["issues"]
            )

    def test_missing_sample_is_unknown(self):
        result = compare_clock_units(records(range(30)), [])
        self.assertEqual(result["hypothesis"], "unknown")
        for summary in (result["seconds"], result["milliseconds"]):
            self.assertIn("sample_count_mismatch", summary["issues"])

    def test_upstream_issue_blocks_both_hypotheses(self):
        issue = "synthetic_upstream_error"
        result = compare_clock_units(records(range(31)), [issue])
        self.assertEqual(result["hypothesis"], "unknown")
        for summary in (result["seconds"], result["milliseconds"]):
            self.assertIn(issue, summary["issues"])
            self.assertFalse(summary["reliable"])

    def test_inputs_are_not_mutated(self):
        rows = records(range(31))
        issues = ["synthetic_upstream_error"]
        rows_before = copy.deepcopy(rows)
        issues_before = list(issues)
        compare_clock_units(rows, issues)
        self.assertEqual(rows, rows_before)
        self.assertEqual(issues, issues_before)

    def test_output_does_not_include_records_or_time_s(self):
        result = compare_clock_units(records(range(31)), [])
        self.assertEqual(set(result), {
            "seconds", "milliseconds", "hypothesis",
        })
        self.assertNotIn("time_s", result)
        for summary in (result["seconds"], result["milliseconds"]):
            self.assertEqual(set(summary), {"reliable", "issues"})
            self.assertNotIn("time_s", summary)


if __name__ == "__main__":
    unittest.main()
