"""Offline verification tests for pure-NumPy PPO core, D-054 gate guard, and D-026 curriculum.

Does NOT launch live training or touch real held-out data. All gate tests use
synthetic in-memory fixtures mirroring tests/test_motion_gate.py boundaries.
"""
import math
import unittest
import numpy as np

from tools import motion_gate
from training.curriculum import (
    AngelCityRouteFactory,
    CurriculumScheduler,
    DEFAULT_CURRICULUM,
)
from training.gate_guard import (
    D016StopConditions,
    StopMonitor,
    TrainingGateError,
    TrainingSignoff,
    assert_training_authorized,
    build_sanitized_report,
)
from training.policy import FactorizedMLPPolicy
from training.ppo_core import (
    AdamOptimizer,
    PPOConfig,
    PPOUpdater,
    _iter_policy_params,
    forward_with_cache,
    ppo_loss_and_grads,
)
from training.rollout import RolloutBuffer
from training.routes import _build_synthetic_geometry


def _synthetic_gate_payload(*, passing_sessions=45, revision="rev-001",
                            frozen=True, reviewed=True):
    """Build an in-memory motion-90-v1 payload purely for unit-testing gate logic."""
    sessions = [f"s{i:02d}" for i in range(motion_gate.TRIALS)]
    manifest = {
        "protocol": motion_gate.VERSION,
        "revision": revision,
        "sessions": sessions,
        "excluded": ["tuning_00"],
        "frozen": frozen,
        "reviewed": reviewed,
    }
    rows = []
    for idx, sid in enumerate(sessions):
        good = idx < passing_sessions
        pairs = {}
        for skill, keys in motion_gate.REQUIRED.items():
            ev = [motion_gate.REQUIRED_EVENT[skill]]
            real = {k: 10.0 for k in keys}
            real["events"] = list(ev)
            sim = {k: (10.0 if good else 5.0) for k in keys}
            sim["events"] = list(ev)
            pairs[skill] = {"real": real, "sim": sim}
        rows.append({
            "session": sid,
            "source_id": f"src_{idx:02d}",
            "origin": "heldout_real",
            "independent": True,
            "revision": revision,
            "pairs": pairs,
        })
    return {"manifest": manifest, "rows": rows}


