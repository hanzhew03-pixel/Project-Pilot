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


if __name__ == "__main__":
    unittest.main()
