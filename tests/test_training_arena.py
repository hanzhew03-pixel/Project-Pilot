"""Offline unit tests for the training/ headless RL arena scaffolding."""
import math
from pathlib import Path
import unittest
import numpy as np

from training import (
    ActionCodec,
    Box,
    Discrete,
    LocalGeometrySensor,
    MultiDiscrete,
    PilotAction,
    PilotArenaEnv,
    RewardConfig,
    RouteReferee,
    RouteSpec,
    SubprocVecEnv,
    SyncVecEnv,
    Waypoint,
    make_course,
    sample_ordered_routes,
    scripted_pilot_policy,
)
from training.env import CORE_OBS_DIM


class SpaceAndCodecTests(unittest.TestCase):
    def test_spaces_and_sampling(self):
        rng = np.random.default_rng(42)
        box = Box(-1.0, 1.0, shape=(4,))
        sample = box.sample(rng)
        self.assertTrue(box.contains(sample))
        self.assertFalse(box.contains(np.array([2.0, 0.0, 0.0, 0.0])))
        self.assertFalse(box.contains(np.array([np.nan, 0.0, 0.0, 0.0])))

        disc = Discrete(5)
        self.assertTrue(disc.contains(disc.sample(rng)))
        self.assertFalse(disc.contains(True))
        self.assertFalse(disc.contains(5))

        md = MultiDiscrete([3, 2, 4])
        ms = md.sample(rng)
        self.assertTrue(md.contains(ms))
        self.assertFalse(md.contains([3, 0, 0]))

    def test_action_codec_roundtrip_and_rejection(self):
        codec = ActionCodec()
        act = PilotAction(forward=1.0, right=-1.0, yaw_delta_deg=6.0,
                          jump=True, crouch=False, sprint=True, wall_intent="left")
        vec = codec.encode(act)
        self.assertTrue(codec.space.contains(vec))
        decoded = codec.decode(vec)
        self.assertEqual(decoded, act)

        with self.assertRaises(ValueError):
            codec.decode([9, 0, 0, 0, 0, 0, 0])
        with self.assertRaises(ValueError):
            PilotAction(forward=float("nan"))
        with self.assertRaises(ValueError):
            PilotAction(wall_intent="teleport")


class RouteAndD033Tests(unittest.TestCase):
    def test_continuous_segment_prevents_waypoint_tunneling(self):
        wp = Waypoint("gate", (100.0, 0.0, 0.0), radius_xy=20.0, radius_z=30.0)
        # Fast pilot steps from x=50 to x=150 in one step, never ending inside radius 20.
        self.assertTrue(wp.reached_along_segment((50.0, 0.0, 0.0), (150.0, 0.0, 0.0)))
        self.assertFalse(wp.reached_along_segment((50.0, 40.0, 0.0), (150.0, 40.0, 0.0)))

        ground_wp = Waypoint("pad", (100.0, 0.0, 0.0), radius_xy=20.0, radius_z=30.0, require_ground=True)
        self.assertFalse(ground_wp.reached_along_segment((50.0, 0.0, 0.0), (150.0, 0.0, 0.0), grounded=False))
        self.assertTrue(ground_wp.reached_along_segment((50.0, 0.0, 0.0), (150.0, 0.0, 0.0), grounded=True))

    def test_spawn_inside_first_waypoint_rejected(self):
        with self.assertRaises(ValueError):
            RouteSpec("bad", (0.0, 0.0, 0.0), 0.0, (Waypoint("w0", (10.0, 0.0, 0.0), radius_xy=25.0),))

    def test_d033_random_order_routes_mix_short_and_long_legs(self):
        pool = {
            "nw": Waypoint("nw", (-460.0, 460.0, 0.0)),
            "near_nw": Waypoint("near_nw", (-260.0, 420.0, 0.0)),
            "se": Waypoint("se", (460.0, -460.0, 0.0)),
            "ne": Waypoint("ne", (460.0, 440.0, 0.0)),
            "sw": Waypoint("sw", (-460.0, -440.0, 0.0)),
        }
        for count in (4, 5):
            routes = sample_ordered_routes(
                pool, spawn=(0.0, 0.0, 0.0), spawn_yaw=0.0,
                map_span=1200.0, count=count, seed=17, num_orders=2,
            )
            self.assertEqual(len(routes), 2)
            names0 = [w.name for w in routes[0].waypoints]
            names1 = [w.name for w in routes[1].waypoints]
            self.assertEqual(set(names0), set(names1))
            self.assertNotEqual(names0, names1)
            for r in routes:
                legs = [math.hypot(b.pos[0] - a.pos[0], b.pos[1] - a.pos[1])
                        for a, b in zip(r.waypoints, r.waypoints[1:])]
                self.assertTrue(any(d <= 0.30 * 1200.0 for d in legs))
                self.assertTrue(any(d >= 0.70 * 1200.0 for d in legs))


