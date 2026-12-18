import unittest
from unittest.mock import patch

from tools.feedback_timing import (
    RING_LINES, VERSION, RingState, TIMEOUT_NS, _check_timeouts, _parse_and_apply,
    main, parse_ring, render_ring, run_scenario,
)


class FeedbackTimingTests(unittest.TestCase):
    def test_render_parse_and_partial(self):
        rows = [(i, 1000 + i) for i in range(RING_LINES + 3)]
        raw = render_ring(rows)
        parsed = parse_ring(raw)
        self.assertEqual(parsed, rows[-RING_LINES:])
        self.assertGreaterEqual(VERSION, "1.0.0")
        for bad in (raw[:-1], b"0 abc\n", b"0 1 2\n", b"\xff\xfe\n", b"", None):
            with self.assertRaises(ValueError):
                parse_ring(bad)

    def test_partial_and_duplicate_never_refresh_feedback(self):
        ticks = [1000]

        def clock():
            ticks[0] += 10
            return ticks[0]

        state = RingState(clock)
        good = render_ring([(0, 50), (1, 60)])
        _parse_and_apply(state, good, 900, 950)
        self.assertEqual(state.next_expected, 2)
        feedback = state.last_feedback_ns
        gaps = list(state.gaps_ns)
        # Partial line must be rejected without acceptance or feedback refresh.
        partial = good[:-1]
        result = _parse_and_apply(state, partial, 1000, 1040)
        self.assertTrue(result["rejected"])
        self.assertEqual(state.reject_count, 1)
        self.assertEqual(state.next_expected, 2)
        self.assertEqual(state.last_feedback_ns, feedback)
        self.assertEqual(state.gaps_ns, gaps)
        # Same complete snapshot read again: old rows ignored, no refresh.
        count_before = state.duplicate_rows_ignored
        result = _parse_and_apply(state, good, 1100, 1140)
        self.assertFalse(result["rejected"])
        self.assertEqual(result["accepted"], 0)
        self.assertEqual(state.next_expected, 2)
        self.assertEqual(state.last_feedback_ns, feedback)
        self.assertEqual(state.gaps_ns, gaps)
        self.assertEqual(state.duplicate_rows_ignored, count_before + 2)
        self.assertEqual(len(state.accepted), 2)
        # New two-row batch accepted together; gap is from prior last feedback.
        newer = render_ring([(0, 50), (1, 60), (2, 70), (3, 80)])
        _parse_and_apply(state, newer, 1200, 1240)
        self.assertEqual(state.next_expected, 4)
        self.assertEqual(state.accepted[-1]["seq"], 3)
        self.assertEqual(len(state.batches[-1:]), 1)
        self.assertEqual(state.batches[-1]["count"], 2)
        self.assertEqual(state.batches[-1]["first_seq"], 2)
        self.assertEqual(len(state.gaps_ns), 1)
        self.assertGreater(state.last_feedback_ns, feedback)

    def test_timeout_flag_and_missing_sequence(self):
        state = RingState(iter([1_300_002_000, 1_300_003_000]).__next__)
        state.next_expected = 1
        state.last_feedback_ns = 1_000_000_000
        # seq 1 missing, accepted seq 2 after 300 ms.
        raw = render_ring([(2, 5)])
        _parse_and_apply(state, raw, 1_300_000_000, 1_300_001_000)
        self.assertEqual(state.missing, 1)
        self.assertEqual(len(state.timeout_gaps), 1)
        self.assertGreater(state.timeout_gaps[0]["gap_ns"], TIMEOUT_NS)
        self.assertEqual(state.timeout_gaps[0]["after_seq"], 0)
        self.assertEqual(state.timeout_gaps[0]["next_seq"], 2)

    def test_parse_completion_follows_parser(self):
        ticks = [10]

        def parse(raw):
            ticks[0] += 100
            return parse_ring(raw)

        state = RingState(lambda: ticks[0])
        with patch("tools.feedback_timing.parse_ring", parse):
            _parse_and_apply(state, b"", 0, 1)
            _parse_and_apply(state, b"0 1\n", 2, 3)
        self.assertEqual(state.first_new_content_ns, 3)
        self.assertEqual(state.first_complete_parse_ns, 110)
        self.assertLessEqual(state.first_complete_parse_ns, state.first_accept_ns)

    def test_timeout_boundaries(self):
        gaps = [{"after_seq": i, "next_seq": i + 1} for i in range(0, 36, 6)]
        self.assertFalse(_check_timeouts(gaps, "prod_alt", 6, 37, None, 13, 360_000_000))
        self.assertTrue(_check_timeouts(gaps[:-1], "prod_alt", 6, 37, None, 13, 360_000_000))
        self.assertTrue(_check_timeouts(gaps[:1], "control", 6, 241, None, 13, 360_000_000))
        self.assertTrue(_check_timeouts(gaps[:1], "prod_alt", 1, 37, "reader_pause",
                                        13, 360_000_000))

    def test_cli_fails_for_unexpected_control_stall(self):
        with patch("sys.argv", ["feedback_timing", "--scenario", "control_six"]), \
                patch("tools.feedback_timing.BASE_SCENARIOS", [("control_six", "control", 6, 7, None)]), \
                patch("tools.feedback_timing.CONTROL_INTERVAL_NS", 50_000_000), \
                patch("builtins.print"):
            self.assertEqual(main(), 1)

    def test_writer_failure_propagates(self):
        with patch("tools.feedback_timing._write_file", side_effect=OSError("write failed")):
            with self.assertRaisesRegex(OSError, "write failed"):
                run_scenario("error", "control", samples=3)

    def test_last_short_batch_drained(self):
        result = run_scenario("tail", "control", 6, 9)
        self.assertEqual(result["last_feedback_seq"], 8)
        self.assertEqual(result["samples_accepted"], 9)
        self.assertEqual(result["unexpected"], [])

    def test_injection_signatures(self):
        for fault in ("write_interrupted", "reader_pause", "batch_merge"):
            with self.subTest(fault=fault):
                result = run_scenario(fault, "prod_alt", 1, 6, fault, inject_after=1)
                self.assertEqual(result["unexpected"], [])
                window = result["fault_window"]
                self.assertEqual(window["gap_after_seq"], 1)
                self.assertLessEqual(window["first_complete_parse_ms"], window["next_accept_ms"])
                if fault == "write_interrupted":
                    self.assertGreater(result["reject_count"], 0)
                    self.assertLess(window["first_new_content_ms"], window["complete_write_start_ms"])
                elif fault == "reader_pause":
                    self.assertLess(window["write_return_ms"], window["pause_end_ms"])
                else:
                    a, b, c = window["merged_generation_offsets_ms"]
                    self.assertGreaterEqual(b - a, 99.99)
                    self.assertGreaterEqual(c - b, 116.66)
                    self.assertLessEqual(c, window["write_start_ms"])

    def test_control_integration_and_expected_injection(self):
        short = run_scenario("unit_control", "control", 1, 20, None)
        self.assertEqual(short["samples_generated"], 20)
        self.assertEqual(short["samples_accepted"], 20)
        self.assertEqual(short["missing"], 0)
        self.assertEqual(short["duplicate_accepts"], 0)
        self.assertEqual(short["reject_count"], 0)
        self.assertEqual(short["unexpected"], [])
        self.assertEqual(short["timeouts_over_250ms"], 0)
        injected = run_scenario("unit_pause", "prod_alt", 1, 8, "producer_pause",
                                window_ns=260_000_000, inject_after=1)
        self.assertEqual(injected["samples_accepted"], 8)
        self.assertEqual(injected["missing"], 0)
        self.assertEqual(injected["duplicate_accepts"], 0)
        self.assertGreaterEqual(injected["timeouts_over_250ms"], 1)
        self.assertTrue(any("producer_pause" in x for x in injected["expected_injections"]))
        self.assertEqual(injected["unexpected"], [])
        self.assertIsNotNone(injected["fault_window"])
        self.assertGreater(injected["fault_window"]["gap_ms"], 250)
        self.assertIsNotNone(injected["fault_window"]["first_complete_parse_ms"])


if __name__ == "__main__":
    unittest.main()
