"""Run after applying the experimental patch to a disposable copy."""
import math

import unittest
from diagnose17 import arena, state, simulate, decay, rows, CONFIG
from trial17 import enable
import dynamics5


class Coast(unittest.TestCase):
    def setUp(self):
        self.e = enable(arena())

    def test_negative_controls(self):
        e = self.e
        for speed, kick, land in [(469.999, True, True), (495.001, True, True),
                                  (480, False, True), (480, True, False)]:
            with self.subTest(speed=speed, kick=kick, land=land):
                state(e, speed, land)
                e.after_kick = kick
                e.step(crouch=True)
                self.assertIsNone(e.kick_slide_age)
                e.in_slide = e.landed_coast = e.after_kick = True
                e.vel[1] = 480
                e.step(crouch=True)
                self.assertIsNone(e.kick_slide_age)

    def test_immediate(self):
        for speed in (470., 495.):
            pre, post = simulate(self.e, speed, 0, False)
            self.assertAlmostEqual(pre-post, 12)
            self.assertIsNone(self.e.kick_slide_age)

    def test_window(self):
        for speed in (470., 480., 495.):
            for boost in (False, True):
                for i in range(1, 8):
                    with self.subTest(speed=speed, boost=boost, delay=i):
                        pre, post = simulate(self.e, speed, i, boost)
                        expected = 0 if hasattr(dynamics5, 'quick_hop') and i >= 6 else 12
                        self.assertAlmostEqual(pre-post, expected)
                        self.assertEqual(self.e.coast_extrapolated, i > 5)
                        self.assertIsNone(self.e.kick_slide_age)
                        self.e.step(crouch=True)
                        self.assertFalse(self.e.coast_extrapolated)

    def test_integral(self):
        e = self.e
        h = 1/144
        for boost in (False, True):
            state(e, 480.)
            e.step(crouch=True, tactical=boost)
            self.assertAlmostEqual(e.vel[1], decay(e.cfg, 480., 1/60-h, boost))
            # Independent midpoint quadrature over one displacement interval.
            x = sum(decay(e.cfg, 480., max(0., (j+.5)/60000-h), boost)
                    for j in range(1000))/60000
            self.assertAlmostEqual(x, e.feet[1], places=6)

    def test_ablations(self):
        e = enable(self.e, entry_hold_s=0., use_stim_decay=False)
        pre, _ = simulate(e, 490., 1, True)
        self.assertAlmostEqual(pre, decay(e.cfg, 490., 1/60))

    def test_interrupt(self):
        e = self.e
        for mode in ("stand", "drive", "cap", "reset", "reload"):
            with self.subTest(mode=mode):
                state(e, 480.)
                e.step(crouch=True)
                self.assertIsNotNone(e.kick_slide_age)
                if mode == "stand":
                    e.step()
                elif mode == "drive":
                    e.step((1, 0), crouch=True)
                elif mode == "cap":
                    e.vel[1] = e.cfg["flat_slide"]["cap"]
                    e.step(crouch=True)
                elif mode == "reset":
                    state(e, 480.)
                else:
                    e.reload(CONFIG)
                self.assertIsNone(e.kick_slide_age)

    def test_validation(self):
        e = self.e
        old = e.cfg
        for arg in (dict(entry_hold_s=-.01), dict(entry_hold_s=1.), dict(entry_hold_s=True),
                    dict(coast_window_s=math.inf), dict(use_stim_decay=1), dict(unknown=0)):
            with self.assertRaises(ValueError):
                enable(e, **arg)
            self.assertIs(e.cfg, old)

    def test_table(self):
        dataset = list(rows())
        self.assertEqual(len({row[0] for row in dataset}), 10)
        for k, group, v, pre, post, dt, gap in dataset:
            self.assertEqual(v > 600, group == "unsafe")
            self.assertAlmostEqual(pre-post, 12., delta=.0001)
            if group != "unsafe":
                p, a = simulate(self.e, v, round(dt*60), group == "late")
                self.assertAlmostEqual(p-a, 12.)


if __name__ == "__main__":
    unittest.main()
