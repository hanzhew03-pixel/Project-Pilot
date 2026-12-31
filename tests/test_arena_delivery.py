"""Offline checks only, no learning or raw-map dependency."""
from dataclasses import replace
import unittest
import numpy as np

from training import PilotAction, PilotArenaEnv, make_course
from training.env import MOTION_CONFIG
from training.check_arena import probe
from training.spawn import ground_marker


class ArenaDelivery(unittest.TestCase):
    def test_default_and_explicit_legacy(self):
        env = PilotArenaEnv()
        self.assertEqual(env.arena.cfg["wall_substep"]["rate"], 144)
        self.assertEqual(env.arena.cfg["air_substep"]["rate"], 144)
        old = PilotArenaEnv(config_path=MOTION_CONFIG.with_name("physics_config.json"))
        self.assertNotIn("wall_substep", old.arena.cfg)

    def test_reject_bad_action_before_mutation(self):
        env = PilotArenaEnv()
        env.reset()
        before = env.arena.feet.copy()
        for invalid in ([1.5]*7, [False]*7, [-1]*7, [1]*6):
            with self.assertRaises(ValueError):
                env.step(invalid)
            np.testing.assert_array_equal(env.arena.feet, before)
            self.assertEqual(env._step_count, 0)

    def test_wall_reset(self):
        env = PilotArenaEnv("wall_corridor")
        reference, _ = env.reset(seed=6)
        from training.baselines import scripted_pilot_policy
        obs = reference
        for _ in range(100):
            obs, _, done, limit, _ = env.step(scripted_pilot_policy(obs))
            if env.arena.wall_normal is not None or done or limit:
                break
        self.assertIsNotNone(env.arena.wall_normal)
        np.testing.assert_array_equal(env.reset(seed=6)[0], reference)
        self.assertIsNone(env.arena.wall_normal)
        self.assertIsNone(env.arena._wall_sub)
        self.assertIsNone(env.arena._air_sub)
        self.assertFalse(env.arena.held_jump)

    def test_manual_route_and_invalid_markers(self):
        env = PilotArenaEnv()
        env.reset()
        route = replace(env.route, spawn=(0., 0., 18.))
        env.reset(route=route)
        self.assertEqual(env.arena.feet[2], 18.)
        with self.assertRaises(ValueError):
            env.reset(route=replace(route, ground_markers=True))
        with self.assertRaises(RuntimeError):
            env.step(PilotAction())

    def test_projection(self):
        bundle = make_course()
        arena = PilotArenaEnv(bundle).arena
        for z in (-2., 0., 20., 200.):
            p = ground_marker(arena, (0., 0., z))
            np.testing.assert_allclose(p, (0., 0., 0.), atol=1e-6)
        with self.assertRaises(ValueError):
            ground_marker(arena, (1e6, 1e6, 10.))

    def test_scripted_stim_pair_without_training(self):
        from training.eval_harness import evaluate_policy
        from training.baselines import scripted_pilot_policy
        def episode(stim):
            report = evaluate_policy(
                lambda obs: scripted_pilot_policy(obs, use_stim=stim),
                label="script", is_scripted_baseline=True,
                suite=(("stim_combo_lane", 0),), allow_tactical=True)
            return report["episodes"][0]

        base, boosted = episode(False), episode(True)
        for ep in (base, boosted):
            self.assertTrue(ep["completed"])
            self.assertEqual(ep["slide_count"], 1)
            self.assertEqual(ep["wallrun_count"], 1)
        self.assertLess(boosted["elapsed_s"], base["elapsed_s"] - 0.8)
        self.assertGreater(boosted["mean_speed_xy"], base["mean_speed_xy"] + 80)
        self.assertGreater(boosted["peak_speed_xy"], base["peak_speed_xy"] + 100)

    def test_chained_kicks(self):
        report = probe("double_wall")
        self.assertGreaterEqual(report["events"]["kick"], 2)
        self.assertTrue(report["completed"])
