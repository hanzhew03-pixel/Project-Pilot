from dataclasses import replace
import unittest

from tools.parkour import Keys, Parkour, SpeedBonus
from tools.ravine import Ravine, coach
from tools.urban_arena import BOULEVARD, LIMIT, WALL


def boulevard(hops):
    sim = Parkour(trial=BOULEVARD)
    total = bonus = 0.
    jumps = 0
    while not sim.env.state.end:
        s = sim.env.state
        t = s.tick - 25
        if not hops or t <= 0:
            keys = Keys(w=True, jump=hops and t == 0)
        elif t < 37:
            right = not 10 <= t < 28
            yaw = (-2.25 if right else 2.25) - sim.yaw
            keys = Keys(d=right, a=not right, yaw=yaw/6)
        else:
            keys = Keys(duck=True, jump=s.grounded)
        _, r, _, info = sim.step(keys, 1)
        jumps += info["events"].count("slide_jump")
        total += r
        bonus += info["speed_bonus"]
    return sim.env.state, total, bonus, jumps


class SpeedTests(unittest.TestCase):
    def test_same_track_running_and_hopping(self):
        slow, base, plain, _ = boulevard(False)
        fast, score, bonus, jumps = boulevard(True)
        self.assertEqual((slow.end, fast.end, jumps), ("finish", "finish", 6))
        self.assertEqual(plain, 0)
        self.assertGreater(bonus, 0)
        self.assertLess(fast.tick, slow.tick)
        self.assertAlmostEqual(score - base, bonus + (slow.tick-fast.tick)/LIMIT)

    def test_wall_bonus_and_batch(self):
        sim = Parkour(trial=WALL)
        bonus = 0.
        while not sim.env.state.end:
            x = sim.env.state.pos[0]
            _, _, _, info = sim.step(Keys(w=True, jump=179 < x < 190 or 450 < x < 465), 1)
            bonus += info["speed_bonus"]
        self.assertEqual(sim.env.state.end, "finish")
        self.assertGreater(bonus, 0)
        self.assertLessEqual(bonus, SpeedBonus.CAP)
        sim.reset()
        self.assertEqual(sim.speed_bonus.pending, 0)

    def test_no_spam_or_repeated_ground(self):
        sim = Parkour(trial=BOULEVARD)
        a = replace(sim.env.state, vel=(320., 0., 0.))
        b = replace(a, pos=(5., 380., 0.))
        meter = sim.speed_bonus
        self.assertEqual(meter.advance(a, b), 0)
        credit = meter.pending
        self.assertGreater(credit, 0)
        for _ in range(30):
            for prev, cur in ((b, a), (a, b), (b, b)):
                self.assertEqual(meter.advance(prev, cur), 0)
        self.assertEqual(credit, meter.pending)
        sideways = replace(b, pos=(6., 385., 0.), vel=(60., 300., 0.))
        meter.advance(b, sideways)
        self.assertEqual(credit, meter.pending)

    def test_ravine_reward_is_accounted_once(self):
        sim = Ravine()
        o = sim.reset()
        total = bonus = 0.
        while not sim.env.state.end:
            o, r, _, info = sim.step(coach(o))
            total += r
            bonus += info["speed_bonus"]
        self.assertGreater(bonus, 0)
        self.assertLessEqual(bonus, SpeedBonus.CAP)
        self.assertAlmostEqual(total, 6 + bonus - sim.env.state.tick/LIMIT)
