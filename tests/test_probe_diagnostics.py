import unittest

from tools.probe_diagnostics import analyze, aggregate


def _summary(
    reason="finished",
    wait_wakes=0,
    formal_reads=0,
    saw_prematch=0,
    saw_playing=0,
    **extra,
):
    result = {
        "reason": reason,
        "wait_wakes": wait_wakes,
        "formal_reads": formal_reads,
        "saw_prematch": saw_prematch,
        "saw_playing": saw_playing,
    }
    result.update(extra)
    return result


def _event(tag, second, value=None):
    return (tag, second, value)


def _row(
    kind="other_empty",
    reads=0,
    state_code=None,
    boot_delta_s=None,
    intro_delta_s=None,
    intro_bucket="missing",
):
    return {
        "kind": kind,
        "reads": reads,
        "state_code": state_code,
        "boot_delta_s": boot_delta_s,
        "intro_delta_s": intro_delta_s,
        "intro_bucket": intro_bucket,
    }


class AnalyzeTests(unittest.TestCase):
    def test_other_empty(self):
        result = analyze(_summary(), [_event("terminal", 8)])
        self.assertEqual(
            result,
            {
                "kind": "other_empty",
                "reads": 0,
                "state_code": None,
                "boot_delta_s": None,
                "intro_delta_s": None,
                "intro_bucket": "missing",
            },
        )

    def test_has_reads(self):
        result = analyze(
            _summary(formal_reads=3),
            [_event("terminal", 0)],
        )
        self.assertEqual(result["kind"], "has_reads")
        self.assertEqual(result["reads"], 3)
        self.assertIsNone(result["state_code"])

    def test_early_unknown_with_captured_state(self):
        result = analyze(
            _summary("unknown_state", wait_wakes=1),
            [_event("terminal", 20), _event("state", 20, -7)],
        )
        self.assertEqual(result["kind"], "early_unknown")
        self.assertEqual(result["reads"], 0)
        self.assertEqual(result["state_code"], -7)

    def test_later_unknown_conditions(self):
        cases = (
            {"wait_wakes": 0},
            {"wait_wakes": 2},
            {"formal_reads": 1},
            {"saw_prematch": 1},
            {"saw_playing": 1},
        )
        for changes in cases:
            data = _summary("unknown_state", wait_wakes=1)
            data.update(changes)
            with self.subTest(changes=changes):
                result = analyze(data, [_event("terminal", 5)])
                self.assertEqual(result["kind"], "later_unknown")

    def test_reason_validation(self):
        for reason in ("a", "a_b"):
            with self.subTest(valid_reason=reason):
                analyze(_summary(reason), [_event("terminal", 0)])

        for reason in ("", "Upper", "bad-name", "has space", "digit1", None, 4):
            with self.subTest(invalid_reason=reason):
                with self.assertRaises(ValueError):
                    analyze(_summary(reason), [_event("terminal", 0)])

    def test_summary_requires_dictionary_and_required_fields(self):
        for summary in (None, [], (), "synthetic"):
            with self.subTest(summary=summary):
                with self.assertRaises(ValueError):
                    analyze(summary, [_event("terminal", 0)])

        required = (
            "reason",
            "wait_wakes",
            "formal_reads",
            "saw_prematch",
            "saw_playing",
        )
        for key in required:
            data = _summary()
            del data[key]
            with self.subTest(missing_key=key):
                with self.assertRaises(ValueError):
                    analyze(data, [_event("terminal", 0)])

    def test_summary_rejects_invalid_numbers_and_flags(self):
        cases = (
            {"wait_wakes": -1},
            {"wait_wakes": True},
            {"formal_reads": -1},
            {"formal_reads": False},
            {"saw_prematch": 2},
            {"saw_prematch": True},
            {"saw_playing": -1},
            {"saw_playing": False},
        )
        for changes in cases:
            data = _summary()
            data.update(changes)
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    analyze(data, [_event("terminal", 0)])

    def test_extra_summary_fields_are_not_returned(self):
        marker = "synthetic-private-marker"
        data = _summary(
            extra_field=marker,
            nested={"note": marker},
        )
        result = analyze(data, [_event("terminal", 0)])
        self.assertEqual(
            set(result.keys()),
            {
                "kind",
                "reads",
                "state_code",
                "boot_delta_s",
                "intro_delta_s",
                "intro_bucket",
            },
        )
        self.assertNotIn(marker, repr(result))

    def test_terminal_is_required_and_unique(self):
        cases = (
            [],
            [_event("boot", 0)],
            [_event("terminal", 1), _event("terminal", 1)],
            [_event("terminal", 1), _event("terminal", 2)],
        )
        for events in cases:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    analyze(_summary(), events)

    def test_event_container_shapes(self):
        invalid_containers = (
            "synthetic",
            (_event("terminal", 0),),
            [["terminal", 0, None]],
        )
        for events in invalid_containers:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    analyze(_summary(), events)

        invalid_event_lists = (
            [["terminal", 0, None]],
            [("terminal", 0)],
            [("terminal", 0, None, 0)],
            [("other", 0, None)],
            [("terminal", 0, 1)],
            [_event("boot", 0, 1), _event("terminal", 1)],
            [_event("intro", 0, 1), _event("terminal", 1)],
            [("terminal", True, None)],
            [_event("intro", False), _event("terminal", 1)],
        )
        for events in invalid_event_lists:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    analyze(_summary(), events)

    def test_second_boundaries_are_inclusive(self):
        positive = analyze(
            _summary(),
            [_event("terminal", 0), _event("intro", 172799)],
        )
        self.assertEqual(positive["intro_delta_s"], 172799)
        self.assertEqual(positive["intro_bucket"], "positive")

        negative = analyze(
            _summary(),
            [_event("terminal", 172799), _event("intro", 0)],
        )
        self.assertEqual(negative["intro_delta_s"], -172799)
        self.assertEqual(negative["intro_bucket"], "negative")

        for second in (-1, 172800, True, False):
            for events in (
                [_event("terminal", second)],
                [_event("terminal", 0), _event("intro", second)],
            ):
                with self.subTest(second=second, events=events):
                    with self.assertRaises(ValueError):
                        analyze(_summary(), events)

    def test_state_code_bounds_and_strict_types(self):
        valid_codes = (-2147483648, -1, 0, 2147483647)
        for code in valid_codes:
            result = analyze(
                _summary("unknown_state"),
                [_event("terminal", 5), _event("state", 5, code)],
            )
            with self.subTest(valid_code=code):
                self.assertEqual(result["state_code"], code)

        invalid_codes = (-2147483649, 2147483648, True, False, 1.0, None, "1")
        for code in invalid_codes:
            events = [_event("terminal", 5), _event("state", 5, code)]
            with self.subTest(invalid_code=code):
                with self.assertRaises(ValueError):
                    analyze(_summary("unknown_state"), events)

    def test_boot_and_state_ordering(self):
        result = analyze(
            _summary("unknown_state"),
            [
                _event("boot", 2),
                _event("terminal", 5),
                _event("state", 5, 9),
            ],
        )
        self.assertEqual(result["boot_delta_s"], 3)
        self.assertEqual(result["state_code"], 9)

        invalid_cases = (
            [_event("boot", 6), _event("terminal", 5)],
            [_event("terminal", 5), _event("state", 6, 1)],
        )
        for events in invalid_cases:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    analyze(_summary("unknown_state"), events)

    def test_boot_and_state_cardinality(self):
        cases = (
            [
                _event("boot", 0),
                _event("boot", 1),
                _event("terminal", 2),
            ],
            [
                _event("state", 1, 2),
                _event("state", 2, 3),
                _event("terminal", 2),
            ],
        )
        for events in cases:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    analyze(_summary("unknown_state"), events)

    def test_state_is_optional_and_never_inferred(self):
        missing = analyze(
            _summary("unknown_state"),
            [_event("terminal", 1)],
        )
        self.assertIsNone(missing["state_code"])

        explicit = analyze(
            _summary("unknown_state"),
            [_event("terminal", 1), _event("state", 1, 0)],
        )
        self.assertEqual(explicit["state_code"], 0)

        early = analyze(
            _summary("unknown_state", wait_wakes=1),
            [_event("terminal", 1)],
        )
        self.assertEqual(early["kind"], "early_unknown")
        self.assertIsNone(early["state_code"])

        with self.assertRaises(ValueError):
            analyze(
                _summary("finished"),
                [_event("terminal", 1), _event("state", 1, 0)],
            )

    def test_intro_buckets_follow_only_timestamp_sign(self):
        cases = (
            (None, 5, None, "missing"),
            (4, 5, -1, "negative"),
            (5, 5, 0, "zero"),
            (6, 5, 1, "positive"),
        )
        for intro_second, terminal_second, delta, bucket in cases:
            events = [_event("terminal", terminal_second)]
            if intro_second is not None:
                events.append(_event("intro", intro_second))
            with self.subTest(intro_second=intro_second):
                result = analyze(_summary(), events)
                self.assertEqual(result["intro_delta_s"], delta)
                self.assertEqual(result["intro_bucket"], bucket)

    def test_event_permutations_are_equivalent(self):
        events = [
            _event("intro", 9),
            _event("boot", 2),
            _event("terminal", 10),
            _event("state", 4, -5),
            _event("intro", 3),
        ]
        original = list(events)
        orders = (
            events,
            list(reversed(events)),
            [events[index] for index in (3, 2, 4, 1, 0)],
        )

        expected = analyze(_summary("unknown_state"), orders[0])
        for order in orders[1:]:
            self.assertEqual(analyze(_summary("unknown_state"), order), expected)

        self.assertEqual(events, original)
        self.assertEqual(expected["intro_delta_s"], -7)
        self.assertEqual(expected["boot_delta_s"], 8)

    def test_event_count_limit_is_inclusive(self):
        events = [_event("terminal", 100)] + [_event("intro", 100)] * 4095
        self.assertEqual(len(events), 4096)

        result = analyze(_summary(), events)
        self.assertEqual(result["intro_delta_s"], 0)
        self.assertEqual(result["intro_bucket"], "zero")

        events.append(_event("intro", 100))
        with self.assertRaises(ValueError):
            analyze(_summary(), events)

    def test_analyze_inputs_unchanged_and_result_exact(self):
        summary = _summary(extra={"nested": ["synthetic"]})
        events = [
            _event("boot", 1),
            _event("terminal", 4),
            _event("intro", 6),
        ]
        original_summary = dict(summary)
        original_events = list(events)

        result = analyze(summary, events)

        self.assertEqual(summary, original_summary)
        self.assertEqual(events, original_events)
        self.assertEqual(
            set(result.keys()),
            {
                "kind",
                "reads",
                "state_code",
                "boot_delta_s",
                "intro_delta_s",
                "intro_bucket",
            },
        )
        self.assertEqual(result["boot_delta_s"], 3)
        self.assertEqual(result["intro_delta_s"], 2)

    def test_error_messages_do_not_echo_values(self):
        private_reason = "PRIVATE_REASON"
        with self.assertRaises(ValueError) as raised:
            analyze(_summary(private_reason), [_event("terminal", 0)])
        self.assertNotIn(private_reason, str(raised.exception))

        private_state = "PRIVATE_STATE"
        with self.assertRaises(ValueError) as raised:
            analyze(
                _summary("unknown_state"),
                [_event("terminal", 0), _event("state", 0, private_state)],
            )
        self.assertNotIn(private_state, str(raised.exception))

        private_kind = "PRIVATE_KIND"
        row = _row()
        row["kind"] = private_kind
        with self.assertRaises(ValueError) as raised:
            aggregate([row])
        self.assertNotIn(private_kind, str(raised.exception))


