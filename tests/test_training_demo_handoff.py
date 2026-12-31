"""Unit tests for D-037/D-038 demo_collector, BC->PPO checkpoint handoff, and runner SubprocVecEnv/promotion."""
from pathlib import Path
import tempfile
import unittest
import numpy as np

from training.bc_core import BCConfig, BCUpdater
from training.demo_collector import (
    collect_scripted_demos,
    load_demo_npz,
    save_demo_npz,
    verify_bc_to_ppo_checkpoint_handoff,
)
from training.gate_guard import D016StopConditions, TrainingSignoff
from training.policy import FactorizedMLPPolicy
from training.ppo_core import PPOConfig
from training.runner import ExperimentSpec, GatedExperimentRunner
from tests.test_training_ppo_core import _synthetic_gate_payload


class TestDemoCollectorAndRunnerHandoff(unittest.TestCase):
    def test_collect_save_load_bc_warmstart_and_checkpoint_handoff(self):
        ds = collect_scripted_demos(
            courses=("flat_sprint", "slide_hurdle"),
            seeds_per_course=1,
            decision_ticks=3,
            enable_sensors=True,
        )
        self.assertEqual(len(ds.episodes), 2)
        self.assertTrue(all(ep["completed"] for ep in ds.episodes))
        self.assertGreater(ds.num_transitions, 40)

        with tempfile.TemporaryDirectory() as tmp:
            npz_path = Path(tmp) / "demos.npz"
            save_demo_npz(npz_path, ds)
            loaded = load_demo_npz(npz_path)
            np.testing.assert_array_equal(loaded.obs, ds.obs)
            np.testing.assert_array_equal(loaded.actions, ds.actions)
            self.assertEqual(loaded.episodes, ds.episodes)

            # Tiny offline BC warmstart contract check (strictly in temp dir)
            pol = FactorizedMLPPolicy(ds.obs_dim, ds.action_nvec, hidden_sizes=(32, 32), seed=0)
            bc = BCUpdater(pol, BCConfig(learning_rate=5e-3, batch_size=32), seed=0)
            m0 = bc.train_epoch(loaded.obs, loaded.actions)
            m1 = m0
            for _ in range(4):
                m1 = bc.train_epoch(loaded.obs, loaded.actions)
            self.assertLess(m1["bc_loss"], m0["bc_loss"])

            ckpt = Path(tmp) / "bc_warmstart.npz"
            handoff = verify_bc_to_ppo_checkpoint_handoff(pol, ckpt, loaded.obs[:8])
            self.assertTrue(handoff["verified"])
            self.assertLessEqual(handoff["max_logit_diff"], 1e-6)
            self.assertLessEqual(handoff["max_value_diff"], 1e-6)

            # Verify GatedExperimentRunner loads BC warmstart checkpoint cleanly and supports SubprocVecEnv!
            signoff = TrainingSignoff(
                experiment_id="bc_to_ppo_subproc_contract",
                approved_revision="rev-demo-test",
                seed=0,
                baseline_label="scripted_baseline",
                max_env_steps=64,
                max_wall_seconds=30.0,
                owner_approved=True,
                codex_approved=True,
            )
            spec = ExperimentSpec(
                experiment_id="bc_to_ppo_subproc_contract",
                revision="rev-demo-test",
                seed=0,
                num_envs=2,
                rollout_horizon=8,
                total_env_steps=16,
                eval_every_updates=1,
                use_subproc=True,
                init_checkpoint=str(ckpt),
                hidden_sizes=(32, 32),
                ppo=PPOConfig(epochs=1, minibatch_size=8),
                stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
            )
            runner = GatedExperimentRunner(spec, checkpoint_dir=Path(tmp) / "ckpts")
            out = runner.run(_synthetic_gate_payload(revision="rev-demo-test"), signoff)
            self.assertTrue(out["checkpoint_saved"])
            self.assertTrue(out["report"]["key_metrics"]["warmstarted_from_checkpoint"])
            self.assertTrue(out["report"]["key_metrics"]["use_subproc"])
            self.assertEqual(out["report"]["key_metrics"]["parameter_count"], pol.parameter_count())

    def test_runner_rebuilds_vec_env_on_live_curriculum_promotion(self):
        # Verify stage promotion in runner actually switches training environments to the next stage.
        from training import runner as runner_mod
        from training.curriculum import CurriculumStage

        easy_stages = (
            CurriculumStage(
                stage_id=0, name="stage_a", course_name="flat_sprint",
                train_seeds=(100, 101), eval_seeds=(0,),
                min_completion_rate=0.001, min_mean_speed_xy=0.0,
            ),
            CurriculumStage(
                stage_id=1, name="stage_b", course_name="slide_hurdle",
                train_seeds=(200, 201), eval_seeds=(10,),
                min_completion_rate=0.99, min_mean_speed_xy=999.0,
            ),
        )
        orig_default = runner_mod.DEFAULT_CURRICULUM
        orig_eval = runner_mod.evaluate_policy
        runner_mod.DEFAULT_CURRICULUM = easy_stages
        runner_mod.evaluate_policy = lambda *a, **kw: {
            "completion_rate": 1.0,
            "mean_speed_xy": 250.0,
            "inference_p95_ms": 0.2,
        }
        try:
            signoff = TrainingSignoff(
                experiment_id="promo_test",
                approved_revision="rev-promo",
                seed=0,
                baseline_label="scripted_baseline",
                max_env_steps=64,
                max_wall_seconds=30.0,
                owner_approved=True,
                codex_approved=True,
            )
            spec = ExperimentSpec(
                experiment_id="promo_test",
                revision="rev-promo",
                seed=0,
                num_envs=2,
                rollout_horizon=8,
                total_env_steps=32,
                eval_every_updates=1,
                hidden_sizes=(16, 16),
                ppo=PPOConfig(epochs=1, minibatch_size=8),
                stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
            )
            out = GatedExperimentRunner(spec).run(_synthetic_gate_payload(revision="rev-promo"), signoff)
            km = out["report"]["key_metrics"]
            self.assertEqual(km["stage_reached"], "stage_b")
            self.assertEqual(km["stage_promotions"], 1)
        finally:
            runner_mod.DEFAULT_CURRICULUM = orig_default
            runner_mod.evaluate_policy = orig_eval

    def test_act_batch_matches_single_act_log_prob_and_zero_prob_edges(self):
        pol = FactorizedMLPPolicy(16, (3, 4, 2), hidden_sizes=(24, 24), seed=7)
        rng = np.random.default_rng(123)
        obs = rng.normal(size=(12, 16)).astype(np.float32)

        # Deterministic batch == per-sample single act
        acts_b, lps_b, vals_b = pol.act_batch(obs, deterministic=True)
        for i in range(obs.shape[0]):
            a1, lp1, v1 = pol.act(obs[i], deterministic=True)
            np.testing.assert_array_equal(acts_b[i], a1)
            self.assertAlmostEqual(float(lps_b[i]), lp1, places=5)
            self.assertAlmostEqual(float(vals_b[i]), v1, places=5)

        # Stochastic batch log_probs & values match log_prob_and_value exactly
        acts_s, lps_s, vals_s = pol.act_batch(obs, rng=np.random.default_rng(9), deterministic=False)
        lp_ref, _, val_ref = pol.log_prob_and_value(obs, acts_s)
        np.testing.assert_allclose(lps_s, lp_ref, atol=1e-5)
        np.testing.assert_allclose(vals_s, val_ref, atol=1e-5)

        # Extreme logits (exact 0-probability categories at start/middle/end) never sampled
        pol_edge = FactorizedMLPPolicy(4, (3, 3, 2), hidden_sizes=(8,), seed=0)
        pol_edge.actor_w[:] = 0.0
        pol_edge.actor_b[:] = np.array([-1e4, 0.0, -1e4, 0.0, -1e4, 0.0, -1e4, 0.0], dtype=np.float32)
        obs_many = np.zeros((2000, 4), dtype=np.float32)
        acts_edge, _, _ = pol_edge.act_batch(obs_many, rng=np.random.default_rng(42), deterministic=False)
        self.assertTrue(np.all(acts_edge[:, 0] == 1))
        self.assertTrue(np.all(acts_edge[:, 1] != 1))
        p_head1_0 = float(np.mean(acts_edge[:, 1] == 0))
        self.assertGreater(p_head1_0, 0.44)
        self.assertLess(p_head1_0, 0.56)
        self.assertTrue(np.all(acts_edge[:, 2] == 1))

    def test_config_path_forwarded_across_eval_transfer_and_runner(self):
        import json
        from training.env import MOTION_CONFIG as CONFIG
        from training.baselines import scripted_pilot_policy
        from training.eval_harness import evaluate_policy
        from training.transfer_eval import evaluate_transfer_and_forgetting

        with tempfile.TemporaryDirectory() as tmp:
            base_cfg = json.loads(Path(CONFIG).read_text(encoding="utf-8"))
            base_cfg["sprint"] = 215.0
            custom_cfg = Path(tmp) / "custom_sprint_215.json"
            custom_cfg.write_text(json.dumps(base_cfg), encoding="utf-8")

            res_default = evaluate_policy(
                scripted_pilot_policy,
                label="default_cfg",
                is_scripted_baseline=True,
                suite=(("flat_sprint", 0),),
            )
            res_custom = evaluate_policy(
                scripted_pilot_policy,
                label="custom_cfg",
                is_scripted_baseline=True,
                suite=(("flat_sprint", 0),),
                config_path=custom_cfg,
            )
            self.assertLess(res_custom["mean_speed_xy"], res_default["mean_speed_xy"] - 20.0)

            tr_default = evaluate_transfer_and_forgetting(
                scripted_pilot_policy,
                label="tr_default",
                is_scripted_baseline=True,
                seen_suite=(("flat_sprint", 0),),
                unseen_suite=(("unseen_rooftop_zigzag", 0),),
            )
            tr_custom = evaluate_transfer_and_forgetting(
                scripted_pilot_policy,
                label="tr_custom",
                is_scripted_baseline=True,
                seen_suite=(("flat_sprint", 0),),
                unseen_suite=(("unseen_rooftop_zigzag", 0),),
                config_path=custom_cfg,
            )
            self.assertLess(tr_custom["seen"]["mean_speed_xy"], tr_default["seen"]["mean_speed_xy"] - 20.0)

            # Runner forwards config_path to eval and sanitizes path to basename in report
            seen_eval_paths = []
            from training import runner as runner_mod
            orig_eval = runner_mod.evaluate_policy

            def _spy_eval(*a, **kw):
                seen_eval_paths.append(kw.get("config_path"))
                return orig_eval(*a, **kw)

            runner_mod.evaluate_policy = _spy_eval
            try:
                signoff = TrainingSignoff(
                    experiment_id="cfg_parity_test",
                    approved_revision="rev-cfg",
                    seed=0,
                    baseline_label="scripted_baseline",
                    max_env_steps=64,
                    max_wall_seconds=30.0,
                    owner_approved=True,
                    codex_approved=True,
                )
                spec = ExperimentSpec(
                    experiment_id="cfg_parity_test",
                    revision="rev-cfg",
                    seed=0,
                    num_envs=2,
                    rollout_horizon=8,
                    total_env_steps=32,
                    eval_every_updates=1,
                    config_path=str(custom_cfg),
                    hidden_sizes=(16, 16),
                    ppo=PPOConfig(epochs=1, minibatch_size=8),
                    stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
                )
                out = GatedExperimentRunner(spec).run(_synthetic_gate_payload(revision="rev-cfg"), signoff)
                self.assertEqual(seen_eval_paths, [str(custom_cfg)])
                self.assertEqual(out["report"]["config_diff"]["config_name"], "custom_sprint_215.json")
                self.assertNotIn(str(tmp), json.dumps(out["report"]))
            finally:
                runner_mod.evaluate_policy = orig_eval

    def test_all_6_seen_and_3_unseen_courses_complete_including_double_wall_chain(self):
        from training.baselines import scripted_pilot_policy
        from training.env import PilotArenaEnv
        from training.routes import make_course
        from training.transfer_eval import UNSEEN_BLIND_SUITE, make_unseen_course

        for cname in ("flat_sprint", "slide_hurdle", "wall_corridor", "double_wall", "mixed_five_point", "stim_combo_lane"):
            env = PilotArenaEnv(make_course(cname, seed=0), decision_ticks=3, enable_sensors=True)
            obs, _ = env.reset(seed=0)
            while True:
                obs, _, term, trunc, info = env.step(scripted_pilot_policy(obs))
                if term or trunc:
                    m = info["metrics"]
                    self.assertTrue(m.completed, f"seen course {cname} failed: {m}")
                    if cname == "double_wall":
                        self.assertGreaterEqual(m.wallrun_count, 2)
                    break

        for cname, seed in UNSEEN_BLIND_SUITE:
            env = PilotArenaEnv(make_unseen_course(cname, seed=seed), decision_ticks=3, enable_sensors=True)
            obs, _ = env.reset(seed=seed)
            while True:
                obs, _, term, trunc, info = env.step(scripted_pilot_policy(obs))
                if term or trunc:
                    m = info["metrics"]
                    self.assertTrue(m.completed, f"unseen course {cname} failed: {m}")
                    break

    def test_runner_preserves_best_checkpoint_on_regression_and_eval_diagnostics(self):
        from training import runner as runner_mod
        from training.baselines import scripted_pilot_policy
        from training.eval_harness import evaluate_policy

        # 1. Verify opt-in D-024/D-026 movement diagnostics in eval_harness
        ev = evaluate_policy(
            scripted_pilot_policy,
            label="scripted_diag",
            is_scripted_baseline=True,
            suite=(("slide_hurdle", 0),),
            include_movement_diagnostics=True,
        )
        diag = ev["episodes"][0]["movement_diagnostics"]
        self.assertGreater(diag["best_1s_mean_speed_xy"], 240.0)
        self.assertIn("event_retention", diag)

        # 2. Verify runner saves best.npz at peak eval and preserves it intact even after subsequent regression stop!
        eval_seq = [
            {"completion_rate": 0.9, "mean_penalized_time_s": 4.5, "mean_speed_xy": 260.0, "inference_p95_ms": 0.2},
            {"completion_rate": 0.2, "mean_penalized_time_s": 11.0, "mean_speed_xy": 150.0, "inference_p95_ms": 0.2},
            {"completion_rate": 0.1, "mean_penalized_time_s": 11.5, "mean_speed_xy": 140.0, "inference_p95_ms": 0.2},
        ]
        call_i = [0]
        orig_eval = runner_mod.evaluate_policy

        def _fake_eval(*a, **kw):
            res = eval_seq[min(call_i[0], len(eval_seq) - 1)]
            call_i[0] += 1
            return res

        runner_mod.evaluate_policy = _fake_eval
        try:
            with tempfile.TemporaryDirectory() as tmp:
                signoff = TrainingSignoff(
                    experiment_id="best_ckpt_test",
                    approved_revision="rev-best",
                    seed=0,
                    baseline_label="scripted_baseline",
                    max_env_steps=128,
                    max_wall_seconds=30.0,
                    owner_approved=True,
                    codex_approved=True,
                )
                spec = ExperimentSpec(
                    experiment_id="best_ckpt_test",
                    revision="rev-best",
                    seed=0,
                    num_envs=2,
                    rollout_horizon=8,
                    total_env_steps=64,
                    eval_every_updates=1,
                    hidden_sizes=(16, 16),
                    ppo=PPOConfig(epochs=1, minibatch_size=8, value_clip_eps=0.2, lr_end_scale=0.25),
                    stop_conditions=D016StopConditions(
                        max_env_steps=128, max_wall_seconds=30.0,
                        max_regression_windows=2, completion_drop_tolerance=0.15,
                    ),
                )
                ckpt_dir = Path(tmp) / "ckpts"
                out = GatedExperimentRunner(spec, checkpoint_dir=ckpt_dir).run(
                    _synthetic_gate_payload(revision="rev-best"), signoff
                )
                self.assertTrue(out["best_checkpoint_saved"])
                self.assertEqual(out["report"]["key_metrics"]["stop_reason"], "performance_regression")
                self.assertEqual(out["report"]["key_metrics"]["best_eval"]["completion_rate"], 0.9)
                self.assertEqual(out["report"]["key_metrics"]["best_eval"]["update"], 1)
                self.assertTrue((ckpt_dir / "best_ckpt_test_best.npz").exists())
                self.assertTrue((ckpt_dir / "best_ckpt_test_latest.npz").exists())
                # Verify LR annealed below initial learning_rate
                self.assertLess(out["report"]["key_metrics"]["last_update"]["learning_rate"], spec.ppo.learning_rate)
        finally:
            runner_mod.evaluate_policy = orig_eval


if __name__ == "__main__":
    unittest.main()
