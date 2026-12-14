import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from tools.check_clock import (
    MARKER,
    analyze,
    check,
    check_capture_30s,
    main,
    parse_line,
    read_records,
)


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


class SequenceClock:
    def __init__(self, values):
        self.values = iter(values)

    def __call__(self):
        return next(self.values)


def seconds_lines(run="s", count=31):
    return [line(run, i, i) for i in range(count)]


def milliseconds_lines(run="ms", count=31):
    return [line(run, i, i * 1000) for i in range(count)]


class ClockTests(unittest.TestCase):
    def test_capture_seconds_and_milliseconds_synthetic(self):
        sec = check_capture_30s(seconds_lines(), "s", FakeClock(1_000_000_000))
        ms = check_capture_30s(
            milliseconds_lines(), "ms", FakeClock(1_000_000_000),
            expected_raw_interval=1000, raw_per_tolerance=250,
            raw_total_tolerance=1000,
        )
        for summary in (sec, ms):
            self.assertTrue(summary["reliable"])
            self.assertEqual(summary["mode"], "capture")
            self.assertEqual(summary["samples"], 31)
            self.assertEqual(summary["receive_span_ns"], 30_000_000_000)
            self.assertNotIn("time_s", summary)
        self.assertEqual(sec["raw_increment"], 30)
        self.assertEqual(ms["raw_increment"], 30000)
        self.assertAlmostEqual(sec["ratio_raw_per_second"], 1.0)
        self.assertAlmostEqual(ms["ratio_raw_per_second"], 1000.0)

    def test_dense_receive_short_span_is_unreliable(self):
        # 回归：原始时间看似每秒一条，但接收跨度只有 30000 ns。
        summary = check_capture_30s(
            seconds_lines("dense"), "dense", FakeClock(1000)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("receive_interval_out_of_tolerance", summary["issues"])
        self.assertIn("receive_span_out_of_tolerance", summary["issues"])

    def test_missing_last_sample_is_unreliable(self):
        # 回归：缺少最后一条时，数量必须由 expected_samples 检出。
        summary = check_capture_30s(
            seconds_lines("tail", 30), "tail", FakeClock(1_000_000_000)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("sample_count_mismatch", summary["issues"])

    def test_missing_first_sample_is_unreliable(self):
        rows = [line("head", i, i) for i in range(1, 31)]
        summary = check_capture_30s(
            rows, "head", FakeClock(1_000_000_000)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("sample_count_mismatch", summary["issues"])
        self.assertIn("seq_missing_duplicate_or_out_of_order", summary["issues"])

    def test_extra_record_is_unreliable(self):
        summary = check_capture_30s(
            seconds_lines("extra", 32), "extra", FakeClock(1_000_000_000)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("sample_count_mismatch", summary["issues"])

    def test_local_dense_arrival_with_normal_total_span(self):
        # 总跨度 30 秒正常，但前 5 条同时到达，之后出现 5 秒跳变。
        timestamps = [0] * 5 + [5_000_000_000 + i * 1_000_000_000
                               for i in range(26)]
        summary = check_capture_30s(
            seconds_lines("burst"), "burst", SequenceClock(timestamps)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("receive_batched_or_zero_interval", summary["issues"])
        self.assertIn("receive_interval_out_of_tolerance", summary["issues"])
        self.assertNotIn("receive_span_out_of_tolerance", summary["issues"])

    def test_insufficient_data_is_unreliable(self):
        summary = check_capture_30s(
            [line("one", 0, 0)], "one", FakeClock(1_000_000_000)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("insufficient_data", summary["issues"])
        self.assertIn("sample_count_mismatch", summary["issues"])

    def test_capture_parameters_are_required(self):
        summary = check(
            seconds_lines("missing"), "missing", FakeClock(1_000_000_000),
            mode="capture",
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("capture_parameters_missing", summary["issues"])

    def test_replay_never_claims_capture_time(self):
        summary = check(
            seconds_lines("replay"), "replay", FakeClock(1_000_000_000),
            mode="replay", expected_samples=31,
        )
        self.assertFalse(summary["reliable"])
        self.assertEqual(summary["mode"], "replay")
        self.assertIn("replay_without_capture_time", summary["issues"])
        self.assertEqual(summary["raw_increment"], 30)
        self.assertIsNone(summary["receive_span_ns"])
        self.assertIsNone(summary["ratio_raw_per_second"])

    def test_replay_keeps_integrity_checks(self):
        summary = check(
            seconds_lines("short", 30), "short", FakeClock(1_000_000_000),
            mode="replay", expected_samples=31,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("sample_count_mismatch", summary["issues"])
        self.assertIn("replay_without_capture_time", summary["issues"])
        self.assertEqual(summary["raw_increment"], 29)
        self.assertIsNone(summary["receive_span_ns"])

        duplicate = check(
            [line("dup", 0, 0), line("dup", 0, 1)], "dup",
            FakeClock(), mode="replay",
        )
        self.assertIn(
            "seq_missing_duplicate_or_out_of_order", duplicate["issues"]
        )

    def test_seq_duplicate_missing_and_order(self):
        for rows in ([line("x", 1, 0), line("x", 2, 1)],
                     [line("x", 0, 0), line("x", 0, 1)],
                     [line("x", 0, 0), line("x", 2, 1)],
                     [line("x", 1, 0), line("x", 0, 1)]):
            summary = check(rows, "x", FakeClock(), mode="replay")
            self.assertFalse(summary["reliable"])
            self.assertIn(
                "seq_missing_duplicate_or_out_of_order", summary["issues"]
            )

    def test_time_regression_and_duplicate(self):
        regression = check(
            [line("x", 0, 2), line("x", 1, 1)], "x", FakeClock(),
            mode="replay",
        )
        self.assertIn("time_regression", regression["issues"])
        duplicate = check(
            [line("x", 0, 2), line("x", 1, 2)], "x", FakeClock(),
            mode="replay",
        )
        self.assertIn("time_duplicate", duplicate["issues"])

    def test_invalid_truncated_and_nonfinite_input(self):
        rows = [
            MARKER + '{"run":"x",',
            MARKER,
            line("x", 0, float("nan")),
            line("x", 0, float("inf")),
        ]
        for row in rows:
            summary = check([row], "x", FakeClock(), mode="replay")
            self.assertFalse(summary["reliable"])
            self.assertIn("invalid_or_truncated_record", summary["issues"])
            self.assertEqual(summary["samples"], 0)

    def test_duplicate_json_keys_are_rejected(self):
        for payload in (
            '{"run":"x","run":"x","seq":0,"time_raw":1}',
            '{"run":"x","seq":0,"seq":1,"time_raw":1}',
        ):
            with self.assertRaises(ValueError):
                parse_line(MARKER + payload)
        summary = check(
            [MARKER + '{"run":"x","run":"x","seq":0,"time_raw":1}'],
            "x", FakeClock(), mode="replay",
        )
        self.assertIn("invalid_or_truncated_record", summary["issues"])

    def test_overflowing_input_is_rejected(self):
        huge_integer = "1" + "0" * 400
        rows = [
            MARKER + '{"run":"x","seq":0,"time_raw":1e999}',
            MARKER + '{"run":"x","seq":0,"time_raw":' + huge_integer + "}",
        ]
        for row in rows:
            summary = check([row], "x", FakeClock(), mode="replay")
            self.assertFalse(summary["reliable"])
            self.assertIn("invalid_or_truncated_record", summary["issues"])
            self.assertEqual(summary["samples"], 0)

    def test_nonfinite_increment_becomes_null(self):
        summary = analyze(
            [
                {"seq": 0, "time_raw": 1e308, "received_ns": 0},
                {"seq": 1, "time_raw": -1e308,
                 "received_ns": 1_000_000_000},
            ],
            mode="capture",
            expected_samples=2,
            expected_raw_interval=1e308,
            expected_receive_interval_ns=1_000_000_000,
            per_tolerance=1e308,
            total_tolerance=1e308,
            per_tolerance_ns=250_000_000,
            total_tolerance_ns=1_000_000_000,
        )
        self.assertIsNone(summary["raw_increment"])
        self.assertIn("nonfinite_raw_increment", summary["issues"])
        self.assertFalse(summary["reliable"])
        json.dumps(summary, allow_nan=False)

    def test_nonfinite_ratio_becomes_null(self):
        summary = analyze(
            [
                {"seq": 0, "time_raw": 0, "received_ns": 0},
                {"seq": 1, "time_raw": 1e308, "received_ns": 1},
            ],
            mode="capture",
            expected_samples=2,
            expected_raw_interval=1e308,
            expected_receive_interval_ns=1,
            per_tolerance=1e308,
            total_tolerance=1e308,
            per_tolerance_ns=1,
            total_tolerance_ns=1,
        )
        self.assertIsNone(summary["ratio_raw_per_second"])
        self.assertIn("nonfinite_ratio", summary["issues"])
        self.assertFalse(summary["reliable"])
        json.dumps(summary, allow_nan=False)

    def test_batch_arrival_is_unreliable(self):
        summary = check_capture_30s(
            seconds_lines("batch"), "batch", FakeClock(0)
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("receive_batched_or_zero_interval", summary["issues"])

    def test_run_filter_and_ignored_lines(self):
        rows = ["noise", line("other", 0, 1), line("target", 0, 10),
                line("target", 1, 11), ""]
        summary = check(rows, "target", FakeClock(), mode="replay")
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["run"], "target")
        self.assertIn("replay_without_capture_time", summary["issues"])

    def test_parse_separation(self):
        row = parse_line(line("x", 3, 1.5))
        self.assertEqual(row, {"run": "x", "seq": 3, "time_raw": 1.5})
        self.assertIsNone(parse_line("not a diagnostic"))

    def test_reader_attaches_clock_to_selected_records(self):
        records, issues = read_records(
            [line("x", 0, 0), "noise", line("other", 0, 1),
             line("x", 1, 1)],
            "x", FakeClock(7),
        )
        self.assertEqual(issues, [])
        self.assertEqual([r["received_ns"] for r in records], [0, 7])

    def test_cli_replay_output_is_strict_and_has_no_capture_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clock.jsonl"
            path.write_text("\n".join(seconds_lines("cli")) + "\n",
                            encoding="utf-8")
            output = io.StringIO()
            old_argv = sys.argv
            sys.argv = ["check_clock.py", str(path), "--run", "cli",
                        "--expected-samples", "31"]
            try:
                with contextlib.redirect_stdout(output):
                    code = main()
            finally:
                sys.argv = old_argv

        text = output.getvalue()
        self.assertEqual(code, 1)
        summary = json.loads(text)
        self.assertEqual(summary["mode"], "replay")
        self.assertFalse(summary["reliable"])
        self.assertIn("replay_without_capture_time", summary["issues"])
        self.assertEqual(summary["raw_increment"], 30)
        self.assertIsNone(summary["receive_span_ns"])
        self.assertIsNone(summary["ratio_raw_per_second"])
        self.assertNotIn(str(path), text)

    def test_cli_does_not_echo_malformed_lines_or_paths(self):
        secret = "DO_NOT_ECHO_THIS_PAYLOAD"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clock.jsonl"
            path.write_text(MARKER + '{"run":"x","secret":"' + secret + '"\n',
                            encoding="utf-8")
            output = io.StringIO()
            old_argv = sys.argv
            sys.argv = ["check_clock.py", str(path), "--run", "x"]
            try:
                with contextlib.redirect_stdout(output):
                    code = main()
            finally:
                sys.argv = old_argv

        text = output.getvalue()
        self.assertEqual(code, 1)
        summary = json.loads(text)
        self.assertIn("invalid_or_truncated_record", summary["issues"])
        self.assertNotIn(secret, text)
        self.assertNotIn(str(path), text)


if __name__ == "__main__":
    unittest.main()