class AggregateTests(unittest.TestCase):
    def test_empty_aggregate(self):
        self.assertEqual(
            aggregate([]),
            {
                "total": 0,
                "read_sum": 0,
                "kinds": {
                    "early_unknown": 0,
                    "later_unknown": 0,
                    "has_reads": 0,
                    "other_empty": 0,
                },
                "intro_buckets": {
                    "missing": 0,
                    "negative": 0,
                    "zero": 0,
                    "positive": 0,
                },
                "known_states": 0,
            },
        )

    def test_aggregate_totals_and_counts(self):
        rows = [
            _row(
                "early_unknown",
                0,
                3,
                0,
                -5,
                "negative",
            ),
            _row(
                "later_unknown",
                2,
                0,
                5,
                0,
                "zero",
            ),
            _row(
                "has_reads",
                5,
                None,
                None,
                9,
                "positive",
            ),
            _row(
                "other_empty",
                0,
                None,
                10,
                None,
                "missing",
            ),
        ]

        self.assertEqual(
            aggregate(rows),
            {
                "total": 4,
                "read_sum": 7,
                "kinds": {
                    "early_unknown": 1,
                    "later_unknown": 1,
                    "has_reads": 1,
                    "other_empty": 1,
                },
                "intro_buckets": {
                    "missing": 1,
                    "negative": 1,
                    "zero": 1,
                    "positive": 1,
                },
                "known_states": 2,
            },
        )

    def test_aggregate_includes_zero_counts(self):
        self.assertEqual(
            aggregate([_row()]),
            {
                "total": 1,
                "read_sum": 0,
                "kinds": {
                    "early_unknown": 0,
                    "later_unknown": 0,
                    "has_reads": 0,
                    "other_empty": 1,
                },
                "intro_buckets": {
                    "missing": 1,
                    "negative": 0,
                    "zero": 0,
                    "positive": 0,
                },
                "known_states": 0,
            },
        )

    def test_aggregate_state_boundaries_and_known_zero(self):
        rows = [
            _row(
                kind="early_unknown",
                state_code=-2147483648,
            ),
            _row(
                kind="later_unknown",
                reads=1,
                state_code=2147483647,
            ),
            _row(kind="later_unknown"),
        ]
        result = aggregate(rows)
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["read_sum"], 1)
        self.assertEqual(result["kinds"]["early_unknown"], 1)
        self.assertEqual(result["kinds"]["later_unknown"], 2)
        self.assertEqual(result["known_states"], 2)

    def test_aggregate_container_and_keys_are_strict(self):
        with self.assertRaises(ValueError):
            aggregate((_row(),))
        with self.assertRaises(ValueError):
            aggregate([_row(), 3])

        missing = _row()
        del missing["reads"]
        with self.assertRaises(ValueError):
            aggregate([missing])

        extra = _row()
        extra["extra"] = "synthetic"
        with self.assertRaises(ValueError):
            aggregate([extra])

        replacement = _row()
        replacement["other"] = "synthetic"
        del replacement["kind"]
        with self.assertRaises(ValueError):
            aggregate([replacement])

    def test_aggregate_rejects_invalid_types_and_ranges(self):
        cases = (
            {"kind": 3},
            {"kind": "not_a_kind"},
            {"reads": True},
            {"reads": -1},
            {"state_code": True},
            {"state_code": 2147483648},
            {"boot_delta_s": True},
            {"boot_delta_s": -1},
            {"boot_delta_s": 172800},
            {"intro_delta_s": False},
            {"intro_delta_s": -172800},
            {"intro_delta_s": 172800},
            {"intro_bucket": 3},
            {"intro_bucket": "not_a_bucket"},
        )
        for changes in cases:
            row = _row()
            row.update(changes)
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    aggregate([row])

    def test_aggregate_rejects_kind_inconsistencies(self):
        rows = (
            _row(kind="early_unknown", reads=1),
            _row(kind="has_reads", reads=0),
            _row(kind="has_reads", reads=1, state_code=1),
            _row(kind="other_empty", reads=1),
            _row(kind="other_empty", state_code=1),
        )
        for row in rows:
            with self.subTest(row=row):
                with self.assertRaises(ValueError):
                    aggregate([row])

    def test_aggregate_rejects_bucket_inconsistencies(self):
        rows = (
            _row(intro_delta_s=None, intro_bucket="negative"),
            _row(intro_delta_s=-1, intro_bucket="missing"),
            _row(intro_delta_s=-1, intro_bucket="zero"),
            _row(intro_delta_s=0, intro_bucket="negative"),
            _row(intro_delta_s=0, intro_bucket="positive"),
            _row(intro_delta_s=1, intro_bucket="zero"),
        )
        for row in rows:
            with self.subTest(row=row):
                with self.assertRaises(ValueError):
                    aggregate([row])

    def test_aggregate_does_not_modify_rows(self):
        rows = [
            _row(kind="early_unknown", state_code=4),
            _row(
                kind="has_reads",
                reads=2,
                boot_delta_s=1,
                intro_delta_s=3,
                intro_bucket="positive",
            ),
        ]
        original = [dict(row) for row in rows]

        aggregate(rows)

        self.assertEqual(rows, original)


if __name__ == "__main__":
    unittest.main()