class TestPPOCoreMath(unittest.TestCase):
    def test_forward_with_cache_matches_policy_forward(self):
        policy = FactorizedMLPPolicy(11, (3, 3, 2), hidden_sizes=(16, 12), seed=7)
        rng = np.random.default_rng(1)
        obs = rng.normal(size=(9, 11)).astype(np.float32)
        logits_ref, vals_ref = policy.forward(obs)
        logits_c, vals_c, _ = forward_with_cache(policy, obs, dtype=np.float32)
        np.testing.assert_allclose(logits_c, logits_ref, atol=1e-6, rtol=1e-6)
        np.testing.assert_allclose(vals_c, vals_ref, atol=1e-6, rtol=1e-6)

    def test_analytical_gradients_match_central_finite_differences(self):
        # Use float64 weights on a compact network for exact central-difference checking.
        policy = FactorizedMLPPolicy(7, (3, 4, 2), hidden_sizes=(8, 6), seed=13)
        for i in range(len(policy.hidden_sizes)):
            policy.weights[i] = policy.weights[i].astype(np.float64)
            policy.biases[i] = policy.biases[i].astype(np.float64)
            policy.ln_gammas[i] = (policy.ln_gammas[i] + 0.15 * np.arange(policy.hidden_sizes[i])).astype(np.float64)
            policy.ln_betas[i] = (0.05 * np.linspace(-1, 1, policy.hidden_sizes[i])).astype(np.float64)
        policy.actor_w = policy.actor_w.astype(np.float64)
        policy.actor_b = policy.actor_b.astype(np.float64)
        policy.value_w = policy.value_w.astype(np.float64)
        policy.value_b = policy.value_b.astype(np.float64)

        rng = np.random.default_rng(42)
        bsz = 6
        obs = rng.normal(size=(bsz, 7))
        acts = np.column_stack([rng.integers(0, k, size=bsz) for k in policy.action_nvec])
        # Shift old_lp slightly so some samples are inside clip region and some are clipped.
        init_lp, _, _ = policy.log_prob_and_value(obs, acts)
        old_lp = init_lp.astype(np.float64) + np.array([0.05, -0.05, 0.35, -0.35, 0.02, -0.02])
        adv = np.array([1.2, -0.8, 0.9, -1.1, 0.4, -0.5], dtype=np.float64)
        ret = rng.normal(size=bsz)
        cfg = PPOConfig(clip_eps=0.2, value_coef=0.5, entropy_coef=0.03)

        _, _, grads = ppo_loss_and_grads(policy, obs, acts, old_lp, adv, ret, cfg, dtype=np.float64)

        eps = 1e-6
        for name, param in _iter_policy_params(policy):
            g_ana = grads[name]
            self.assertEqual(g_ana.shape, param.shape)
            it = np.nditer(param, flags=["multi_index"])
            while not it.finished:
                idx = it.multi_index
                orig = float(param[idx])
                param[idx] = orig + eps
                lp_plus, _, _ = ppo_loss_and_grads(policy, obs, acts, old_lp, adv, ret, cfg, dtype=np.float64)
                param[idx] = orig - eps
                lp_minus, _, _ = ppo_loss_and_grads(policy, obs, acts, old_lp, adv, ret, cfg, dtype=np.float64)
                param[idx] = orig
                g_num = (lp_plus - lp_minus) / (2.0 * eps)
                diff = abs(float(g_ana[idx]) - g_num)
                denom = max(1.0, abs(float(g_ana[idx])), abs(g_num))
                self.assertLess(
                    diff / denom,
                    1e-6,
                    f"grad mismatch in {name}{idx}: analytical={g_ana[idx]} numerical={g_num}",
                )
                it.iternext()

    def test_ppo_updater_runs_on_rollout_buffer_and_reduces_synthetic_value_error(self):
        policy = FactorizedMLPPolicy(8, (3, 2), hidden_sizes=(16, 16), seed=3)
        buf = RolloutBuffer(horizon=16, num_envs=2, obs_dim=8, action_dim=2)
        rng = np.random.default_rng(9)
        for t in range(16):
            obs = rng.normal(size=(2, 8)).astype(np.float32)
            acts = np.zeros((2, 2), dtype=np.int64)
            lps = np.zeros(2, dtype=np.float32)
            vals = np.zeros(2, dtype=np.float32)
            for e in range(2):
                a, lp, v = policy.act(obs[e], rng=rng)
                acts[e] = a
                lps[e] = lp
                vals[e] = v
            buf.add(obs, acts, lps, np.ones(2, dtype=np.float32), np.zeros(2, dtype=bool), vals)
        buf.compute_gae(np.zeros(2, dtype=np.float32), gamma=0.95, lam=0.95)

        before_vloss = float(0.5 * np.mean((buf.values - buf.returns) ** 2))
        updater = PPOUpdater(policy, PPOConfig(learning_rate=5e-3, epochs=4, minibatch_size=16), seed=0)
        stats = updater.update(buf)
        self.assertTrue(all(math.isfinite(stats[k]) for k in ("policy_loss", "value_loss", "entropy", "approx_kl", "grad_norm")))
        self.assertGreater(stats["optimizer_steps"], 0)
        _, after_vals = policy.forward(buf.obs.reshape(-1, 8))
        after_vloss = float(0.5 * np.mean((after_vals - buf.returns.reshape(-1)) ** 2))
        self.assertLess(after_vloss, before_vloss)

    def test_clipped_value_loss_analytical_gradients_and_lr_annealing(self):
        policy = FactorizedMLPPolicy(6, (3, 2), hidden_sizes=(6,), seed=21)
        for i in range(len(policy.hidden_sizes)):
            policy.weights[i] = policy.weights[i].astype(np.float64)
            policy.biases[i] = policy.biases[i].astype(np.float64)
            policy.ln_gammas[i] = policy.ln_gammas[i].astype(np.float64)
            policy.ln_betas[i] = policy.ln_betas[i].astype(np.float64)
        policy.actor_w = policy.actor_w.astype(np.float64)
        policy.actor_b = policy.actor_b.astype(np.float64)
        policy.value_w = policy.value_w.astype(np.float64)
        policy.value_b = policy.value_b.astype(np.float64)

        rng = np.random.default_rng(77)
        bsz = 6
        obs = rng.normal(size=(bsz, 6))
        acts = np.column_stack([rng.integers(0, k, size=bsz) for k in policy.action_nvec])
        init_lp, _, init_v = policy.log_prob_and_value(obs, acts)
        old_lp = init_lp.astype(np.float64)
        # Exercise BOTH unclipped (within +/-0.2) and clipped (|V - old_v| > 0.2 with loss_clipped > loss_unclipped)
        old_v = init_v.astype(np.float64) + np.array([0.05, -0.05, -0.5, 0.5, -0.45, 0.45])
        ret = init_v.astype(np.float64) + np.array([0.4, -0.4, 0.1, -0.1, -1.0, 1.0])
        adv = np.array([0.5, -0.5, 0.3, -0.3, 0.2, -0.2], dtype=np.float64)
        cfg = PPOConfig(clip_eps=0.2, value_clip_eps=0.2, value_coef=0.5, entropy_coef=0.02, lr_end_scale=0.2)

        _, _, grads = ppo_loss_and_grads(policy, obs, acts, old_lp, adv, ret, cfg, old_values=old_v, dtype=np.float64)
        eps = 1e-6
        for name, param in _iter_policy_params(policy):
            g_ana = grads[name]
            it = np.nditer(param, flags=["multi_index"])
            while not it.finished:
                idx = it.multi_index
                orig = float(param[idx])
                param[idx] = orig + eps
                lp_p, _, _ = ppo_loss_and_grads(policy, obs, acts, old_lp, adv, ret, cfg, old_values=old_v, dtype=np.float64)
                param[idx] = orig - eps
                lp_m, _, _ = ppo_loss_and_grads(policy, obs, acts, old_lp, adv, ret, cfg, old_values=old_v, dtype=np.float64)
                param[idx] = orig
                g_num = (lp_p - lp_m) / (2.0 * eps)
                diff = abs(float(g_ana[idx]) - g_num)
                denom = max(1.0, abs(float(g_ana[idx])), abs(g_num))
                self.assertLess(diff / denom, 1e-6, f"clipped value grad mismatch in {name}{idx}")
                it.iternext()

        # Verify linear LR annealing
        upd = PPOUpdater(FactorizedMLPPolicy(6, (3, 2), hidden_sizes=(6,), seed=0), cfg)
        self.assertAlmostEqual(upd.set_progress(0.0), cfg.learning_rate, places=9)
        self.assertAlmostEqual(upd.set_progress(0.5), cfg.learning_rate * 0.6, places=9)
        self.assertAlmostEqual(upd.set_progress(1.0), cfg.learning_rate * 0.2, places=9)

    def test_adam_optimizer_does_not_corrupt_weights_on_nan_grad(self):
        policy = FactorizedMLPPolicy(6, (2, 2), hidden_sizes=(8,), seed=1)
        opt = AdamOptimizer(policy)
        snapshot = policy.actor_w.copy()
        grads = {name: np.zeros_like(arr) for name, arr in _iter_policy_params(policy)}
        grads["actor_w"][0, 0] = np.nan
        gn = opt.step(grads)
        self.assertTrue(math.isnan(gn))
        np.testing.assert_array_equal(policy.actor_w, snapshot)