class RewardRefereeTests(unittest.TestCase):
    def _route(self):
        return RouteSpec(
            "test", (0.0, 0.0, 0.0), 0.0,
            (Waypoint("a", (200.0, 0.0, 0.0), radius_xy=20.0),
             Waypoint("b", (400.0, 0.0, 0.0), radius_xy=20.0)),
            time_limit=20.0,
        )

    def test_no_progress_farming_on_backtrack(self):
        ref = RouteReferee(self._route())
        r1, _, _, _ = ref.step((0, 0, 0), (100, 0, 0), (260, 0, 0), 0.4,
                               grounded=True, wall_running=False, can_stand=True, events=())
        # Reverse back to 20, then re-approach to 100 -> must NOT re-earn progress reward!
        r_back, _, _, _ = ref.step((100, 0, 0), (20, 0, 0), (-200, 0, 0), 0.4,
                                   grounded=True, wall_running=False, can_stand=True, events=())
        r_re, _, _, _ = ref.step((20, 0, 0), (100, 0, 0), (260, 0, 0), 0.4,
                                 grounded=True, wall_running=False, can_stand=True, events=())
        self.assertGreater(r1, 0.2)
        self.assertLessEqual(r_back, 0.0)
        self.assertLessEqual(r_re, 0.0)

    def test_d040_speed_bonus_settled_only_on_arrival_and_capped(self):
        ref = RouteReferee(self._route())
        # High speed approach (380 HU/s) without reaching waypoint yet -> speed_bonus=0.
        _, _, _, info1 = ref.step((0, 0, 0), (150, 0, 0), (380, 0, 0), 0.4,
                                  grounded=True, wall_running=False, can_stand=True, events=())
        self.assertEqual(info1["speed_bonus"], 0.0)
        # Reach first waypoint -> settles <= 0.2 (half of 0.4 cap).
        _, _, _, info2 = ref.step((150, 0, 0), (200, 0, 0), (380, 0, 0), 0.13,
                                  grounded=True, wall_running=False, can_stand=True, events=())
        self.assertGreater(info2["speed_bonus"], 0.15)
        self.assertLessEqual(info2["speed_bonus"], 0.2 + 1e-9)
        # Reach second waypoint at high speed -> total settled <= 0.4 strictly < 1.0.
        _, term, _, info3 = ref.step((200, 0, 0), (400, 0, 0), (400, 0, 0), 0.5,
                                     grounded=True, wall_running=False, can_stand=True, events=())
        self.assertTrue(term)
        m = ref.metrics()
        self.assertTrue(m.completed)
        self.assertLessEqual(m.speed_bonus_settled, 0.4 + 1e-9)
        self.assertGreater(m.speed_bonus_settled, 0.35)

    def test_d025_loiter_grace_and_forced_crouch_exclusion(self):
        ref = RouteReferee(self._route())
        # During startup grace (< 1.0 s), zero speed is NOT penalized as loitering.
        for _ in range(18):
            ref.step((0, 0, 0), (0, 0, 0), (0, 0, 0), 0.05,
                     grounded=True, wall_running=False, can_stand=True, events=())
        self.assertEqual(ref.loiter_steps, 0)
        # When overhead-blocked (can_stand=False), forced low crouch is NOT loitering.
        for _ in range(60):
            ref.step((0, 0, 0), (0, 0, 0), (80, 0, 0), 0.05,
                     grounded=True, wall_running=False, can_stand=False, events=())
        self.assertEqual(ref.loiter_steps, 0)
        # Open ground prolonged loitering eventually triggers loiter penalty and stalls.
        stalled = False
        for _ in range(100):
            _, term, _, info = ref.step((0, 0, 0), (0, 0, 0), (20, 0, 0), 0.05,
                                        grounded=True, wall_running=False, can_stand=True, events=())
            if term and info["termination_reason"] == "stalled":
                stalled = True
                break
        self.assertTrue(stalled)
        self.assertGreater(ref.loiter_steps, 0)


