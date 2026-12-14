import itertools
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.clock_incremental import (
    LOGS_DIR,
    SERVER_LOG_ERROR,
    SYNTHETIC_PREFIX,
    synthetic_file_path,
    read_incremental_clock,
    write_synthetic_clock,
)
from tools.check_clock import MARKER

SERVER_PREFIX = "[2000-01-01] [00:00:00] [SCRIPT SV] [info] "


def line_bytes(run, seq, raw=None):
    raw = seq if raw is None else raw
    payload = json.dumps(
        {"run": run, "seq": seq, "time_raw": raw},
        separators=(",", ":"),
    )
    return (MARKER + payload + "\n").encode("utf-8")


def server_line_bytes(run, seq, raw=None, ending="\n"):
    raw = seq if raw is None else raw
    payload = json.dumps(
        {"run": run, "seq": seq, "time_raw": raw},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return (SERVER_PREFIX + MARKER + payload + ending).encode("utf-8")


class Driver:
    """在读取器 sleep 时推进模拟时钟并执行下一次文件动作。"""

    def __init__(self, path):
        self.path = path
        self.now_ns = 0
        self.actions = []
        self.sleep_requests = []
        self.idle_advance_ns = 2_000_000_000

    def clock(self):
        return self.now_ns

    def append(self, data, advance_ns=0):
        self.actions.append(("append", advance_ns, data))

    def truncate(self, size, advance_ns=0):
        self.actions.append(("truncate", advance_ns, size))

    def sleep(self, seconds):
        self.sleep_requests.append(seconds)
        if self.actions:
            kind, advance_ns, value = self.actions.pop(0)
        else:
            kind, advance_ns, value = "none", self.idle_advance_ns, None
        self.now_ns += advance_ns
        if kind == "append":
            with open(self.path, "ab") as stream:
                stream.write(value)
                stream.flush()
        elif kind == "truncate":
            os.truncate(self.path, value)


class SequenceClock:
    def __init__(self, values):
        self.values = iter(values)

    def __call__(self):
        return next(self.values)


class WarpClock:
    def __init__(self):
        self.now_ns = 0

    def clock(self):
        return self.now_ns

    def sleep(self, seconds):
        self.now_ns += int(seconds * 1_000_000_000)


class IncrementalClockTests(unittest.TestCase):
    def make_synthetic_file(self):
        handle, name = tempfile.mkstemp(
            dir=str(LOGS_DIR), prefix=SYNTHETIC_PREFIX, suffix=".jsonl"
        )
        os.close(handle)
        path = Path(name)
        self.addCleanup(path.unlink, missing_ok=True)
        return path

    def test_valid_live_incremental_seconds(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(31):
            driver.append(line_bytes("live", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "live", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertTrue(summary["reliable"])
        self.assertEqual(summary["samples"], 31)
        self.assertEqual(summary["raw_increment"], 30)
        self.assertEqual(summary["receive_span_ns"], 30_000_000_000)
        self.assertEqual(summary["min_receive_interval_ns"], 1_000_000_000)
        self.assertEqual(summary["max_receive_interval_ns"], 1_000_000_000)
        self.assertAlmostEqual(summary["ratio_raw_per_second"], 1.0)

    def test_server_prefix_valid_31_samples_uses_receive_clock(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(31):
            driver.append(server_line_bytes("live", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "live", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, server_prefix=True,
        )
        self.assertTrue(summary["reliable"])
        self.assertEqual(summary["samples"], 31)
        self.assertEqual(summary["raw_increment"], 30)
        self.assertEqual(summary["receive_span_ns"], 30_000_000_000)
        self.assertEqual(summary["min_receive_interval_ns"], 1_000_000_000)
        self.assertEqual(summary["max_receive_interval_ns"], 1_000_000_000)

    def test_server_prefix_batch_fails_interval_check(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        batch = b"".join(server_line_bytes("batch", seq) for seq in range(31))
        driver.append(batch, 1_000_000_000)

        summary = read_incremental_clock(
            path, "batch", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, server_prefix=True,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("receive_batched_or_zero_interval", summary["issues"])
        self.assertEqual(summary["samples"], 31)
        self.assertEqual(summary["receive_span_ns"], 0)

    def test_single_read_batch_shares_receive_time_in_both_modes(self):
        for server_prefix, factory in (
            (False, line_bytes),
            (True, server_line_bytes),
        ):
            with self.subTest(server_prefix=server_prefix):
                path = self.make_synthetic_file()
                data = b"".join(factory("onebatch", seq) for seq in range(31))
                path.write_bytes(data)
                clock = itertools.count(0, 1_000_000_000).__next__

                summary = read_incremental_clock(
                    path, "onebatch", clock=clock,
                    sleep=lambda seconds: None, timeout_s=100, poll_s=0.01,
                    server_prefix=server_prefix,
                )
                self.assertFalse(summary["reliable"])
                self.assertEqual(summary["samples"], 31)
                self.assertEqual(summary["receive_span_ns"], 0)
                self.assertIn(
                    "receive_batched_or_zero_interval", summary["issues"]
                )

    def test_cross_batch_residual_shares_completion_batch_time(self):
        for server_prefix, factory in (
            (False, line_bytes),
            (True, server_line_bytes),
        ):
            with self.subTest(server_prefix=server_prefix):
                path = self.make_synthetic_file()
                first = factory("split", 0)
                second = factory("split", 1)
                split_at = len(first) // 2
                path.write_bytes(first[:split_at])
                chunks = [first[split_at:] + second]

                def sleep(seconds):
                    if chunks:
                        with open(path, "ab") as stream:
                            stream.write(chunks.pop(0))
                            stream.flush()

                clock = itertools.count(0, 1_000_000_000).__next__
                summary = read_incremental_clock(
                    path, "split", clock=clock, sleep=sleep,
                    timeout_s=100, poll_s=0.01, expected_samples=2,
                    server_prefix=server_prefix,
                )
                self.assertFalse(summary["reliable"])
                self.assertEqual(summary["samples"], 2)
                self.assertEqual(summary["receive_span_ns"], 0)
                self.assertIn(
                    "receive_batched_or_zero_interval", summary["issues"]
                )

    def test_compare_units_both_formats_and_multipliers(self):
        cases = (
            (False, list(range(31)), "seconds_candidate"),
            (True, list(range(31)), "seconds_candidate"),
            (False, [i * 1000 for i in range(31)],
             "milliseconds_candidate"),
            (True, [i * 1000 for i in range(31)],
             "milliseconds_candidate"),
        )
        for server_prefix, values, expected in cases:
            with self.subTest(server_prefix=server_prefix, expected=expected):
                path = self.make_synthetic_file()
                driver = Driver(path)
                for seq, raw in enumerate(values):
                    if server_prefix:
                        data = server_line_bytes("units", seq, raw)
                    else:
                        data = line_bytes("units", seq, raw)
                    driver.append(data, 1_000_000_000)

                summary = read_incremental_clock(
                    path, "units", clock=driver.clock, sleep=driver.sleep,
                    timeout_s=40, poll_s=0.01,
                    server_prefix=server_prefix, compare_units=True,
                )
                self.assertEqual(
                    summary["unit_comparison"]["hypothesis"], expected
                )
                self.assertEqual(
                    summary["unit_comparison"]["seconds"]["reliable"],
                    expected == "seconds_candidate",
                )
                self.assertEqual(
                    summary["unit_comparison"]["milliseconds"]["reliable"],
                    expected == "milliseconds_candidate",
                )
                self.assertNotIn("records", summary["unit_comparison"])
                if expected == "milliseconds_candidate":
                    self.assertFalse(summary["reliable"])
                    self.assertIn(
                        "raw_interval_out_of_tolerance", summary["issues"]
                    )
                else:
                    self.assertTrue(summary["reliable"])

    def test_compare_units_deadline_exactly_after_last_parse(self):
        # 31 条每秒到达；最后一条 batch 在截止前，post-check 恰好到截止。
        times = [0, 0, 0]
        for second in range(1, 31):
            times.extend([second * 1_000_000_000] * 3)
        times.extend([
            30_999_000_000,
            31_000_000_000,
            31_500_000_000,
        ])

        cases = (
            (31.5, "unknown", True),
            (32.0, "seconds_candidate", False),
        )
        for timeout_s, expected_hypothesis, expect_timeout in cases:
            with self.subTest(timeout_s=timeout_s):
                path = self.make_synthetic_file()
                lines = [
                    server_line_bytes("deadline", seq)
                    for seq in range(31)
                ]
                pending = list(lines)

                def sleep(seconds):
                    if pending:
                        with open(path, "ab") as stream:
                            stream.write(pending.pop(0))
                            stream.flush()

                summary = read_incremental_clock(
                    path, "deadline", clock=SequenceClock(times),
                    sleep=sleep, timeout_s=timeout_s, poll_s=0.01,
                    server_prefix=True, compare_units=True,
                )
                self.assertEqual(summary["samples"], 31)
                self.assertEqual(
                    summary["receive_span_ns"], 30_000_000_000
                )
                self.assertEqual(
                    summary["unit_comparison"]["hypothesis"],
                    expected_hypothesis,
                )
                if expect_timeout:
                    self.assertIn("timeout", summary["issues"])
                    self.assertIn(
                        "timeout", summary["unit_comparison"]["seconds"]["issues"]
                    )
                    self.assertIn(
                        "timeout",
                        summary["unit_comparison"]["milliseconds"]["issues"],
                    )
                    self.assertFalse(summary["reliable"])
                else:
                    self.assertNotIn("timeout", summary["issues"])
                    self.assertTrue(summary["reliable"])

    def test_compare_units_bad_line_is_unknown(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        bad = MARKER.encode("utf-8") + b'{"run":"bad",\n'
        driver.append(bad + line_bytes("units", 0), 1_000_000_000)
        for seq in range(1, 31):
            driver.append(line_bytes("units", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "units", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, compare_units=True,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("invalid_or_truncated_record", summary["issues"])
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "unknown"
        )

    def test_compare_units_residual_is_unknown(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(30):
            driver.append(line_bytes("units", seq), 1_000_000_000)
        driver.append(line_bytes("units", 30)[:-1], 1_000_000_000)

        summary = read_incremental_clock(
            path, "units", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, compare_units=True,
        )
        self.assertIn("tail_truncated_or_incomplete", summary["issues"])
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "unknown"
        )

    def test_compare_units_batch_is_unknown(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        batch = b"".join(line_bytes("units", seq) for seq in range(31))
        driver.append(batch, 1_000_000_000)

        summary = read_incremental_clock(
            path, "units", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, compare_units=True,
        )
        self.assertIn(
            "receive_batched_or_zero_interval", summary["issues"]
        )
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "unknown"
        )

    def test_compare_units_timeout_is_unknown(self):
        path = self.make_synthetic_file()
        driver = Driver(path)

        summary = read_incremental_clock(
            path, "units", clock=driver.clock, sleep=driver.sleep,
            timeout_s=10, poll_s=0.01, compare_units=True,
        )
        self.assertIn("timeout", summary["issues"])
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "unknown"
        )

    def test_compare_units_default_has_no_extra_field(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(31):
            driver.append(line_bytes("units", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "units", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertNotIn("unit_comparison", summary)

    def test_compare_units_rejects_other_sample_counts(self):
        path = self.make_synthetic_file()
        with self.assertRaises(ValueError):
            read_incremental_clock(
                path, "units", compare_units=True, expected_samples=2,
                sleep=lambda seconds: None,
            )

    def test_compare_units_open_failure_is_unknown(self):
        path = self.make_synthetic_file()
        with patch("tools.clock_incremental.open", side_effect=OSError):
            summary = read_incremental_clock(
                path, "units", compare_units=True,
                sleep=lambda seconds: None,
            )
        self.assertIn("file_open_failed", summary["issues"])
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "unknown"
        )

    def test_server_prefix_chunked_crlf_and_utf8(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        first = server_line_bytes("合成批次", 0, ending="\r\n")
        second = server_line_bytes("合成批次", 1, ending="\r\n")
        split_utf8 = first.index("合".encode("utf-8")) + 1
        split_crlf = first.index(b"\r\n") + 1
        driver.append(first[:split_utf8], 1_000_000_000)
        driver.append(first[split_utf8:split_crlf], 1_000_000_000)
        driver.append(first[split_crlf:], 1_000_000_000)
        driver.append(second, 1_000_000_000)

        summary = read_incremental_clock(
            path, "合成批次", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, expected_samples=2,
            server_prefix=True,
        )
        self.assertTrue(summary["reliable"])
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["receive_span_ns"], 1_000_000_000)

    def test_server_prefix_same_chunk_multiple_lines(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        first = server_line_bytes("multi", 0)
        second = server_line_bytes("multi", 1)
        driver.append(first + second, 1_000_000_000)

        summary = read_incremental_clock(
            path, "multi", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, expected_samples=2,
            server_prefix=True,
        )
        self.assertEqual(summary["samples"], 2)
        self.assertFalse(summary["reliable"])
        self.assertIn("receive_batched_or_zero_interval", summary["issues"])

    def test_server_prefix_ignores_bad_channel_bare_and_other_run(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        valid0 = server_line_bytes("target", 0)
        valid1 = server_line_bytes("target", 1)
        wrong_channel = valid0.replace(b"[SCRIPT SV]", b"[SCRIPT CL]")
        bare = line_bytes("target", 0)
        other = server_line_bytes("other", 0)
        driver.append(valid0 + wrong_channel + bare + other, 1_000_000_000)
        driver.append(valid1, 1_000_000_000)

        summary = read_incremental_clock(
            path, "target", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, expected_samples=2,
            server_prefix=True,
        )
        self.assertTrue(summary["reliable"])
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["receive_span_ns"], 1_000_000_000)

    def test_server_prefix_bad_utf8_is_fixed_error_and_not_sample(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        corrupt = (
            SERVER_PREFIX.encode("utf-8") + MARKER.encode("utf-8")
            + b'{"run":"bad","seq":0,"time_raw":1}\xff\n'
        )
        driver.append(corrupt + server_line_bytes("good", 0), 1_000_000_000)
        driver.append(server_line_bytes("good", 1), 1_000_000_000)

        summary = read_incremental_clock(
            path, "good", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01, expected_samples=2,
            server_prefix=True,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn(SERVER_LOG_ERROR, summary["issues"])
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["receive_span_ns"], 1_000_000_000)

    def test_server_prefix_tail_residual_not_counted(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        driver.append(server_line_bytes("tail", 0), 1_000_000_000)
        driver.append(server_line_bytes("tail", 1)[:-1], 1_000_000_000)

        summary = read_incremental_clock(
            path, "tail", clock=driver.clock, sleep=driver.sleep,
            timeout_s=10, poll_s=0.01, expected_samples=2,
            server_prefix=True,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("timeout", summary["issues"])
        self.assertIn("tail_truncated_or_incomplete", summary["issues"])
        self.assertEqual(summary["samples"], 1)

    def test_deadline_rejects_last_second_arrival(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(31):
            driver.append(line_bytes("late", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "late", clock=driver.clock, sleep=driver.sleep,
            timeout_s=30.5, poll_s=1.0,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("timeout", summary["issues"])
        self.assertEqual(summary["samples"], 30)
        self.assertLessEqual(driver.sleep_requests[-1], 0.5)

    def test_fragmented_write_is_completed_before_timestamp(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        first = line_bytes("frag", 0)
        driver.append(first[:10], 0)
        driver.append(first[10:], 1_000_000_000)
        for seq in range(1, 31):
            driver.append(line_bytes("frag", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "frag", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertTrue(summary["reliable"])
        self.assertEqual(summary["samples"], 31)
        self.assertEqual(summary["receive_span_ns"], 30_000_000_000)
        self.assertEqual(summary["min_receive_interval_ns"], 1_000_000_000)

    def test_irrelevant_lines_are_ignored(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        noise = b"noise line\n" + line_bytes("other", 0)
        driver.append(noise + line_bytes("target", 0), 1_000_000_000)
        for seq in range(1, 31):
            driver.append(line_bytes("target", seq), 1_000_000_000)

        summary = read_incremental_clock(
            path, "target", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertTrue(summary["reliable"])
        self.assertEqual(summary["samples"], 31)
        self.assertEqual(summary["receive_span_ns"], 30_000_000_000)

    def test_batched_flush_is_unreliable(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        batch = b"".join(line_bytes("batch", seq) for seq in range(31))
        driver.append(batch, 1_000_000_000)

        summary = read_incremental_clock(
            path, "batch", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn(
            "receive_batched_or_zero_interval", summary["issues"]
        )
        self.assertEqual(summary["samples"], 31)
        self.assertEqual(summary["receive_span_ns"], 0)

    def test_tail_truncation_is_reported(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(30):
            driver.append(line_bytes("tail", seq), 1_000_000_000)
        driver.append(MARKER.encode("utf-8") + b'{"run":"tail",', 1_000_000_000)

        summary = read_incremental_clock(
            path, "tail", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("timeout", summary["issues"])
        self.assertIn("tail_truncated_or_incomplete", summary["issues"])
        self.assertEqual(summary["samples"], 30)

    def test_truncated_file_is_reported(self):
        path = self.make_synthetic_file()
        driver = Driver(path)
        for seq in range(10):
            driver.append(line_bytes("cut", seq), 1_000_000_000)
        driver.truncate(0, 1_000_000_000)

        summary = read_incremental_clock(
            path, "cut", clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("file_truncated", summary["issues"])
        self.assertLess(summary["samples"], 31)

    def test_file_replacement_is_reported(self):
        path = self.make_synthetic_file()
        real = os.stat(path)
        values = list(real)
        values[1] = real.st_ino + 1
        replaced = os.stat_result(values)

        summary = read_incremental_clock(
            path, "replace", clock=lambda: 0, sleep=lambda seconds: None,
            timeout_s=1, poll_s=0, path_stat=lambda path: replaced,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("file_replaced", summary["issues"])
        self.assertEqual(summary["samples"], 0)

    def test_timeout_is_reported(self):
        path = self.make_synthetic_file()
        driver = Driver(path)

        summary = read_incremental_clock(
            path, "empty", clock=driver.clock, sleep=driver.sleep,
            timeout_s=10, poll_s=0.01,
        )
        self.assertFalse(summary["reliable"])
        self.assertIn("timeout", summary["issues"])
        self.assertEqual(summary["samples"], 0)

    def test_reader_rejects_non_synthetic_paths(self):
        with self.assertRaises(ValueError):
            synthetic_file_path(LOGS_DIR / "real_game_log.txt")
        with self.assertRaises(ValueError):
            synthetic_file_path(Path(tempfile.gettempdir()) / "x.jsonl")

    def test_writer_emits_expected_sequence(self):
        path = self.make_synthetic_file()
        warp = WarpClock()
        result = write_synthetic_clock(
            path, "writer", count=3, interval_s=1.0,
            clock=warp.clock, sleep=warp.sleep,
        )
        self.assertEqual(result["count"], 3)
        rows = [
            json.loads(line[len(MARKER):])
            for line in path.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual([row["seq"] for row in rows], [0, 1, 2])
        self.assertEqual([row["time_raw"] for row in rows], [0, 1, 2])
        self.assertTrue(all(row["run"] == "writer" for row in rows))


if __name__ == "__main__":
    unittest.main()
