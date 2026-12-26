import copy
import json
import unittest

from tools.parkour import Keys
from tools.roof_curriculum import DATA, courses, run, validate
from tools.motion_viewer import payload, render


class RoofCurriculumTests(unittest.TestCase):
    def test_all_spawns(self):
        rows = courses()
        self.assertEqual(len(rows), 10)
        for line in rows:
            left = line.trial(False)
            right = line.trial(True)
            self.assertEqual(left.course.spawn, right.targets[-1][1])
            self.assertEqual(right.course.spawn, left.targets[-1][1])
            self.assertEqual(left.course.boxes, right.course.boxes)
            self.assertEqual(len(left.landings), 4)

    def test_reject_corrupt_dimensions(self):
        a = json.loads(DATA.read_bytes())[0]
        for bad in ([300, 700, True], [300, 700, 128], [0, 100, 64], None, [0, 0]):
            b = copy.deepcopy(a)
            b["platforms"][1] = bad
            with self.assertRaises(ValueError):
                validate(b)

    def test_direction_and_control(self):
        line = courses()[-1]
        for reverse in (False, True):
            result = run(line, reverse)
            self.assertEqual(result["end"], "finish")
            self.assertEqual(result["gates"], 4)
            self.assertEqual(result, run(line, reverse))
            self.assertEqual(result["events"], {"jump": 4, "land": 4})
            failed = run(line, reverse, policy=lambda _: Keys(w=True))
            self.assertEqual(failed["end"], "fall")
            self.assertLess(failed["reward"], 0)

    def test_decision_rates(self):
        line = courses()[0]
        with self.assertRaises(ValueError):
            run(line, rate=17)
        for rate in (10, 15, 20, 30, 60):
            out = run(line, rate=rate)
            self.assertEqual(out["end"], "finish")

    def test_no_privileged_observation(self):
        seen = set()
        def check(obs):
            seen.update(obs)
            return Keys(w=True)
        run(courses()[2], policy=check)
        self.assertTrue({"goal", "floor", "velocity", "grounded"} <= seen)
        self.assertFalse({"platforms", "profile", "seed", "pos", "course", "tick"} & seen)


class ViewerTests(unittest.TestCase):
    def test_viewer_runs(self):
        data = payload()
        self.assertEqual(data["hz"], 60)
        self.assertEqual(len(data["scenes"]), 7)
        for scene in data["scenes"].values():
            self.assertEqual(scene["runs"].keys(), data["profiles"].keys())
            for run_data in scene["runs"].values():
                self.assertLessEqual(len(run_data["frames"]), 2701)
                self.assertEqual(len(run_data["frames"][0]), 11)
                self.assertIn(run_data["end"], {"fall", "land", "timeout", "finish"})
        runs = data["scenes"]["crossing"]["runs"]
        self.assertEqual(runs["public"]["end"], "fall")
        self.assertEqual(runs["single_jump_candidate"]["end"], "finish")

    def test_embedded(self):
        output = render()
        self.assertNotIn("/*PAYLOAD*/null", output)
        self.assertNotIn("https://", output)
        self.assertIn("single_jump_candidate", output)