class PilotArenaEnvTests(unittest.TestCase):
    def test_obs_shape_finiteness_and_done_guard(self):
        env = PilotArenaEnv("flat_sprint", decision_ticks=3, enable_sensors=True)
        obs, info = env.reset(seed=7)
        self.assertEqual(obs.shape, (CORE_OBS_DIM + LocalGeometrySensor().dim,))
        self.assertTrue(env.observation_space.contains(obs))
        self.assertEqual(info["route_name"], "flat_sprint")

        # Run scripted baseline to completion.
        done = False
        for _ in range(200):
            obs, rew, term, trunc, info = env.step(scripted_pilot_policy(obs))
            self.assertTrue(env.observation_space.contains(obs))
            self.assertTrue(math.isfinite(rew))
            if term or trunc:
                done = True
                break
        self.assertTrue(done)
        self.assertTrue(info["metrics"].completed)
        self.assertGreater(info["metrics"].mean_speed_xy, 220.0)
        with self.assertRaises(RuntimeError):
            env.step(PilotAction())

    def test_scripted_baseline_completes_all_four_courses(self):
        for course_name in ("flat_sprint", "slide_hurdle", "wall_corridor", "mixed_five_point"):
            env = PilotArenaEnv(course_name, decision_ticks=3, enable_sensors=True)
            obs, _ = env.reset(seed=0)
            info = None
            for _ in range(900):
                obs, _, term, trunc, info = env.step(scripted_pilot_policy(obs))
                if term or trunc:
                    break
            with self.subTest(course=course_name):
                self.assertIsNotNone(info)
                self.assertIn("metrics", info)
                self.assertTrue(info["metrics"].completed, f"{course_name} ended with {info['metrics']}")

    def test_ego_observation_is_rotation_invariant(self):
        # Rotating spawn yaw and waypoint by 90 deg on flat floor produces identical local obs.
        bundle = make_course("flat_sprint")
        r0 = RouteSpec("r0", (0, 0, 0), 0.0, (Waypoint("g", (400, 0, 0)),))
        r90 = RouteSpec("r90", (0, 0, 0), 90.0, (Waypoint("g", (0, 400, 0)),))
        e0 = PilotArenaEnv(bundle, enable_sensors=False)
        e90 = PilotArenaEnv(bundle, enable_sensors=False)
        o0, _ = e0.reset(route=r0)
        o90, _ = e90.reset(route=r90)
        np.testing.assert_allclose(o0, o90, atol=1e-5)
        for _ in range(10):
            act = PilotAction(forward=1.0, sprint=True, yaw_delta_deg=3.0)
            o0, rw0, _, _, _ = e0.step(act)
            o90, rw90, _, _, _ = e90.step(act)
            np.testing.assert_allclose(o0, o90, atol=1e-4)
            self.assertAlmostEqual(rw0, rw90, places=5)

    def test_sync_and_subproc_vec_env_match_deterministically(self):
        sync = SyncVecEnv([lambda: PilotArenaEnv("flat_sprint", decision_ticks=3, enable_sensors=True) for _ in range(2)])
        specs = [{"course": "flat_sprint", "decision_ticks": 3, "enable_sensors": True} for _ in range(2)]
        with sync, SubprocVecEnv(specs) as sub:
            os1, _ = sync.reset(seed=10)
            op1, _ = sub.reset(seed=10)
            np.testing.assert_allclose(os1, op1, atol=1e-6)
            saw_final = False
            for _ in range(85):
                acts = [scripted_pilot_policy(os1[i]) for i in range(2)]
                os1, rs, ts, trs, is_ = sync.step(acts)
                op1, rp, tp, trp, ip_ = sub.step(acts)
                np.testing.assert_allclose(os1, op1, atol=1e-6)
                np.testing.assert_allclose(rs, rp, atol=1e-6)
                np.testing.assert_array_equal(ts, tp)
                np.testing.assert_array_equal(trs, trp)
                if any("final_info" in x for x in ip_):
                    saw_final = True
            self.assertTrue(saw_final)


if __name__ == "__main__":
    unittest.main()
