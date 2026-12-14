import json
import unittest

from tools.check_observations import check, validated_span


def sample(i, **changes):
    row = dict(version=1, session="synthetic", source="server", map="mp_angel_city",
               seq=i, time_s=i / 10, position=[1, 2, 3], velocity=[0, 0, 0],
               grounded=False, wall_running=False, jump_pressed=None, forward=0, right=0)
    return json.dumps({**row, **changes})


class ObservationTests(unittest.TestCase):
    def test_missing_is_distinct_from_zero(self):
        report = check([sample(0), sample(1, grounded=True, forward=None)])
        self.assertEqual(report["missing"], {"jump_pressed": 2, "forward": 1})
        self.assertEqual(report["landing_candidates"], 1)
        self.assertEqual(report["duration_s"], 0.1)

    def test_no_inferred_landing_over_unknown(self):
        report = check([sample(0), sample(1, grounded=None), sample(2, grounded=True)])
        self.assertEqual(report["landing_candidates"], 0)

    def test_order_and_isolation(self):
        for change in [dict(seq=2), dict(seq=0), dict(time_s=0), dict(session="other"),
                       dict(source="client"), dict(map="other"), dict(time_s=0.01)]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "第 2 行"):
                check([sample(0, time_s=0.05), sample(1, **change)])

    def test_rejects_invalid_data(self):
        for change in [dict(forward=True), dict(time_s=float("nan")), dict(grounded=1),
                       dict(position=[1, 2]), dict(velocity=[0, 1, float("inf")]),
                       dict(right="0"), dict(seq=True), dict(version=True), dict(extra=1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                check([sample(0), sample(1, **change)])

    def test_invalid_json_and_insufficient_rows(self):
        for rows in [[], [sample(0)], [sample(0), ""], [sample(0), "{"],
                     [sample(0), '{"seq":1,' + sample(1)[1:]]]:
            with self.assertRaises(ValueError):
                check(rows)

    def test_unreliable_interval_and_span_rejected(self):
        lines = [
            sample(0, time_s=9007199254740992.0),
            sample(1, time_s=9007199254740993),
        ]
        with self.assertRaisesRegex(ValueError, "时间间隔无法可靠表示"):
            check(lines)
        with self.assertRaisesRegex(ValueError, "时间跨度无法可靠表示"):
            validated_span(
                {"time_s": 9007199254740992.0},
                {"time_s": 9007199254740993},
            )

    def test_large_integer_interval_is_representable(self):
        report = check([
            sample(0, time_s=9007199254740992),
            sample(1, time_s=9007199254740994),
        ])
        self.assertEqual(report["duration_s"], 2)
