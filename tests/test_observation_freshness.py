import unittest

from tools.observation_freshness import summarize_freshness


def obs(seq, time_ms, origin="server_snapshot", update=None, source="synthetic_source",
        pos=None, vel=None, grounded=True, **extra):
    record = dict(
        source=source,
        seq=seq,
        time_s=time_ms / 1000.0,
        position=[0.0, 0.0, 0.0] if pos is None else pos,
        velocity=[0.0, 0.0, 0.0] if vel is None else vel,
        grounded=grounded,
        state_origin=origin,
        source_update=update,
    )
    record.update(extra)
    return record


class ObservationFreshnessTests(unittest.TestCase):
    def test_50ms_reads_with_100ms_source_updates_counts_11_not_21(self):
        # Every 50 ms read gets a new local seq/time, but the independent source
        # marker advances only every 100 ms. Payload is static and identical.
        rows = [obs(i, i * 50, update=i // 2) for i in range(21)]
        result = summarize_freshness(rows)
        self.assertEqual(
            (result["input_records"], result["local_reads"],
             result["local_frequency_hz"]),
            (21, 21, 20.0),
        )
        self.assertEqual(
            (result["server_snapshot_reads"], result["server_source_updates"],
             result["server_update_holds"]),
            (21, 11, 10),
        )
        self.assertEqual(result["local_reads_per_source_update"], 1.9091)
        self.assertEqual(
            (result["local_duplicates"], result["local_rollbacks"],
             result["predicted_reads"], result["interpolated_reads"],
             result["unknown_origin_reads"]),
            (0, 0, 0, 0, 0),
        )

    def test_same_50ms_reads_with_50ms_source_updates_counts_21(self):
        rows = [obs(i, i * 50, update=i, pos=[i * 0.1, 0.0, 0.0]) for i in range(21)]
        result = summarize_freshness(rows)
        self.assertEqual(result["local_reads"], 21)
        self.assertEqual(result["local_frequency_hz"], 20.0)
        self.assertEqual(result["server_source_updates"], 21)
        self.assertEqual(result["server_update_holds"], 0)
        self.assertEqual(result["local_reads_per_source_update"], 1.0)

    def test_identical_static_payload_does_not_hide_source_markers(self):
        # Same values are not duplicates; source_update changes every read here.
        rows = [obs(i, i * 50, update=i) for i in range(21)]
        result = summarize_freshness(rows)
        self.assertEqual(result["local_reads"], 21)
        self.assertEqual(result["server_source_updates"], 21)
        self.assertEqual(result["server_update_holds"], 0)

    def test_prediction_interpolation_and_unknown_never_add_server_updates(self):
        rows = [
            obs(0, 0, update=0, pos=[0.0, 0.0, 0.0]),
            obs(1, 50, origin="local_prediction", update=None,
                pos=[1.0, 0.0, 0.0], vel=[20.0, 0.0, 0.0]),
            obs(2, 100, update=1, pos=[2.0, 0.0, 0.0]),
            obs(3, 150, origin="interpolation", update=99, pos=[3.0, 0.0, 0.0]),
            obs(4, 200, update=2, pos=[4.0, 0.0, 0.0]),
            obs(5, 250, origin="local_prediction", update=None,
                pos=[5.0, 0.0, 0.0], vel=[50.0, 0.0, 0.0]),
            obs(6, 300, origin="unknown", update=None, pos=[6.0, 0.0, 0.0]),
        ]
        result = summarize_freshness(rows)
        self.assertEqual(result["local_reads"], 7)
        self.assertEqual(result["local_frequency_hz"], 20.0)
        self.assertEqual(result["server_snapshot_reads"], 3)
        self.assertEqual(result["server_source_updates"], 3)
        self.assertEqual(result["server_update_holds"], 0)
        self.assertEqual(
            (result["predicted_reads"], result["interpolated_reads"],
             result["unknown_origin_reads"]),
            (2, 1, 1),
        )

    def test_duplicate_deliveries_do_not_inflate_reads_or_updates(self):
        base = [obs(i, i * 50, update=i) for i in range(6)]
        rows = []
        for row in base:
            rows.extend((row, dict(row, arrival_ms=300)))
        result = summarize_freshness(rows)
        self.assertEqual(result["input_records"], 12)
        self.assertEqual(result["local_duplicates"], 6)
        self.assertEqual(result["local_reads"], 6)
        self.assertEqual(result["local_frequency_hz"], 20.0)
        self.assertEqual(result["server_source_updates"], 6)

    def test_cross_session_source_and_run_rejected(self):
        for field in ("session", "run_id", "map"):
            first = obs(0, 0, update=0, **{field: "a"})
            second = obs(1, 50, update=1, **{field: "b"})
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarize_freshness([first, second])
        with self.assertRaises(ValueError):
            summarize_freshness([
                obs(0, 0, source="client", update=0),
                obs(1, 50, source="server", update=1),
            ])
        client = summarize_freshness([
            obs(0, 0, source="client", update=0),
            obs(1, 50, source="client", update=1),
        ])
        server = summarize_freshness([
            obs(0, 0, source="server", update=0),
            obs(1, 50, source="server", update=1),
        ])
        self.assertEqual((client["source"], server["source"]), ("client", "server"))

    def test_conflicting_marker_origin_or_state_rejected(self):
        with self.assertRaises(ValueError):
            summarize_freshness([
                obs(0, 0, update=0),
                obs(0, 0, origin="unknown", update=None),
            ])
        with self.assertRaises(ValueError):
            summarize_freshness([obs(0, 0, update=0), obs(0, 0, update=1)])
        with self.assertRaises(ValueError):
            summarize_freshness([
                obs(0, 0, update=0),
                obs(1, 50, update=0, pos=[1.0, 0.0, 0.0]),
            ])
        with self.assertRaises(ValueError):
            summarize_freshness([
                obs(0, 0, update=0),
                obs(1, 50, update=1, pos=[1.0, 0.0, 0.0]),
                obs(1, 50, update=2, pos=[1.0, 0.0, 0.0]),
            ])
        for bad in (
            dict(obs(0, 0, update=0), state_origin="server"),
            {k: v for k, v in obs(0, 0, update=0).items() if k != "source_update"},
            obs(0, 0, update=None),
            obs(0, 0, update=-1),
            obs(0, 0, update=True),
            obs(0, 0, origin="interpolation", update="x"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                summarize_freshness([bad])

    def test_conflicts_are_rejected_before_discarding_local_rollbacks(self):
        baseline = [obs(0, 0, update=5), obs(2, 100, update=6)]
        for stale in (obs(1, 50, update=5, pos=[1, 0, 0]),
                      obs(3, 50, update=6, grounded=False)):
            with self.subTest(seq=stale["seq"]), self.assertRaises(ValueError):
                summarize_freshness(baseline + [stale])
        # A rejected local read must not advance the accepted marker.
        result = summarize_freshness(baseline + [obs(1, 50, update=99), obs(3, 150, update=7)])
        self.assertEqual((result["local_rollbacks"], result["server_source_updates"]), (1, 3))

    def test_marker_advances_exclude_initial_record_and_do_not_fill_gaps(self):
        for markers, advances in [([], 0), ([5], 0), ([5, 5, 5], 0), ([5, 20, 5, 21], 2),
                                  ([i // 2 for i in range(21)], 10), (list(range(21)), 20)]:
            with self.subTest(markers=markers):
                result = summarize_freshness([obs(i, i * 50, update=x) for i, x in enumerate(markers)])
                self.assertEqual(result["server_marker_advances"], advances)
                self.assertEqual(result["server_source_updates"], advances + int(bool(markers)))

    def test_older_source_marker_is_counted_as_rollback_not_new_update(self):
        rows = [
            obs(0, 0, update=5, pos=[0.0, 0.0, 0.0]),
            obs(1, 50, update=6, pos=[1.0, 0.0, 0.0]),
            obs(2, 100, update=5, pos=[0.0, 0.0, 0.0]),
            obs(3, 150, update=7, pos=[2.0, 0.0, 0.0]),
        ]
        result = summarize_freshness(rows)
        self.assertEqual(result["local_reads"], 4)
        self.assertEqual(result["server_snapshot_reads"], 4)
        self.assertEqual(result["server_source_updates"], 3)
        self.assertEqual(result["source_update_rollbacks"], 1)


if __name__ == "__main__":
    unittest.main()
