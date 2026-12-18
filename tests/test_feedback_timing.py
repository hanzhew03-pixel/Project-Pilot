import unittest

from tools.feedback_timing import (
    RING_LINES, VERSION, RingState, TIMEOUT_NS, _parse_and_apply,
    parse_ring, render_ring, run_scenario,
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
        state = RingState()
        ticks = [1000]

        def clock():
            ticks[0] += 10
            return ticks[0]

        good = render_ring([(0, 50), (1, 60)])
        _parse_and_apply(state, good, 900, 950, 960, accept_clock=clock)
        self.assertEqual(state.next_expected, 2)
        feedback = state.last_feedback_ns
        gaps = list(state.gaps_ns)
        # Partial line must be rejected without acceptance or feedback refresh.
        partial = good[:-1]
        result = _parse_and_apply(state, partial, 1000, 1040, 1050, accept_clock=clock)
        self.assertTrue(result["rejected"])
        self.assertEqual(state.reject_count, 1)
        self.assertEqual(state.next_expected, 2)
        self.assertEqual(state.last_feedback_ns, feedback)
        self.assertEqual(state.gaps_ns, gaps)
        # Same complete snapshot read again: old rows ignored, no refresh.
        count_before = state.duplicate_rows_ignored
        result = _parse_and_apply(state, good, 1100, 1140, 1150, accept_clock=clock)
        self.assertFalse(result["rejected"])
        self.assertEqual(result["accepted"], 0)
        self.assertEqual(state.next_expected, 2)
        self.assertEqual(state.last_feedback_ns, feedback)
        self.assertEqual(state.gaps_ns, gaps)
        self.assertEqual(state.duplicate_rows_ignored, count_before + 2)
        self.assertEqual(len(state.accepted), 2)
        # New two-row batch accepted together; gap is from prior last feedback.
        newer = render_ring([(0, 50), (1, 60), (2, 70), (3, 80)])
        _parse_and_apply(state, newer, 1200, 1240, 1250, accept_clock=clock)
        self.assertEqual(state.next_expected, 4)
        self.assertEqual(state.accepted[-1]["seq"], 3)
        self.assertEqual(len(state.batches[-1:]), 1)
        self.assertEqual(state.batches[-1]["count"], 2)
        self.assertEqual(state.batches[-1]["first_seq"], 2)
        self.assertEqual(len(state.gaps_ns), 1)
        self.assertGreater(state.last_feedback_ns, feedback)

    def test_timeout_flag_and_missing_sequence(self):
        state = RingState()
        state.next_expected = 1
        state.last_feedback_ns = 1_000_000_000
        # seq 1 missing, accepted seq 2 after 300 ms.
        raw = render_ring([(2, 5)])
        _parse_and_apply(state, raw, 1_300_000_000, 1_300_001_000,
                         1_300_002_000, accept_clock=lambda: 1_300_003_000)
        self.assertEqual(state.missing, 1)
        self.assertEqual(len(state.timeout_gaps), 1)
        self.assertGreater(state.timeout_gaps[0]["gap_ns"], TIMEOUT_NS)
        self.assertEqual(state.timeout_gaps[0]["after_seq"], 1)
        self.assertEqual(state.timeout_gaps[0]["next_seq"], 2)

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
