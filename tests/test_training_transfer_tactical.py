"""Unit tests for D-024/D-026/D-029 movement metrics, D-031 transfer eval, and D-043 tactical opt-in."""
import unittest
import numpy as np

from training.baselines import scripted_pilot_policy
from training.env import PilotArenaEnv
from training.movement_metrics import StepRecord, analyze_movement_episode
from training.spaces import ActionCodec, PilotAction
from training.transfer_eval import (
    UNSEEN_BLIND_SUITE,
    evaluate_transfer_and_forgetting,
    make_unseen_course,
)


class TestMovementMetricsD024D026(unittest.TestCase):
    def test_best_1s_mean_gap_splitting_retention_and_bhop_chains(self):
        # Construct deterministic 20 Hz trajectory (dt = 0.05 s) with:
        # - high-speed run -> slide-hop -> bunny-hop chain -> 0.25s gap -> slower segment
        recs = []
        t = 0.0
        for i in range(40):  # 0.00 .. 1.95 s (continuous)
            spd = 300.0
            grounded = True
            in_slide = False
            events = ()
            if i == 5:
                in_slide = True
                events = ("slide",)
                spd = 340.0
            elif i == 6:
                grounded = False
                events = ("jump",)
                spd = 320.0
            elif i == 8:
                grounded = True
                spd = 270.0  # dip below 0.95*320=304 -> recovers at i=10
            elif i == 10:
                grounded = False
                events = ("jump",)
                spd = 310.0
            elif i == 12:
                grounded = True
                in_slide = True
                events = ("slide",)
                spd = 330.0
            elif i == 13:
                grounded = False
                events = ("jump",)
                spd = 325.0
            recs.append(StepRecord(t=t, speed_xy=spd, grounded=grounded, in_slide=in_slide, wall_running=False, events=events))
            t += 0.05
        # Insert > 125 ms gap (0.30 s) so segment splits
        t += 0.25
        for i in range(5):
            recs.append(StepRecord(t=t, speed_xy=150.0, grounded=True, in_slide=False, wall_running=False, events=()))
            t += 0.05

        diag = analyze_movement_episode(recs)
        self.assertEqual(diag["gap_segments_dropped"], 1)
        self.assertGreaterEqual(diag["best_1s_mean_speed_xy"], 295.0)
        self.assertGreater(diag["longest_high_speed_streak_s"], 1.5)
        self.assertEqual(diag["slide_hop_count"], 2)
        self.assertGreaterEqual(diag["max_plain_bhop_chain"], 1)
        self.assertGreaterEqual(diag["max_slide_bhop_chain"], 1)
        self.assertGreaterEqual(diag["event_retention"]["slide"]["count"], 1)
        self.assertGreaterEqual(diag["event_retention"]["landing"]["count"], 1)


