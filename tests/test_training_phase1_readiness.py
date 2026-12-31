"""Unit tests for Phase 1 -> Phase 2 tactical weight transfer, blind promotion guard, and Angel City curriculum."""
from pathlib import Path
import tempfile
import unittest
import numpy as np

from training.baselines import scripted_pilot_policy
from training.curriculum import (
    CurriculumScheduler,
    CurriculumStage,
    DEFAULT_CURRICULUM,
    build_angel_city_curriculum,
)
from training.eval_harness import evaluate_policy
from training.gate_guard import D016StopConditions, TrainingGateError, TrainingSignoff
from training.policy import FactorizedMLPPolicy
from training.ppo_core import PPOConfig
from training.routes import _build_synthetic_geometry
from training.runner import ExperimentSpec, GatedExperimentRunner
from training.transfer_eval import make_unseen_course
from tests.test_training_ppo_core import _synthetic_gate_payload


class TestPhase1ToPhase2TacticalUpgrade(unittest.TestCase):
    def test_exact_logits_value_parity_and_fail_closed_validation(self):
        rng = np.random.default_rng(123)
        p1_nvec = (3, 3, 5, 2, 2, 2, 4)
        p2_nvec = (*p1_nvec, 2)

        for obs_dim_p1 in (47, 26):  # with 21 sensors and without sensors
            pol1 = FactorizedMLPPolicy(obs_dim_p1, p1_nvec, hidden_sizes=(32, 32), seed=7)
            w0_before = pol1.weights[0].copy()

            with tempfile.TemporaryDirectory() as tmp:
                ckpt = Path(tmp) / f"phase1_{obs_dim_p1}.npz"
                pol1.save_npz(ckpt)

                # Fail closed by default (allow_tactical_upgrade=False)
                with self.assertRaises(ValueError):
                    FactorizedMLPPolicy.load_npz(
                        ckpt,
                        target_obs_dim=obs_dim_p1 + 2,
                        target_action_nvec=p2_nvec,
                        allow_tactical_upgrade=False,
                    )

                # Fail closed on unexpected shape even with allow_tactical_upgrade=True
                with self.assertRaises(ValueError):
                    FactorizedMLPPolicy.load_npz(
                        ckpt,
                        target_obs_dim=obs_dim_p1 + 3,
                        target_action_nvec=p2_nvec,
                        allow_tactical_upgrade=True,
                    )

                # Opt-in exact Phase 1 -> Phase 2 upgrade
                pol2 = FactorizedMLPPolicy.load_npz(
                    ckpt,
                    target_obs_dim=obs_dim_p1 + 2,
                    target_action_nvec=p2_nvec,
                    allow_tactical_upgrade=True,
                )

            # Original policy untouched
            np.testing.assert_array_equal(pol1.weights[0], w0_before)
            self.assertEqual(pol2.obs_dim, obs_dim_p1 + 2)
            self.assertEqual(pol2.action_nvec, p2_nvec)

            # Verify bit-for-bit parity across arbitrary non-zero tactical inputs
            obs_p1 = rng.normal(size=(16, obs_dim_p1)).astype(np.float32)
            tac_vals = rng.uniform(-3.0, 3.0, size=(16, 2)).astype(np.float32)
            obs_p2 = np.concatenate([obs_p1[:, :26], tac_vals, obs_p1[:, 26:]], axis=1)

            logits1, vals1 = pol1.forward(obs_p1)
            logits2, vals2 = pol2.forward(obs_p2)
            np.testing.assert_allclose(logits2[:, :pol1.total_logits], logits1, atol=1e-6, rtol=0.0)
            np.testing.assert_allclose(vals2, vals1, atol=1e-6, rtol=0.0)

            # New 8th tactical head has conservative [0.0, -4.0] logits -> deterministic action 0
            expected_tac = np.broadcast_to(np.array([0.0, -4.0], dtype=np.float32), (16, 2))
            np.testing.assert_allclose(logits2[:, pol1.total_logits:], expected_tac, atol=1e-6, rtol=0.0)

            a1, _, v1 = pol1.act(obs_p1[0], deterministic=True)
            a2, _, v2 = pol2.act(obs_p2[0], deterministic=True)
            np.testing.assert_array_equal(a2[:7], a1)
            self.assertEqual(int(a2[7]), 0)
            self.assertAlmostEqual(v1, v2, places=6)

    def test_runner_opt_in_phase1_to_phase2_upgrade_and_default_rejection(self):
        p1_pol = FactorizedMLPPolicy(47, (3, 3, 5, 2, 2, 2, 4), hidden_sizes=(32, 32), seed=3)
        with tempfile.TemporaryDirectory() as tmp:
            ckpt = Path(tmp) / "phase1_base.npz"
            p1_pol.save_npz(ckpt)

            signoff = TrainingSignoff(
                experiment_id="phase2_upgrade_check",
                approved_revision="rev-p2-upg",
                seed=0,
                baseline_label="scripted_baseline",
                max_env_steps=64,
                max_wall_seconds=30.0,
                owner_approved=True,
                codex_approved=True,
            )
            base_kwargs = dict(
                experiment_id="phase2_upgrade_check",
                revision="rev-p2-upg",
                seed=0,
                num_envs=2,
                rollout_horizon=8,
                total_env_steps=16,
                eval_every_updates=1,
                allow_tactical=True,
                init_checkpoint=str(ckpt),
                hidden_sizes=(32, 32),
                ppo=PPOConfig(epochs=1, minibatch_size=8),
                stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
            )

            # Default allow_tactical_upgrade=False must fail closed
            with self.assertRaises(TrainingGateError):
                GatedExperimentRunner(ExperimentSpec(**base_kwargs)).run(
                    _synthetic_gate_payload(revision="rev-p2-upg"), signoff
                )

            # Opt-in allow_tactical_upgrade=True upgrades seamlessly and saves 49-dim / 8-head latest checkpoint
            spec_ok = ExperimentSpec(allow_tactical_upgrade=True, **base_kwargs)
            ckpt_dir = Path(tmp) / "ckpts"
            out = GatedExperimentRunner(spec_ok, checkpoint_dir=ckpt_dir).run(
                _synthetic_gate_payload(revision="rev-p2-upg"), signoff
            )
            self.assertTrue(out["checkpoint_saved"])
            self.assertTrue(out["report"]["key_metrics"]["tactical_upgraded_from_phase1"])
            saved = FactorizedMLPPolicy.load_npz(ckpt_dir / "phase2_upgrade_check_latest.npz")
            self.assertEqual(saved.obs_dim, 49)
            self.assertEqual(saved.action_nvec, (3, 3, 5, 2, 2, 2, 4, 2))


