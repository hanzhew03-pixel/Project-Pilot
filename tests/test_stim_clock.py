"""Press, hold and re-arm across tactical and decision clocks. No learning."""
from dataclasses import replace
import unittest
from training import PilotAction, PilotArenaEnv, RewardConfig
from training.env import CORE_OBS_DIM


def create(ticks):
    env = PilotArenaEnv("flat_sprint", allow_tactical=True, decision_ticks=ticks,
                        enable_sensors=False, reward_cfg=RewardConfig(stall_limit_s=30))
    env.reset(route=replace(env.route, time_limit=30))
    return env


class StimClock(unittest.TestCase):
    def tick(self, env, held):
        obs, _, end, timeout, info = env.step(PilotAction(tactical=held))
        self.assertFalse(end or timeout)
        self.assertEqual(info["tactical_held"], held)
        return info["tactical_triggered"], obs[CORE_OBS_DIM:]

    def test_no_implicit_release(self):
        for ticks in (1, 3, 6):
            with self.subTest(ticks=ticks):
                env = create(ticks)
                for k in range(1296 // ticks):
                    fired, obs = self.tick(env, True)
                    self.assertEqual(fired, k == 0)
                self.assertEqual(tuple(obs), (0., 0.))
                self.assertIsNone(env.arena.tactical.age)
                self.assertFalse(self.tick(env, False)[0])
                self.assertTrue(self.tick(env, True)[0])

    def test_accepted_edge_on_ready_tick(self):
        for ticks in (1, 3, 6):
            env = create(ticks)
            for k in range(1284 // ticks + 1):
                pressed = k in (0, 2, 1284 // ticks)
                fired, _ = self.tick(env, pressed)
                self.assertEqual(fired, k in (0, 1284 // ticks))

    def test_no_buffered_press(self):
        env = create(1)
        for k in range(1287):
            fired, obs = self.tick(env, k == 0 or k >= 1283)
            self.assertEqual(fired, k == 0)
            self.assertEqual(obs[0], float(k < 186))
            self.assertEqual(obs[1] > 0, k < 1284)
            self.assertEqual(env.arena.tactical.heal_tick(env.arena.cfg["combat_tactical"], 6),
                             12 if k < 180 else 6)

    def test_mid_decision_ready(self):
        env = create(5)
        for k in range(258):
            fired, _ = self.tick(env, k == 0 or k >= 256)
            self.assertEqual(fired, k == 0)

    def test_boosted_sprint_expires_without_velocity_snap(self):
        from training.routes import CourseBundle, RouteSpec, Waypoint, _build_synthetic_geometry
        floor = _build_synthetic_geometry([([-120, -150, -32], [3400, 150, 0])])
        route = RouteSpec("long", (0, 0, 0), 0, (Waypoint("goal", (3000, 0, 0)),))
        env = PilotArenaEnv(CourseBundle(floor, route), allow_tactical=True,
                            decision_ticks=1, enable_sensors=False)
        env.reset()
        speeds = {}
        for k in range(-30, 210):
            obs, _, done, timeout, info = env.step(
                PilotAction(forward=1., sprint=True, tactical=(k == 0)))
            self.assertFalse(done or timeout)
            self.assertEqual(info["tactical_triggered"], k == 0)
            speeds[k] = float(env.arena.vel[0])
            self.assertEqual(obs[CORE_OBS_DIM], float(0 <= k < 186))
        self.assertAlmostEqual(speeds[-1], 260.)
        self.assertAlmostEqual(speeds[185], 468.)
        self.assertTrue(260. < speeds[186] < speeds[185])
        self.assertAlmostEqual(speeds[209], 260.)

    def test_reset_and_rejected_input(self):
        env = create(3)
        self.assertTrue(self.tick(env, True)[0])
        age = env.arena.tactical.age
        with self.assertRaises(ValueError):
            env.step([0]*7)
        self.assertEqual(env.arena.tactical.age, age)
        self.assertTrue(env.arena.tactical.held)
        env.reset()
        self.assertFalse(env.arena.tactical.held)
        self.assertIsNone(env.arena.tactical.age)
        self.assertTrue(self.tick(env, True)[0])


if __name__ == "__main__":
    unittest.main()
