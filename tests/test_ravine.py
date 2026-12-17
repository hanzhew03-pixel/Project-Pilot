from dataclasses import replace
import unittest

from tools.parkour import Keys, guide
from tools.ravine import Pace, PacedParkour, Ravine, coach, run


class RavineTests(unittest.TestCase):
    def test_ordered_transfers_both_sides(self):
        for side in (-1, 1):
            state, info = run(side=side)
            self.assertEqual(state.end, "finish")
            self.assertEqual(len(state.entries), 6)
            self.assertEqual(info["transfers"], (2, 3, 4))
            self.assertEqual(info["errors"], 0)

    def test_no_walls_or_no_kicks(self):
        self.assertEqual(run(walls=False)[0].end, "fall")
        def no_kicks(o):
            return replace(coach(o), jump=o["grounded"] and coach(o).jump)
        self.assertEqual(run(no_kicks)[0].end, "fall")
        sim = Ravine(walls=False)
        while not sim.env.state.end:
            s = sim.env.state
            sim.step(Keys(w=True, jump=s.tick in (147, 199)), 1)
        self.assertEqual(sim.env.state.end, "fall")
        self.assertLess(sim.env.state.pos[0], sim.gaps[0][1])

    def test_skip_and_reset(self):
        sim = Ravine()
        edge, far, _, _ = sim.gaps[0]
        sim.env.state = replace(sim.env.state, pos=(far+10, 0, 0))
        _, reward, done, info = sim.step(Keys())
        self.assertTrue(done)
        self.assertLess(reward, 0)
        self.assertEqual(info["end"], "skipped_wall")
        self.assertEqual(sim.env.result().outcome, "skipped_wall")
        sim.reset()
        self.assertEqual(sim.transfers, [0]*3)
        self.assertEqual(sim.observe()["edge"], edge)

    def test_tap_not_counted(self):
        sim = Ravine()
        state = sim.env.state
        for ticks, y, expected in ((9, 30, 0), (10, -30, 0), (10, 30, 1), (11, 30, 1)):
            prev = replace(state, pos=(800, y, 40), grounded=False, wall_ticks=ticks,
                           wall=(1, -1 if y > 0 else 1, y))
            sim.check(prev, replace(prev, events=("wall_jump",)), [])
            self.assertEqual(sim.transfers[0], expected)

    def test_persistent_low_speed_and_forced_clearance(self):
        sim = Ravine()
        for _ in range(2):
            self.assertFalse(sim.step(Keys(), 60)[2])
        self.assertFalse(sim.step(Keys(), 29)[2])
        _, reward, done, info = sim.step(Keys(), 60)
        self.assertTrue(done)
        self.assertEqual((info["ticks"], info["end"]), (1, "slow"))
        self.assertLess(reward, -1)
        sim.reset()
        self.assertEqual(sim.observe()["slow_ticks"], 0)
        p = Pace()
        for t in range(61, 180):
            self.assertFalse(p.update(t, 105, False, True))
        for t in range(180, 270):
            failure = p.update(t, 0, False, True)
        self.assertEqual(failure, "slow")

    def test_three_discrete_losses_not_one(self):
        p = Pace()
        seq = [250]*12 + [170]*25
        faults = [p.update(t, speed, True) for t, speed in enumerate(seq*3, 61)]
        self.assertEqual(list(filter(bool, faults)), ["dip", "dip", "drops"])
        self.assertEqual(p.errors, 3)
        p = Pace()
        for t, speed in enumerate(([260]*12 + [180]*11)*5, 61):
            self.assertFalse(p.update(t, speed, True))
        self.assertEqual(p.errors, 0)

    def test_third_brake_ends_episode(self):
        sim = Ravine()
        sim.step(Keys(w=True), 60)
        for i, ticks in enumerate((12, 23, 23), 1):
            sim.step(Keys(w=True), ticks)
            _, r, done, info = sim.step(Keys(), 17)
            self.assertEqual(info["errors"], i)
            self.assertLess(r, -.5)
            self.assertEqual(done, i == 3)
        self.assertEqual(sim.env.result().outcome, "drops")

    def test_paced_rooftops(self):
        sim = PacedParkour()
        obs = sim.reset()
        while not sim.env.state.end:
            obs, _, _, info = sim.step(guide(obs))
        self.assertEqual((info["errors"], info["end"]), (0, "finish"))
