import io
import json
import unittest
from unittest.mock import patch

from tools.observation_rate import main, summarize


def obs(seq, time_ms, source="synthetic_source", pos=None, vel=None, grounded=True):
    return dict(
        source=source, seq=seq, time_s=time_ms / 1000.0,
        position=[0.0, 0.0, 0.0] if pos is None else pos,
        velocity=[0.0, 0.0, 0.0] if vel is None else vel,
        grounded=grounded,
    )


class ObservationRateTests(unittest.TestCase):
    def test_50ms_sequence_is_20hz_with_identical_static_state(self):
        rows = [obs(i, i * 50) for i in range(21)]
        result = summarize(rows)
        self.assertEqual(result["accepted_source_observations"], 21)
        self.assertEqual(result["positive_intervals"], 20)
        self.assertEqual((result["duplicates"], result["rollbacks"], result["zero_intervals"]), (0, 0, 0))
        self.assertEqual(result["frequency_hz"], 20.0)
        self.assertEqual((result["median_ms"], result["p95_ms"], result["max_ms"]), (50.0, 50.0, 50.0))

    def test_109ms_sequence_is_about_9hz(self):
        rows = [obs(i, i * 109) for i in range(10)]
        result = summarize(rows)
        self.assertEqual(result["frequency_hz"], 9.1743)
        self.assertEqual((result["median_ms"], result["p95_ms"], result["max_ms"]), (109.0, 109.0, 109.0))

    def test_duplicate_reads_never_add_observations(self):
        rows = [obs(i, i * 50) for i in range(8)]
        result = summarize(rows + rows + rows[:3])
        self.assertEqual(result["accepted_source_observations"], 8)
        self.assertEqual(result["positive_intervals"], 7)
        self.assertEqual(result["duplicates"], 11)
        self.assertEqual(result["rollbacks"], 0)
        self.assertEqual(result["frequency_hz"], 20.0)
        self.assertEqual(result["max_ms"], 50.0)

    def test_batch_arrival_uses_source_timestamps_not_arrival_batches(self):
        # Distinct observations may be delivered together; rereading the batch is duplicate.
        b1 = [obs(0, 0), obs(1, 50), obs(2, 100)]
        b2 = [obs(3, 150), obs(4, 200)]
        result = summarize(b1 + b2 + b2)
        self.assertEqual(result["accepted_source_observations"], 5)
        self.assertEqual(result["positive_intervals"], 4)
        self.assertEqual(result["duplicates"], 2)
        self.assertEqual(result["frequency_hz"], 20.0)

    def test_pause_is_not_filled_or_interpolated(self):
        rows = [obs(i, t) for i, t in enumerate((0, 50, 100, 600, 650))]
        result = summarize(rows)
        self.assertEqual(result["accepted_source_observations"], 5)
        self.assertEqual(result["positive_intervals"], 4)
        self.assertEqual((result["median_ms"], result["p95_ms"], result["max_ms"]), (50.0, 500.0, 500.0))
        self.assertEqual(result["span_s"], 0.65)
        self.assertEqual(result["frequency_hz"], 6.1538)

    def test_rollback_is_excluded_without_reordering(self):
        rows = [obs(0, 0), obs(1, 50), obs(2, 100), obs(3, 80), obs(4, 150)]
        result = summarize(rows)
        self.assertEqual(result["accepted_source_observations"], 4)
        self.assertEqual(result["positive_intervals"], 3)
        self.assertEqual(result["rollbacks"], 1)
        self.assertEqual(result["duplicates"], 0)
        self.assertEqual(result["span_s"], 0.15)
        self.assertEqual(result["frequency_hz"], 20.0)
        self.assertEqual(result["max_ms"], 50.0)

    def test_zero_interval_listed_separately_and_not_inflating_frequency(self):
        rows = [obs(0, 0), obs(1, 50), obs(2, 50), obs(3, 100)]
        result = summarize(rows)
        self.assertEqual(result["accepted_source_observations"], 4)
        self.assertEqual(result["positive_intervals"], 2)
        self.assertEqual(result["zero_intervals"], 1)
        self.assertEqual(result["frequency_hz"], 20.0)
        self.assertEqual(result["max_ms"], 50.0)

    def test_segment_identity_must_be_stable_even_on_duplicate(self):
        for field in ("session", "run_id", "map"):
            first = dict(obs(0, 0), **{field: "a"})
            for second in (dict(obs(1, 50), **{field: "b"}), dict(obs(0, 0), **{field: "b"}),
                           obs(1, 50), dict(obs(1, 50), **{field: None})):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    summarize([first, second])
        with self.assertRaises(ValueError):
            summarize([obs(0, 0), dict(obs(1, 50), session="s")])

    def test_reused_seq_cannot_hide_conflicting_time_or_state(self):
        for changed in (obs(1, 950), obs(1, 50, pos=[1, 0, 0]),
                        obs(1, 50, vel=[0, 0, 2]), obs(1, 50, grounded=False)):
            with self.assertRaises(ValueError):
                summarize([obs(0, 0), obs(1, 50), changed])

    def test_arrival_metadata_does_not_change_sample_identity(self):
        rows = [dict(obs(i, i * 50), session="a", run_id="b") for i in range(2)]
        data = summarize(rows + [dict(rows[1], arrival_ms=300)])
        self.assertEqual((data["frequency_hz"], data["duplicates"]), (20, 1))
        self.assertNotIn("session", data)
        self.assertNotIn("run_id", data)

    def test_unrepresentable_values_never_produce_infinite_json(self):
        for t in (10**400, 2**53 + 1, 1e308, 5e-324):
            with self.assertRaises(ValueError):
                summarize([obs(0, 0), dict(obs(1, 0), time_s=t)])

    def test_custom_source_is_not_echoed(self):
        data = summarize([obs(0, 0, source="local-only")])
        self.assertEqual(data["source"], "other")
        self.assertIsNone(data["frequency_hz"])

    def test_cli_duplicate_json_keys_are_rejected_without_echo(self):
        raw = json.dumps(obs(1, 50))[:-1] + ', "seq": 2}\n'
        with patch("sys.stdin", io.StringIO(raw)), patch("sys.stdout", io.StringIO()) as out:
            with self.assertRaises(SystemExit) as status:
                main([])
            self.assertEqual(status.exception.code, 2)
            self.assertEqual(out.getvalue(), "")

    def test_invalid_or_mixed_records_rejected(self):
        for bad in (dict(obs(0, 0), source=" "), dict(obs(0, 0), seq=-1),
                    dict(obs(0, 0), time_s=float("nan")), dict(obs(0, 0), grounded=1),
                    dict(obs(0, 0), position=[0, 0])):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    summarize([bad])
        with self.assertRaises(ValueError):
            summarize([obs(0, 0, source="a"), obs(1, 50, source="b")])


if __name__ == "__main__":
    unittest.main()