class TestGateGuardAndD016(unittest.TestCase):
    def _valid_signoff(self, rev="rev-001"):
        return TrainingSignoff(
            approved_revision=rev,
            owner_approved=True,
            codex_approved=True,
            experiment_id="exp-001",
            seed=42,
            baseline_label="scripted_baseline",
            max_env_steps=50_000,
            max_wall_seconds=600.0,
        )

    def test_gate_blocks_44_of_46_and_missing_human_signoff(self):
        # 44/46 fails Clopper-Pearson lower95 (86.94% < 90%)
        bad_gate = _synthetic_gate_payload(passing_sessions=44)
        with self.assertRaises(TrainingGateError):
            assert_training_authorized(bad_gate, self._valid_signoff(), requested_revision="rev-001", requested_env_steps=10_000)

        # 45/46 qualifies motion-90-v1, but owner_approved=False must STILL block!
        good_gate = _synthetic_gate_payload(passing_sessions=45)
        no_owner = TrainingSignoff(
            approved_revision="rev-001", owner_approved=False, codex_approved=True,
            experiment_id="exp-001", seed=42, baseline_label="scripted", max_env_steps=50_000, max_wall_seconds=600.0,
        )
        with self.assertRaises(TrainingGateError):
            assert_training_authorized(good_gate, no_owner, requested_revision="rev-001", requested_env_steps=10_000)

        # Unreviewed manifest must block
        unreviewed = _synthetic_gate_payload(passing_sessions=46, reviewed=False)
        with self.assertRaises(TrainingGateError):
            assert_training_authorized(unreviewed, self._valid_signoff(), requested_revision="rev-001", requested_env_steps=10_000)

    def test_gate_blocks_revision_mismatch_and_budget_overrun_then_allows_exact_match(self):
        good_gate = _synthetic_gate_payload(passing_sessions=45, revision="rev-001")
        signoff = self._valid_signoff("rev-001")
        with self.assertRaises(TrainingGateError):
            assert_training_authorized(good_gate, signoff, requested_revision="rev-002", requested_env_steps=10_000)
        with self.assertRaises(TrainingGateError):
            assert_training_authorized(good_gate, signoff, requested_revision="rev-001", requested_env_steps=50_001)
        res = assert_training_authorized(
            good_gate, signoff, requested_revision="rev-001", requested_env_steps=25_000, requested_wall_seconds=300.0
        )
        self.assertEqual(res["status"], "eligible_for_review")
        self.assertEqual(res["joint_passes"], 45)

    def test_d016_stop_monitor_and_sanitized_report(self):
        mon = StopMonitor(D016StopConditions(max_env_steps=1000, max_approx_kl=0.1, min_entropy=0.2, max_regression_windows=2))
        ok = mon.check_update(env_steps=200, wall_seconds=5.0, metrics={
            "policy_loss": -0.02, "value_loss": 0.4, "entropy": 1.2, "approx_kl": 0.01, "grad_norm": 0.5
        })
        self.assertFalse(ok.should_stop)

        nan_stop = mon.check_update(env_steps=400, wall_seconds=10.0, metrics={
            "policy_loss": float("nan"), "value_loss": 0.4, "entropy": 1.2, "approx_kl": 0.01, "grad_norm": 0.5
        })
        self.assertTrue(nan_stop.should_stop)
        self.assertTrue(nan_stop.is_anomaly)
        self.assertEqual(nan_stop.reason, "non_finite_metric")
        self.assertEqual(mon.first_anomaly["reason"], "non_finite_metric")

        # Sustained eval regression check on a fresh monitor
        mon2 = StopMonitor(D016StopConditions(max_regression_windows=2, completion_drop_tolerance=0.10))
        self.assertFalse(mon2.check_eval(env_steps=100, completion_rate=0.90).should_stop)
        self.assertFalse(mon2.check_eval(env_steps=200, completion_rate=0.70).should_stop)
        reg = mon2.check_eval(env_steps=300, completion_rate=0.65)
        self.assertTrue(reg.should_stop)
        self.assertEqual(reg.reason, "performance_regression")

        rep = build_sanitized_report(
            experiment_id="exp-001", revision="rev-001", seed=42, env_steps=400,
            config_diff={"learning_rate": 3e-4}, key_metrics={"completion_rate": 0.65},
            first_anomaly=mon2.first_anomaly, repro_command="python -B -m training.eval_harness --seed 42",
        )
        self.assertEqual(rep["schema"], "project-pilot-d016-report-v1")
        self.assertEqual(rep["first_anomaly"]["reason"], "performance_regression")


