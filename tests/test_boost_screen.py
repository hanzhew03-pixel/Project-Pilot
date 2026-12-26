"""Characterize the current model. These values are not game acceptance targets."""
import math
import unittest

from tools.boost_screen import probe, slide


class BoostScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = probe()

    def test_gravity_and_run(self):
        self.assertEqual(self.data["free_g"], 750)
        self.assertEqual(self.data["wall"]["wall_g"], 150)
        self.assertEqual(self.data["flat"]["run_peak"], 260)

    def test_slide_boundary(self):
        slides = self.data["slides"]
        self.assertEqual(slides[260][0]["after"], 240)
        # Evaluate entry before the first drag step and exit after that step.
        self.assertNotIn("slide_start", slide(264.999)[0]["events"])
        for speed in (265, 266, 300):
            self.assertIn("slide_start", slides[speed][0]["events"])
            self.assertNotIn("slide_start", slides[speed][1]["events"])
            self.assertEqual([s["delta"] for s in slides[speed]], [-.75, -.75])

    def test_wall_gain(self):
        wall = self.data["wall"]
        self.assertIn("wall_start", wall["entry"]["events"])
        self.assertEqual(wall["entry"]["delta"], 6)
        self.assertEqual(wall["next_step"]["delta"], 6)
        self.assertEqual(wall["exits"][10]["hold"]["after"], 320)

    def test_kick_vs_hold(self):
        exits = self.data["wall"]["exits"]
        self.assertGreater(exits[12]["vz_before"], 0)
        self.assertLess(exits[54]["vz_before"], 0)
        for tick in (12, 32, 53, 54):
            jump = exits[tick]["jump"]
            self.assertIn("wall_jump", jump["events"])
            self.assertEqual(jump["velocity"][:2], (320, -175))
            self.assertAlmostEqual(jump["after"], math.hypot(320, 175))
            self.assertEqual(exits[tick]["hold"]["after"], 320)
        self.assertIn("air_jump", exits[55]["jump"]["events"])
        self.assertEqual(exits[55]["jump"]["delta"], 0)