class TestBlindPromotionGuardAndAngelCityCurriculum(unittest.TestCase):
    def test_blind_eval_leakage_rejected_and_promotion_fail_closed(self):
        # Leakage between blind_eval_seeds and train/eval seeds must fail closed
        with self.assertRaises(ValueError):
            CurriculumStage(
                stage_id=0,
                name="bad_leak",
                course_name="flat_sprint",
                train_seeds=(1, 2),
                eval_seeds=(10, 11),
                blind_eval_seeds=(11, 20),
            )

        sched = CurriculumScheduler(DEFAULT_CURRICULUM, seed=0, require_blind_min_completion=0.75)
        # Missing blind_completion_rate -> fail closed even if seen metrics are perfect
        self.assertFalse(sched.maybe_promote(completion_rate=1.0, mean_speed_xy=300.0))
        self.assertEqual(sched.current_index, 0)
        # Non-finite NaN/inf rates must NEVER bypass gate (fail closed!)
        self.assertFalse(sched.maybe_promote(completion_rate=1.0, mean_speed_xy=300.0, blind_completion_rate=float("nan")))
        self.assertFalse(sched.maybe_promote(completion_rate=float("nan"), mean_speed_xy=300.0, blind_completion_rate=1.0))
        self.assertFalse(sched.maybe_promote(completion_rate=1.0, mean_speed_xy=float("inf"), blind_completion_rate=1.0))
        self.assertEqual(sched.current_index, 0)
        # Below threshold -> blocked
        self.assertFalse(sched.maybe_promote(completion_rate=1.0, mean_speed_xy=300.0, blind_completion_rate=0.50))
        self.assertEqual(sched.current_index, 0)
        # Meets both seen and blind thresholds -> promotes
        self.assertTrue(sched.maybe_promote(completion_rate=1.0, mean_speed_xy=300.0, blind_completion_rate=0.80))
        self.assertEqual(sched.current_index, 1)

    def test_runner_blind_eval_suite_integration_and_leakage_rejection(self):
        blind_bundle = make_unseen_course("unseen_rooftop_zigzag", seed=0)
        signoff = TrainingSignoff(
            experiment_id="blind_guard_runner",
            approved_revision="rev-blind-guard",
            seed=0,
            baseline_label="scripted_baseline",
            max_env_steps=64,
            max_wall_seconds=30.0,
            owner_approved=True,
            codex_approved=True,
        )
        # Leaking a curriculum train/eval (course, seed) into blind_eval_suite must fail closed
        leaked_spec = ExperimentSpec(
            experiment_id="blind_guard_runner",
            revision="rev-blind-guard",
            seed=0,
            num_envs=2,
            rollout_horizon=8,
            total_env_steps=32,
            eval_every_updates=1,
            blind_eval_suite=(("flat_sprint", 100),),
            min_blind_completion_rate=0.90,
            hidden_sizes=(32, 32),
            ppo=PPOConfig(epochs=1, minibatch_size=8),
            stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
        )
        with self.assertRaises(TrainingGateError):
            GatedExperimentRunner(leaked_spec).run(_synthetic_gate_payload(revision="rev-blind-guard"), signoff)

        spec = ExperimentSpec(
            experiment_id="blind_guard_runner",
            revision="rev-blind-guard",
            seed=0,
            num_envs=2,
            rollout_horizon=8,
            total_env_steps=32,
            eval_every_updates=1,
            blind_eval_suite=((blind_bundle, 0),),
            min_blind_completion_rate=0.90,
            hidden_sizes=(32, 32),
            ppo=PPOConfig(epochs=1, minibatch_size=8),
            stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
        )
        out = GatedExperimentRunner(spec).run(_synthetic_gate_payload(revision="rev-blind-guard"), signoff)
        self.assertIsNotNone(out["report"]["key_metrics"]["last_blind_eval_completion_rate"])
        self.assertEqual(out["report"]["key_metrics"]["stage_promotions"], 0)

    def test_angel_city_curriculum_plan_and_eval_harness_bundle_support(self):
        # Pure-offline large floor geometry mimicking unpacked Angel City Geometry contract
        geo = _build_synthetic_geometry([([-1500, -1500, -32], [1500, 1500, 0])])
        geo.spawns = [
            {"origin_hu": [-1420.0, -1400.0, 0.0]},
            {"origin_hu": [-1380.0, 1380.0, 0.0]},
            {"origin_hu": [-1100.0, 1320.0, 0.0]},
            {"origin_hu": [1420.0, 1400.0, 0.0]},
            {"origin_hu": [1380.0, -1380.0, 0.0]},
            {"origin_hu": [1100.0, -1300.0, 0.0]},
            {"origin_hu": [0.0, 0.0, 0.0]},
        ]

        # DEFAULT_CURRICULUM remains untouched
        self.assertEqual(len(DEFAULT_CURRICULUM), 5)

        # Overlapping blind seed must raise ValueError
        with self.assertRaises(ValueError):
            build_angel_city_curriculum(
                geo,
                count=4,
                train_seeds=(1000, 1001),
                eval_seeds=(9000,),
                blind_eval_seeds=(9000,),
            )

        plan = build_angel_city_curriculum(
            geo,
            count=4,
            train_seeds=(1000, 1001),
            eval_seeds=(9000,),
            blind_eval_seeds=(9500,),
            min_sep=220.0,
            time_limit=30.0,
        )
        self.assertEqual(len(plan.stages), 6)
        self.assertEqual(plan.stages[-1].name, "angel_city_nav")
        self.assertEqual(plan.stages[-1].blind_eval_seeds, (9500,))
        self.assertEqual(len(plan.train_bundles), 2)
        self.assertEqual(len(plan.eval_suite), 1)
        self.assertEqual(len(plan.blind_eval_suite), 1)

        # evaluate_policy directly accepts CourseBundle items from AngelCityCurriculumPlan
        ev = evaluate_policy(
            scripted_pilot_policy,
            label="scripted_angel_city_blind",
            is_scripted_baseline=True,
            suite=plan.blind_eval_suite,
        )
        self.assertEqual(ev["episodes_total"], 1)
        self.assertGreaterEqual(ev["completion_rate"], 0.0)

        # GatedExperimentRunner consumes standalone AngelCityCurriculumPlan end-to-end (train + eval + blind)
        ac_only_plan = build_angel_city_curriculum(
            geo,
            count=4,
            train_seeds=(1000, 1001),
            eval_seeds=(9000,),
            blind_eval_seeds=(9500,),
            min_sep=220.0,
            time_limit=10.0,
            include_synthetic_stages=False,
        )
        signoff = TrainingSignoff(
            experiment_id="angel_city_plan_runner",
            approved_revision="rev-ac-plan",
            seed=0,
            baseline_label="scripted_baseline",
            max_env_steps=64,
            max_wall_seconds=30.0,
            owner_approved=True,
            codex_approved=True,
        )
        spec = ExperimentSpec(
            experiment_id="angel_city_plan_runner",
            revision="rev-ac-plan",
            seed=0,
            num_envs=2,
            rollout_horizon=8,
            total_env_steps=32,
            eval_every_updates=1,
            hidden_sizes=(32, 32),
            ppo=PPOConfig(epochs=1, minibatch_size=8),
            stop_conditions=D016StopConditions(max_env_steps=64, max_wall_seconds=30.0),
        )
        out = GatedExperimentRunner(spec, curriculum_plan=ac_only_plan).run(
            _synthetic_gate_payload(revision="rev-ac-plan"), signoff
        )
        self.assertEqual(out["report"]["key_metrics"]["stage_reached"], "angel_city_nav")
        self.assertIsNotNone(out["report"]["key_metrics"]["last_blind_eval_completion_rate"])


if __name__ == "__main__":
    unittest.main()
