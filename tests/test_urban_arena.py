import unittest
from dataclasses import replace
from random import Random

from tools.pilot_sim import Action, HZ, RUN_SPEED, _blocked
from tools.urban_arena import (
    Arena, ArenaBatch, BOULEVARD, LIMIT, MAX_SPEED, ROOFS, Trial,
    UNDERPASS, WALL, WALL_TICKS, circuits,
)
from tools.urban_probe import control, run


class UrbanTests(unittest.TestCase):
    def test_underpass(self):
        straight = run("straight", UNDERPASS)
        self.assertEqual((straight["completed"], straight["outcome"]), (1, "timeout"))
        env = Arena(UNDERPASS)
        for _ in range(210):
            x = env.state.pos[0]
            s = env.step(Action(1, crouch=270 < x < 350))
            if 350 < x < 460:
                self.assertTrue(s.crouched)
        self.assertGreater(s.pos[0], 467)
        self.assertFalse(s.crouched)
        self.assertEqual(run("underpass", UNDERPASS)["outcome"], "finish")

    def test_roofs_require_landings(self):
        env = Arena(ROOFS)
        env.state = replace(env.state, pos=(279., -170., 101.), grounded=False)
        self.assertFalse(env.step(Action()).entries)
        for _ in range(10):
            env.step(Action())
        self.assertEqual(len(env.state.entries), 1)
        report = run("roofs", ROOFS)
        self.assertEqual(report["outcome"], "finish")
        self.assertEqual(report["events"], dict(jump=3, air_jump=3, land=3))

    def test_jump_edges(self):
        env = Arena(BOULEVARD)
        for i in range(9):
            s = env.step(Action(jump=True))
            self.assertEqual(s.events, ("jump",) if i == 0 else ())
        for i in range(3):
            env.step(Action())
            s = env.step(Action(jump=True))
            self.assertEqual(s.events, ("air_jump",) if i == 0 else ())
        for _ in range(60):
            s = env.step(Action(jump=True))
        self.assertTrue(s.grounded and s.air_jump)

    def test_slide_hops(self):
        env = Arena(BOULEVARD)
        count = 0
        while not env.state.end:
            before = env.state
            action = control("hops", env)
            s = env.step(action)
            if "slide_jump" in s.events:
                count += 1
                self.assertTrue(before.sliding and before.grounded and action.crouch)
                self.assertEqual(action.forward, 0)
                self.assertLessEqual(s.speed, before.speed)
        self.assertEqual((s.end, count), ("finish", 6))
        self.assertGreater(s.speed, RUN_SPEED)
        self.assertEqual(env.result().completed, 4)

    def test_no_slide_from_run_or_crouch_alone(self):
        env = Arena(BOULEVARD)
        for _ in range(18):
            env.step(Action(1))
        self.assertFalse(env.step(Action(crouch=True)).sliding)
        for _ in range(30):
            self.assertFalse(env.step(Action(1, crouch=True)).sliding)

    def test_wall_kick_and_landing(self):
        env = Arena(WALL)
        while not env.state.end:
            s = env.step(control("wall", env))
            if "wall_jump" in s.events:
                self.assertLess(s.vel[1], 0)
                self.assertGreater(s.vel[2], 0)
                self.assertIsNone(s.wall)
        self.assertEqual(s.end, "finish")
        self.assertTrue(s.grounded)
        self.assertIsNone(s.used_wall)

    def test_same_wall_cannot_restart_before_landing(self):
        env = Arena(WALL)
        for _ in range(32):
            env.step(Action(1))
        env.step(Action(1, jump=True))
        for i in range(WALL_TICKS):
            s = env.step(Action(1))
            self.assertEqual(s.wall_ticks, i + 1)
        for _ in range(6):
            s = env.step(Action(1))
            self.assertFalse(s.grounded)
            self.assertIsNone(s.wall)
            self.assertIsNotNone(s.used_wall)

    def test_air_control(self):
        env = Arena(BOULEVARD)
        for _ in range(20):
            env.step(Action(1))
        env.step(Action(1, jump=True))
        for f in (1, .1, 0):
            self.assertEqual(env.step(Action(f)).speed, RUN_SPEED)
        s = env.step(Action(1, yaw_deg=90))
        self.assertGreater(s.vel[1], 0)
        self.assertGreater(s.speed, RUN_SPEED)
        env.state = replace(s, vel=(MAX_SPEED, 0., 0.))
        self.assertAlmostEqual(env.step(Action(right=1)).speed, MAX_SPEED)

    def test_route_orders(self):
        for n in (4, 5):
            self.assertEqual(circuits(17, n), circuits(17, n))
            seen = set()
            for seed in range(100):
                routes = circuits(seed, n)
                self.assertGreaterEqual(len(routes), 2)
                self.assertEqual(len({frozenset(t.targets) for t in routes}), 1)
                seen.update(routes)
            for trial in seen:
                result = run("circuit", trial)
                self.assertEqual((result["outcome"], result["completed"]), ("finish", n))

    def test_no_shortcuts_or_loops(self):
        env = Arena(UNDERPASS)
        for pos in [(625, 0, 0), (200, 0, 80), (170, 0, 0)]:
            env.state = replace(env.state, pos=pos)
            self.assertEqual(env.step(Action()).progress, 0)
        env.state = replace(env.state, pos=(170, 0, 0), vel=(260, 0, 0))
        self.assertEqual(env.step(Action(1)).progress, .25)
        for x in (175, 210, 150, 180):
            env.state = replace(env.state, pos=(x, 0, 0))
            self.assertEqual(env.step(Action()).progress, .25)
        self.assertEqual(env.result().charged_s, LIMIT / HZ)
        self.assertEqual(env.reset().entries, ())

    def test_reject_overlapping_gates(self):
        with self.assertRaises(ValueError):
            Trial(UNDERPASS.course, tuple((str(i), (100 + i, 0, 0)) for i in range(4)))

    def test_fall_and_reset(self):
        env = Arena(BOULEVARD)
        for _ in range(160):
            if env.step(Action(-1)).end:
                break
        self.assertEqual(env.result().outcome, "death")
        with self.assertRaises(RuntimeError):
            env.step(Action())
        self.assertEqual(env.reset(), Arena(BOULEVARD).state)

    def test_batch_reproducible_and_independent(self):
        b = ArenaBatch([WALL, WALL])
        ref = Arena(WALL)
        for _ in range(40):
            for _ in range(6):
                ref.step(Action(1))
            self.assertEqual(b.step([Action(1), Action()], 6)[0], ref.state)
            self.assertEqual(b.states[1].pos, WALL.course.spawn)
        b.reset(1)
        self.assertEqual(b.states[0], ref.state)

    def test_collisions(self):
        rng = Random(17)
        for trial in (WALL, UNDERPASS, ROOFS, BOULEVARD):
            env = Arena(trial)
            for _ in range(1000):
                a = Action(1, rng.choice((-1, 0, 1)), rng.randint(-75, 75),
                           rng.random() < .08, rng.random() < .25)
                s = env.step(a)
                self.assertFalse(_blocked(s.pos, env.hulls[s.crouched]))
                self.assertLessEqual(s.speed, MAX_SPEED + 1e-6)
                if s.end:
                    env.reset()
