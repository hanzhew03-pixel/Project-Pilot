import json
import unittest

from tools.flight_compare import compare_flights
from tools.sim_probe import flight_errors


def trace(times, gravity=800, patches=None):
    for i, t in enumerate(times):
        row = dict(version=1, session="synthetic", source="server", map="mp_angel_city",
                   seq=i, time_s=t, position=[260*t, 0, 10+200*t-gravity*t*t/2],
                   velocity=[260, 0, 200-gravity*t], grounded=False, wall_running=False,
                   jump_pressed=False, forward=None, right=None)
        row.update((patches or {}).get(i, {}))
        yield json.dumps(row)


class FlightCompareTests(unittest.TestCase):
    def test_fixed_gravity_and_actual_elapsed_time(self):
        for label, g in (("constant", 0), ("script", 750), ("sim", 800)):
            with self.subTest(g=g):
                stats = compare_flights(trace([0, .1, .22, .33, .43], gravity=g))
                self.assertEqual(stats["gravity"][label], g)
                three = stats["three"]
                self.assertEqual((three["windows"], three["segments"]), (2, 1))
                for duration in three["duration_s"]:
                    self.assertAlmostEqual(duration, .33)
                for err in three["vertical"][label].values():
                    self.assertAlmostEqual(err, 0)
                self.assertAlmostEqual(three["vertical"]["sim"]["vz_bias"], (g-800)*.33)
                self.assertAlmostEqual(three["horizontal_mae"]["xy"], 0)

    def test_one_interval_matches_041(self):
        lines = list(trace([0, .1, .2, .3, .4, .5, .6], gravity=720, patches={
            1: dict(velocity=[200, 7, 100]), 4: dict(jump_pressed=True)}))
        ref = flight_errors(lines)
        stats = compare_flights(lines)
        one = stats["one"]
        self.assertEqual(ref["pairs"], stats["pairs"])
        self.assertEqual(ref["eligible"], one["windows"])
        for field in ("z", "vz"):
            for prefix, label in (("", "sim"), ("constant_", "constant")):
                self.assertAlmostEqual(ref["mae"][prefix+field], one["vertical"][label][field+"_mae"])
        self.assertAlmostEqual(ref["mae"]["speed"], one["horizontal_mae"]["speed"])

    def test_no_reset_from_intermediate_measurement(self):
        times = [0, .1, .2, .3]
        a = compare_flights(trace(times))
        b = compare_flights(trace(times, patches={
            1: dict(position=[200, 50, 300], velocity=[0, 0, 999]),
            2: dict(position=[20, 500, 10], velocity=[2, 8, 9])}))
        self.assertNotEqual(a["one"], b["one"])
        self.assertEqual(a["three"], b["three"])

    def test_same_start_comparison_across_segments(self):
        times = [i/10 for i in range(10)]
        # The first segment has only two intervals and must not enter matched_one.
        stats = compare_flights(trace(times, patches={
            0: dict(velocity=[0, 0, 10]),
            3: dict(grounded=True),
            5: dict(velocity=[230, 0, 0])}))
        paired, longer = stats["matched_one"], stats["three"]
        self.assertEqual(stats["one"]["windows"], 7)
        self.assertEqual(paired["windows"], longer["windows"])
        self.assertEqual(paired["windows"], 3)
        self.assertEqual(paired["segments"], 1)
        self.assertEqual(paired["high_entry"]["windows"], 2)
        self.assertEqual(longer["high_entry"]["windows"], 2)
        self.assertAlmostEqual(paired["horizontal_mae"]["speed"], 20)
        self.assertAlmostEqual(longer["horizontal_mae"]["speed"], 10)

    def test_breaks_and_missing_flags(self):
        for flag in (dict(grounded=True), dict(wall_running=None), dict(jump_pressed=True),
                     dict(wall_running=True), dict(jump_pressed=None)):
            with self.subTest(flag=flag):
                stats = compare_flights(trace([i/10 for i in range(9)], patches={4: flag}))
                self.assertEqual(stats["one"]["segments"], 2)
                self.assertEqual(stats["three"]["segments"], 2)
                self.assertEqual(stats["three"]["windows"], 3 if "jump_pressed" in flag else 2)
        gap = compare_flights(trace([0, .125, .26, .36]))
        self.assertEqual(gap["one"]["windows"], 2)
        self.assertEqual(gap["three"]["windows"], 0)
        self.assertIsNone(gap["three"]["vertical"]["sim"]["vz_mae"])

    def test_turn_at_same_speed_and_entry_condition(self):
        stats = compare_flights(trace([0, .1], patches={
            1: dict(position=[0, 26, 26], velocity=[0, 260, 120])}))["one"]
        self.assertEqual(stats["horizontal_mae"]["speed"], 0)
        self.assertGreater(stats["horizontal_mae"]["vxy"], 360)
        self.assertGreater(stats["horizontal_mae"]["xy"], 36)
        self.assertEqual(stats["high_entry"]["end_still_high"], 1)
        decel = compare_flights(trace([0, .1], patches={
            1: dict(velocity=[130, 0, 120])}))["one"]["high_entry"]
        self.assertEqual(decel, dict(windows=1, end_still_high=0, mean_end_over_entry=.5))
        accel = compare_flights(trace([0, .1], patches={
            0: dict(velocity=[130, 0, 200])}))["one"]["high_entry"]
        self.assertIsNone(accel["mean_end_over_entry"])

    def test_no_eligible_windows_and_invalid_inputs(self):
        result = compare_flights(trace([0, .1], patches={0: dict(grounded=True)}))
        for interval in ("one", "three"):
            self.assertEqual(result[interval]["windows"], 0)
            self.assertIsNone(result[interval]["horizontal_mae"]["speed"])
        for lines in ([], trace([0]), trace([0, 0]), trace([0, .1], patches={1: dict(seq=3)})):
            with self.assertRaises(ValueError):
                compare_flights(lines)


if __name__ == "__main__":
    unittest.main()