class TestTacticalOptInD043(unittest.TestCase):
    def test_default_codec_blocks_tactical_and_opt_in_activates_stim(self):
        default_codec = ActionCodec()
        self.assertEqual(default_codec.space.nvec.tolist(), [3, 3, 5, 2, 2, 2, 4])
        with self.assertRaises(ValueError):
            default_codec.decode(PilotAction(forward=1.0, sprint=True, tactical=True))

        tac_codec = ActionCodec(allow_tactical=True)
        self.assertEqual(tac_codec.space.nvec.tolist(), [3, 3, 5, 2, 2, 2, 4, 2])
        act = PilotAction(forward=1.0, sprint=True, tactical=True)
        enc = tac_codec.encode(act)
        self.assertEqual(len(enc), 8)
        self.assertEqual(int(enc[7]), 1)
        self.assertTrue(tac_codec.decode(enc).tactical)

        env_base = PilotArenaEnv("flat_sprint", enable_sensors=True, allow_tactical=False)
        env_stim = PilotArenaEnv("flat_sprint", enable_sensors=True, allow_tactical=True)
        self.assertEqual(env_base.observation_space.shape, (47,))
        self.assertEqual(env_stim.observation_space.shape, (49,))

        obs0, _ = env_stim.reset(seed=0)
        # Initially Stim not active (0.0) and cooldown 0.0 (ready)
        self.assertAlmostEqual(float(obs0[26]), 0.0)
        self.assertAlmostEqual(float(obs0[27]), 0.0)
        # Trigger Stim while sprinting forward -> speed exceeds standard 260 sprint cap!
        obs1, _, _, _, info1 = env_stim.step(PilotAction(forward=1.0, sprint=True, tactical=True))
        self.assertAlmostEqual(float(obs1[26]), 1.0)
        self.assertGreater(float(obs1[27]), 0.9)
        for _ in range(10):
            obs1, _, _, _, info1 = env_stim.step(PilotAction(forward=1.0, sprint=True, tactical=False))
        self.assertGreater(info1["speed_xy"], 280.0)

    def test_scripted_policy_sensor_alignment_identical_with_or_without_tactical_obs(self):
        # Regression test: 49-dim obs (26 core + 2 tactical + 21 sensors) must read trailing 21 sensors
        # identically to 47-dim obs (26 core + 21 sensors) when use_stim=False.
        for cname in ("slide_hurdle", "wall_corridor"):
            e47 = PilotArenaEnv(cname, enable_sensors=True, allow_tactical=False)
            e49 = PilotArenaEnv(cname, enable_sensors=True, allow_tactical=True)
            o47, _ = e47.reset(seed=0)
            o49, _ = e49.reset(seed=0)
            for _ in range(40):
                a47 = scripted_pilot_policy(o47, use_stim=False)
                a49 = scripted_pilot_policy(o49, use_stim=False)
                self.assertEqual(a47, a49)
                o47, r47, t47, tr47, _ = e47.step(a47)
                o49, r49, t49, tr49, _ = e49.step(a49)
                self.assertAlmostEqual(r47, r49, places=6)
                self.assertEqual((t47, tr47), (t49, tr49))
                if t47 or tr47:
                    break

    def test_stim_combo_lane_paired_eval_and_full_demo_bc_ppo_tactical_pipeline(self):
        from pathlib import Path
        import tempfile
        from training.bc_core import BCConfig, BCUpdater
        from training.demo_collector import collect_scripted_demos, verify_bc_to_ppo_checkpoint_handoff
        from training.eval_harness import evaluate_policy
        from training.gate_guard import D016StopConditions, TrainingSignoff
        from training.policy import FactorizedMLPPolicy
        from training.ppo_core import PPOConfig
        from training.runner import ExperimentSpec, GatedExperimentRunner
        from tests.test_training_ppo_core import _synthetic_gate_payload

        # Paired Stim vs no-Stim eval on D-043 stim_combo_lane
        r_no = evaluate_policy(
            lambda o: scripted_pilot_policy(o, use_stim=False),
            label="no_stim",
            is_scripted_baseline=True,
            suite=(("stim_combo_lane", 0),),
            allow_tactical=True,
        )
        r_st = evaluate_policy(
            lambda o: scripted_pilot_policy(o, use_stim=True),
            label="with_stim",
            is_scripted_baseline=True,
            suite=(("stim_combo_lane", 0),),
            allow_tactical=True,
        )
        ep_no, ep_st = r_no["episodes"][0], r_st["episodes"][0]
        self.assertTrue(ep_no["completed"])
        self.assertTrue(ep_st["completed"])
        self.assertGreaterEqual(ep_st["wallrun_count"], 1)
        self.assertGreaterEqual(ep_st["slide_count"], 1)
        self.assertLess(ep_st["elapsed_s"], ep_no["elapsed_s"] - 0.8)
        self.assertGreater(ep_st["mean_speed_xy"], ep_no["mean_speed_xy"] + 80.0)
        self.assertGreater(ep_st["peak_speed_xy"], ep_no["peak_speed_xy"] + 100.0)

        # Full D-043 Stim demo_collector -> BC warmstart -> .npz handoff -> SubprocVecEnv GatedExperimentRunner
        ds = collect_scripted_demos(
            courses=("stim_combo_lane",),
            seeds_per_course=1,
            allow_tactical=True,
            use_stim=True,
        )
        self.assertEqual(ds.obs_dim, 49)
        self.assertEqual(ds.action_nvec, (3, 3, 5, 2, 2, 2, 4, 2))
        self.assertGreater(int(ds.actions[:, 7].sum()), 0)

        with tempfile.TemporaryDirectory() as tmp:
            pol = FactorizedMLPPolicy(ds.obs_dim, ds.action_nvec, hidden_sizes=(32, 32), seed=0)
            bc = BCUpdater(pol, BCConfig(learning_rate=5e-3, batch_size=32), seed=0)
            m0 = bc.train_epoch(ds.obs, ds.actions)
            m1 = bc.train_epoch(ds.obs, ds.actions)
            self.assertLess(m1["bc_loss"], m0["bc_loss"])

            ckpt = Path(tmp) / "stim_bc.npz"
            handoff = verify_bc_to_ppo_checkpoint_handoff(pol, ckpt, ds.obs[:8])
            self.assertTrue(handoff["verified"])

            signoff = TrainingSignoff(
                experiment_id="stim_d043_contract",
                approved_revision="rev-stim-d043",
                seed=0,
                baseline_label="scripted_stim_baseline",
                max_env_steps=64,
                max_wall_seconds=30.0,
                owner_approved=True,
                codex_approved=True,
            )
            spec = ExperimentSpec(
                experiment_id="stim_d043_contract",
                revision="rev-stim-d043",
                seed=0,
                num_envs=2,
                rollout_horizon=8,
                total_env_steps=32,
                eval_every_updates=1,
                allow_tactical=True,
                use_subproc=True,
                init_checkpoint=str(ckpt),
                hidden_sizes=(32, 32),
                ppo=PPOConfig(epochs=1, minibatch_size=8),
                stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
            )
            out = GatedExperimentRunner(spec, checkpoint_dir=Path(tmp) / "ckpts").run(
                _synthetic_gate_payload(revision="rev-stim-d043"), signoff
            )
            self.assertTrue(out["checkpoint_saved"])
            self.assertTrue(out["report"]["config_diff"]["allow_tactical"])
            self.assertEqual(out["report"]["key_metrics"]["parameter_count"], pol.parameter_count())


