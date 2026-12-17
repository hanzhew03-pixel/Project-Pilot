import unittest
from tools.speed_trend import REF, compare
from tools.speed_trend_by_speed import GROUPS, _ratio, analyze, speed_group


def rows(session="train", dt=0.11, values=None):
    if values is None:
        values = ([0] * 5 + [20] * 5 + [220] * 5 + [400] * 5) * 4
    return [
        dict(session=session, time_s=i * dt, velocity=[0, v, 0],
             grounded=True, wall_running=False, jump_pressed=None,
             forward=1, right=0)
        for i, v in enumerate(values)
    ]


class BySpeedTests(unittest.TestCase):
    def test_speed_group_boundaries(self):
        cases = [
            (0.0, "static_le1"), (1.0, "static_le1"),
            (1.000001, "low_1_208"), (207.999999, "low_1_208"),
            (208.0, "transition_208_260"), (259.999999, "transition_208_260"),
            (260.0, "high_ge260"), (400.0, "high_ge260"),
        ]
        for value, expected in cases:
            feature = [1.0, value / REF, 0.0]
            self.assertEqual(speed_group(feature), expected, value)
        # Feature round-trip at exact boundaries must stay in the upper bucket.
        for value, expected in [(1.0, "static_le1"), (208.0, "transition_208_260"),
                                (260.0, "high_ge260")]:
            self.assertEqual(speed_group([1.0, value / REF]), expected)

    def test_matches_compare_and_sums(self):
        train, test = rows("train"), rows("test", 0.1)
        report = analyze(train, test)
        base = compare(train, test)
        for name in ("balanced_speed", "balanced_context"):
            model = report["models"][name]
            self.assertTrue(model["sum_matches_total"])
            self.assertEqual(model["total_matrix"], base["scores"][name]["matrix"])
            summed = [
                [sum(model["groups"][g]["matrix"][r][c] for g in GROUPS)
                 for c in range(3)]
                for r in range(3)
            ]
            self.assertEqual(summed, model["total_matrix"])
            up_fp = model["up_false_positives"]
            self.assertEqual(
                up_fp["total"],
                up_fp["by_true_class"]["decrease"]["count"]
                + up_fp["by_true_class"]["hold"]["count"],
            )
            self.assertEqual(
                up_fp["total"],
                sum(up_fp["by_group"][g]["total"] for g in GROUPS),
            )
            for g in GROUPS:
                group = model["groups"][g]
                if group["support"][1]:
                    self.assertAlmostEqual(
                        group["hold_predicted_up_rate"],
                        group["matrix"][1][2] / group["support"][1],
                    )
                else:
                    self.assertIsNone(group["hold_predicted_up_rate"])

    def test_zero_denominators_are_unknown(self):
        self.assertIsNone(_ratio(0, 0))
        self.assertIsNone(_ratio(1, 0))
        train = rows("train")
        test = rows("test", values=[50] * 40)
        report = analyze(train, test)
        model = report["models"]["balanced_speed"]
        self.assertEqual(report["test_pairs"], 36)
        self.assertEqual(sum(model["total_matrix"][1]), report["test_pairs"])
        for g in GROUPS:
            group = model["groups"][g]
            if sum(group["support"]) == 0:
                self.assertEqual(group["recall"], [None, None, None])
                self.assertEqual(group["precision"], [None, None, None])
                self.assertIsNone(group["hold_predicted_up_rate"])
            else:
                for value in group["recall"] + group["precision"]:
                    if value is not None:
                        self.assertTrue(0.0 <= value <= 1.0)
        self.assertEqual(
            model["up_false_positives"]["total"],
            sum(model["up_false_positives"]["by_group"][g]["total"] for g in GROUPS),
        )

    def test_static_windows_are_not_dropped(self):
        test = rows("test", values=[0] * 10 + [300] * 10 + [300] * 10)
        report = analyze(rows("train"), test)
        model = report["models"]["balanced_context"]
        static = model["groups"]["static_le1"]
        self.assertGreater(sum(static["support"]), 0)
        self.assertEqual(sum(sum(r) for r in static["matrix"]), sum(static["support"]))
        summed = [
            [sum(model["groups"][g]["matrix"][r][c] for g in GROUPS)
             for c in range(3)]
            for r in range(3)
        ]
        self.assertEqual(summed, model["total_matrix"])


if __name__ == "__main__":
    unittest.main()
