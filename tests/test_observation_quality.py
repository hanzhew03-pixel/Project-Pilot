import json
import unittest

from tools.check_observations import check
from tools.observation_quality import summarize_quality


def sample(i, **changes):
    row = dict(
        version=1, session="synthetic", source="server",
        map="mp_angel_city", seq=i, time_s=i / 10,
        position=[1, 2, 3], velocity=[0, 0, 0],
        grounded=False, wall_running=False, jump_pressed=None,
        forward=0, right=0,
    )
    return json.dumps({**row, **changes})


class ObservationQualityTests(unittest.TestCase):
    def test_single_sample_has_no_intervals(self):
        report = summarize_quality([sample(0)])
        self.assertEqual(report["samples"], 1)
        self.assertEqual(report["source"], "server")
        self.assertEqual(
            report["time_delta_s"],
            {"min": None, "median": None, "max": None},
        )
        self.assertEqual(report["longest_missing"]["jump_pressed"], 1)
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["wall_run_start_candidates"], 0)
        self.assertEqual(report["wall_run_end_candidates"], 0)
        self.assertEqual(report["jump_pressed_true_samples"], 0)

    def test_walking_without_transitions(self):
        lines = [
            sample(0, grounded=True, forward=0.0, right=0.0),
            sample(1, grounded=True, forward=1.0, right=0.0),
            sample(2, grounded=True, forward=0.5, right=0.5),
            sample(3, grounded=True, forward=0.0, right=1.0),
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["wall_run_start_candidates"], 0)
        self.assertEqual(report["wall_run_end_candidates"], 0)
        self.assertEqual(report["jump_pressed_true_samples"], 0)
        self.assertEqual(
            report["longest_missing"],
            {
                "grounded": 0,
                "wall_running": 0,
                "jump_pressed": 4,
                "forward": 0,
                "right": 0,
            },
        )

    def test_whole_all_nullable_fields_missing(self):
        lines = [
            sample(0, grounded=None, wall_running=None,
                   jump_pressed=None, forward=None, right=None),
            sample(1, grounded=None, wall_running=None,
                   jump_pressed=None, forward=None, right=None),
            sample(2, grounded=None, wall_running=None,
                   jump_pressed=None, forward=None, right=None),
        ]
        report = summarize_quality(lines)
        self.assertEqual(
            report["longest_missing"],
            {
                "grounded": 3,
                "wall_running": 3,
                "jump_pressed": 3,
                "forward": 3,
                "right": 3,
            },
        )
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["wall_run_start_candidates"], 0)
        self.assertEqual(report["wall_run_end_candidates"], 0)
        self.assertEqual(report["jump_pressed_true_samples"], 0)

    def test_unreliable_mixed_precision_interval_rejected(self):
        cases = (
            (9007199254740992.0, 9007199254740993),
            (9007199254740992.0, 9007199254740995),
        )
        for first, second in cases:
            lines = [
                sample(0, time_s=first),
                sample(1, time_s=second),
            ]
            for function in (summarize_quality, check):
                with self.subTest(
                    function=function.__name__, second=second
                ):
                    with self.assertRaisesRegex(
                        ValueError, "时间间隔无法可靠表示"
                    ) as context:
                        function(lines)
                    self.assertNotIn(str(first), str(context.exception))
                    self.assertNotIn(str(int(second)), str(context.exception))

    def test_exact_mixed_precision_interval_allowed(self):
        lines = [
            sample(0, time_s=9007199254740992.0),
            sample(1, time_s=9007199254740994),
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["time_delta_s"]["min"], 2.0)
        self.assertEqual(check(lines)["duration_s"], 2.0)

    def test_zero_is_not_missing(self):
        lines = [
            sample(
                0, grounded=True, wall_running=False,
                jump_pressed=False, forward=0, right=-0.0,
            ),
            sample(
                1, grounded=None, wall_running=None,
                jump_pressed=None, forward=None, right=0,
            ),
        ]
        report = summarize_quality(lines)
        self.assertEqual(
            report["longest_missing"],
            {
                "grounded": 1,
                "wall_running": 1,
                "jump_pressed": 1,
                "forward": 1,
                "right": 0,
            },
        )
        self.assertEqual(report["jump_pressed_true_samples"], 0)

    def test_large_integer_interval_is_representable(self):
        lines = [
            sample(0, time_s=9007199254740992),
            sample(1, time_s=9007199254740994),
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["time_delta_s"]["min"], 2)
        self.assertEqual(report["time_delta_s"]["median"], 2)
        self.assertEqual(report["time_delta_s"]["max"], 2)
        self.assertEqual(check(lines)["duration_s"], 2)

    def test_one_shot_iterator(self):
        lines = (
            sample(i, grounded=(i % 2 == 0))
            for i in range(3)
        )
        report = summarize_quality(lines)
        self.assertEqual(report["samples"], 3)
        self.assertEqual(report["landing_candidates"], 1)

    def test_single_sample_quality_allows_but_check_requires_two(self):
        line = sample(0)
        report = summarize_quality([line])
        self.assertEqual(report["samples"], 1)
        self.assertEqual(
            report["time_delta_s"],
            {"min": None, "median": None, "max": None},
        )
        with self.assertRaisesRegex(ValueError, "至少需要两条样本"):
            check([line])

    def test_validation_errors_match_check(self):
        duplicate_row = json.loads(sample(1))
        duplicate = json.dumps(duplicate_row)[:-1] + ',"right":0}'
        cases = (
            [sample(0), sample(2)],
            [sample(0), sample(1, time_s=0.0)],
            [sample(0), sample(1, source="client")],
            [sample(0), sample(1, session="other")],
            [sample(0), sample(1, forward=True)],
            [sample(0), sample(1, seq=-1)],
            [sample(0), sample(1, time_s=-0.1)],
            [sample(0), sample(1, version=2)],
            [sample(0), sample(1, session="   ")],
            [sample(0), sample(1, position=[1, 2, True])],
            [sample(0), sample(1, grounded="false")],
            [sample(0), duplicate],
        )
        for lines in cases:
            with self.subTest(lines=lines):
                with self.assertRaises(ValueError) as expected:
                    check(lines)
                with self.assertRaises(ValueError) as actual:
                    summarize_quality(lines)
                self.assertEqual(
                    str(expected.exception), str(actual.exception)
                )
                self.assertNotIn("duplicate", str(actual.exception))

    def test_static_uniform_and_whole_missing(self):
        lines = [
            sample(0, jump_pressed=None),
            sample(1, jump_pressed=None),
            sample(2, jump_pressed=None),
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["samples"], 3)
        self.assertEqual(
            report["time_delta_s"],
            {"min": 0.1, "median": 0.1, "max": 0.1},
        )
        self.assertEqual(report["longest_missing"]["jump_pressed"], 3)
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["wall_run_start_candidates"], 0)
        self.assertEqual(report["wall_run_end_candidates"], 0)
        self.assertEqual(report["jump_pressed_true_samples"], 0)

    def test_landing_matches_check(self):
        sequences = (
            [False, True, False, True],
            [False, None, True],
            [True, False, True],
            [False, True, True, False],
        )
        for values in sequences:
            with self.subTest(values=values):
                lines = [
                    sample(i, grounded=value)
                    for i, value in enumerate(values)
                ]
                report = summarize_quality(lines)
                self.assertEqual(
                    report["landing_candidates"],
                    check(lines)["landing_candidates"],
                )

    def test_jump_press_does_not_imply_landing(self):
        lines = [
            sample(0, grounded=False, jump_pressed=True),
            sample(1, grounded=False, jump_pressed=True),
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["jump_pressed_true_samples"], 2)

    def test_wall_run_start_end_candidates(self):
        values = (False, True, True, False, False, True, False)
        lines = [
            sample(i, wall_running=value)
            for i, value in enumerate(values)
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["wall_run_start_candidates"], 2)
        self.assertEqual(report["wall_run_end_candidates"], 2)

    def test_null_does_not_bridge_transitions(self):
        lines = [
            sample(0, grounded=False, wall_running=False),
            sample(1, grounded=None, wall_running=None),
            sample(2, grounded=True, wall_running=True),
        ]
        report = summarize_quality(lines)
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["wall_run_start_candidates"], 0)
        self.assertEqual(report["wall_run_end_candidates"], 0)
        self.assertEqual(
            report["longest_missing"]["grounded"], 1
        )
        self.assertEqual(
            report["longest_missing"]["wall_running"], 1
        )

    def test_uneven_intervals(self):
        lines = [
            sample(0, time_s=0.0),
            sample(1, time_s=0.1),
            sample(2, time_s=0.4),
            sample(3, time_s=1.4),
        ]
        report = summarize_quality(lines)
        delta = report["time_delta_s"]
        self.assertAlmostEqual(delta["min"], 0.1)
        self.assertAlmostEqual(delta["median"], 0.3)
        self.assertAlmostEqual(delta["max"], 1.0)

    def test_longest_missing_in_middle(self):
        lines = [
            sample(0, grounded=False, wall_running=False,
                   jump_pressed=None, forward=None, right=0),
            sample(1, grounded=None, wall_running=True,
                   jump_pressed=True, forward=None, right=None),
            sample(2, grounded=None, wall_running=None,
                   jump_pressed=None, forward=1, right=None),
            sample(3, grounded=True, wall_running=False,
                   jump_pressed=None, forward=None, right=None),
            sample(4, grounded=False, wall_running=None,
                   jump_pressed=False, forward=None, right=0),
        ]
        report = summarize_quality(lines)
        self.assertEqual(
            report["longest_missing"],
            {
                "grounded": 2,
                "wall_running": 1,
                "jump_pressed": 2,
                "forward": 2,
                "right": 3,
            },
        )
        self.assertEqual(report["landing_candidates"], 0)
        self.assertEqual(report["wall_run_start_candidates"], 1)
        self.assertEqual(report["wall_run_end_candidates"], 0)
        self.assertEqual(report["jump_pressed_true_samples"], 1)
        self.assertEqual(
            report["landing_candidates"],
            check(lines)["landing_candidates"],
        )

    def test_mixed_source_and_session_rejected_without_echo(self):
        cases = (
            ("source", "client", "第 2 行"),
            ("session", "other-session", "第 2 行"),
        )
        for field, value, marker in cases:
            with self.subTest(field=field):
                lines = [sample(0), sample(1, **{field: value})]
                with self.assertRaises(ValueError) as context:
                    summarize_quality(lines)
                message = str(context.exception)
                self.assertIn(marker, message)
                self.assertNotIn(value, message)
                self.assertNotIn("synthetic", message)

    def test_order_errors_rejected(self):
        cases = (
            [sample(0), sample(2)],
            [sample(0, time_s=0.1), sample(1, time_s=0.1)],
            [sample(0, time_s=0.2), sample(1, time_s=0.1)],
            [sample(1)],
        )
        for lines in cases:
            with self.subTest(lines=lines):
                with self.assertRaises(ValueError):
                    summarize_quality(lines)

    def test_invalid_input_rejected_without_echo(self):
        lines = [
            [],
            ["not-json"],
            ['{"secret":"raw-value"}'],
            [None],
            [sample(0), sample(1, forward=True)],
            [sample(0), sample(1, grounded=1)],
        ]
        for rows in lines:
            with self.subTest(rows=rows):
                with self.assertRaises(ValueError) as context:
                    summarize_quality(rows)
                message = str(context.exception)
                self.assertNotIn("secret", message)
                self.assertNotIn("raw-value", message)
                self.assertNotIn("not-json", message)

    def test_output_has_no_session_or_trajectory(self):
        report = summarize_quality([
            sample(0, session="hidden-session", position=[9, 8, 7]),
            sample(1, session="hidden-session", position=[6, 5, 4]),
        ])
        dump = json.dumps(report)
        self.assertNotIn("hidden-session", dump)
        self.assertNotIn("position", dump)
        self.assertNotIn("velocity", dump)
        self.assertNotIn("[9, 8, 7]", dump)


if __name__ == "__main__":
    unittest.main()
