import io
import json
import unittest

from tools.check_clock import MARKER, check, parse_line, read_records


def line(run, seq, raw):
    return MARKER + json.dumps({"run": run, "seq": seq, "time_raw": raw})


class FakeClock:
    def __init__(self, step_ns=1_000_000):
        self.value = 0
        self.step = step_ns

    def __call__(self):
        current = self.value
        self.value += self.step
        return current


class ClockTests(unittest.TestCase):
    def test_seconds_and_milliseconds_synthetic(self):
        seconds = [line("s", i, i) for i in range(31)]
        millis = [line("ms", i, i * 1000) for i in range(31)]
        sec = check(seconds, "s", FakeClock(1_000_000_000))
        ms = check(millis, "ms", FakeClock(1_000_000_000))
        self.assertTrue(sec["reliable"])
        self.assertTrue(ms["reliable"])
        self.assertEqual(sec["samples"], 31)
        self.assertEqual(ms["samples"], 31)
        self.assertEqual(sec["raw_increment"], 30)
        self.assertEqual(ms["raw_increment"], 30000)
        self.assertEqual(sec["receive_span_ns"], 30_000_000_000)
        self.assertEqual(ms["receive_span_ns"], 30_000_000_000)
        self.assertAlmostEqual(sec["ratio_raw_per_second"], 1.0)
        self.assertAlmostEqual(ms["ratio_raw_per_second"], 1000.0)
        self.assertNotIn("time_s", sec)
        self.assertNotIn("time_s", ms)

    def test_run_filter_and_ignored_lines(self):
        lines = ["noise", line("other", 0, 1), line("target", 0, 10),
                 line("target", 1, 11), ""]
        summary = check(lines, "target", FakeClock())
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["run"], "target")

    def test_seq_duplicate_missing_and_order(self):
        for rows in ([line("x", 1, 0), line("x", 2, 1)],
                     [line("x", 0, 0), line("x", 0, 1)],
                     [line("x", 0, 0), line("x", 2, 1)],
                     [line("x", 1, 0), line("x", 0, 1)]):
            summary = check(rows, "x", FakeClock())
            self.assertFalse(summary["reliable"])
            self.assertIn("seq_missing_duplicate_or_out_of_order", summary["issues"])

    def test_time_regression_duplicate_nonfinite(self):
        for raw in (-1, float("nan"), float("inf")):
            rows = [line("x", 0, 1), line("x", 1, raw)]
            summary = check(rows, "x", FakeClock())
            self.assertFalse(summary["reliable"])
            self.assertTrue(any("invalid" in issue or "regression" in issue
                                for issue in summary["issues"]))
        summary = check([line("x", 0, 2), line("x", 1, 2)], "x", FakeClock())
        self.assertIn("time_duplicate", summary["issues"])

    def test_batch_arrival_is_unreliable(self):
        rows = [line("x", 0, 0), line("x", 1, 1), line("x", 2, 2)]
        summary = check(rows, "x", FakeClock(0))
        self.assertFalse(summary["reliable"])
        self.assertIn("receive_batched_or_zero_interval", summary["issues"])

    def test_insufficient_and_truncated(self):
        summary = check([line("x", 0, 0)], "x", FakeClock())
        self.assertFalse(summary["reliable"])
        self.assertIn("insufficient_data", summary["issues"])
        summary = check([MARKER + '{"run":"x",'], "x", FakeClock())
        self.assertFalse(summary["reliable"])
        self.assertIn("invalid_or_truncated_record", summary["issues"])

    def test_parse_separation(self):
        row = parse_line(line("x", 3, 1.5))
        self.assertEqual(row, {"run": "x", "seq": 3, "time_raw": 1.5})
        self.assertIsNone(parse_line("not a diagnostic"))

    def test_reader_attaches_clock(self):
        records, issues = read_records([line("x", 0, 0), line("x", 1, 1)],
                                       "x", FakeClock(7))
        self.assertEqual(issues, [])
        self.assertEqual([r["received_ns"] for r in records], [0, 7])


if __name__ == "__main__":
    unittest.main()