class TestTransferEvalD031(unittest.TestCase):
    def test_unseen_courses_and_forgetting_delta_calculation(self):
        for cname, seed in UNSEEN_BLIND_SUITE:
            bundle = make_unseen_course(cname, seed=seed)
            self.assertGreaterEqual(len(bundle.route.waypoints), 2)

        res1 = evaluate_transfer_and_forgetting(
            scripted_pilot_policy,
            label="scripted_baseline",
            is_scripted_baseline=True,
            seen_suite=(("flat_sprint", 0), ("slide_hurdle", 0)),
            unseen_suite=(("unseen_rooftop_zigzag", 0), ("unseen_gauntlet_four_point", 7)),
        )
        self.assertEqual(res1["seen"]["completion_rate"], 1.0)
        self.assertGreater(res1["unseen_blind"]["episodes_total"], 0)
        self.assertIsNone(res1["forgetting_vs_prior"])

        # Compare against a degraded prior summary to verify forgetting_vs_prior sign
        res2 = evaluate_transfer_and_forgetting(
            scripted_pilot_policy,
            label="scripted_baseline_recheck",
            is_scripted_baseline=True,
            seen_suite=(("flat_sprint", 0), ("slide_hurdle", 0)),
            unseen_suite=(("unseen_rooftop_zigzag", 0),),
            prior_seen_summary={"completion_rate": 0.5, "mean_speed_xy": 200.0, "mean_penalized_time_s": 5.0},
        )
        self.assertAlmostEqual(res2["forgetting_vs_prior"]["completion_rate_delta"], 0.5, places=4)
        self.assertGreater(res2["forgetting_vs_prior"]["mean_speed_xy_delta"], 0.0)

    def test_sensor_batch_ray_hook_matches_single_ray_fallback(self):
        from training.sensors import LocalGeometrySensor

        bundle = make_unseen_course("unseen_rooftop_zigzag", seed=0)
        env = PilotArenaEnv(bundle)
        env.reset(seed=0)
        geo = env.arena.geo
        sensor = LocalGeometrySensor()
        ref = sensor.read(env.arena, yaw_deg=17.5)

        calls = []

        def _fake_batch(origin, deltas, mode="off"):
            calls.append(len(deltas))
            return [geo.trace(origin, d, (0.0, 0.0, 0.0), mode) for d in deltas]

        geo.trace_rays_batch = _fake_batch
        try:
            got = sensor.read(env.arena, yaw_deg=17.5)
        finally:
            delattr(geo, "trace_rays_batch")

        self.assertEqual(calls, [len(sensor.angles_deg) + 2])
        np.testing.assert_allclose(got, ref, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