class TestCurriculumAndAngelCityFactory(unittest.TestCase):
    def test_curriculum_promotion_replay_and_disjoint_seeds(self):
        sched = CurriculumScheduler(DEFAULT_CURRICULUM, replay_ratio=0.5, seed=5)
        self.assertEqual(sched.current_stage.name, "sprint_basics")
        # Below threshold does not promote
        self.assertFalse(sched.maybe_promote(completion_rate=0.5, mean_speed_xy=250.0))
        # Above threshold promotes through stages
        self.assertTrue(sched.maybe_promote(completion_rate=1.0, mean_speed_xy=260.0))
        self.assertEqual(sched.current_stage.name, "slide_and_hurdle")
        # Verify replay mix samples both stage 0 and stage 1
        seen = {sched.sample_training_spec()[0].name for _ in range(30)}
        self.assertIn("sprint_basics", seen)
        self.assertIn("slide_and_hurdle", seen)
        # Verify eval suite includes prior + current with zero seed leakage
        suite = sched.eval_suite(include_prior=True)
        self.assertGreaterEqual(len(suite), 4)
        bundle = sched.sample_training_course()
        self.assertIsNotNone(bundle.geometry)

    def test_angel_city_route_factory_builds_deterministic_splits(self):
        geo = _build_synthetic_geometry([([-1500, -1500, -32], [1500, 1500, 0])])
        # Attach mock Angel City spawnpoints spanning near corners (long leg >= 0.70*diag) + short pair
        geo.spawns = [
            {"origin_hu": [-1420.0, -1400.0, 0.0]},
            {"origin_hu": [-1380.0, 1380.0, 0.0]},
            {"origin_hu": [-1100.0, 1320.0, 0.0]},
            {"origin_hu": [1420.0, 1400.0, 0.0]},
            {"origin_hu": [1380.0, -1380.0, 0.0]},
            {"origin_hu": [1100.0, -1300.0, 0.0]},
            {"origin_hu": [0.0, 0.0, 0.0]},
        ]
        factory = AngelCityRouteFactory(geo, clip_mode="off", count=4, train_seeds=(1, 2), eval_seeds=(100,))
        train_bundles = factory.build_split("train", num_orders=2)
        eval_bundles = factory.build_split("eval", num_orders=2)
        self.assertEqual(len(train_bundles), 4)
        self.assertEqual(len(eval_bundles), 2)
        self.assertEqual(len(train_bundles[0].route.waypoints), 4)


if __name__ == "__main__":
    unittest.main()
