"""Unit tests for training.policy, training.rollout, and training.eval_harness."""
import math
from pathlib import Path
import tempfile
import time
import unittest
import numpy as np

from training import (
    FactorizedMLPPolicy,
    PilotArenaEnv,
    RolloutBuffer,
    scripted_pilot_policy,
)
from training.eval_harness import compare_policies, evaluate_policy


class FactorizedPolicyTests(unittest.TestCase):
    def test_budget_probabilities_batch_match_and_npz_roundtrip(self):
        env = PilotArenaEnv("flat_sprint", decision_ticks=3, enable_sensors=True)
        obs_dim = env.observation_space.shape[0]
        nvec = env.action_space.nvec
        pol = FactorizedMLPPolicy(obs_dim, nvec, hidden_sizes=(128, 128), seed=7)

        # D-023: well under 100M parameter budget.
        self.assertLess(pol.parameter_count(), 100_000)
        self.assertGreater(pol.parameter_count(), 20_000)

        rng = np.random.default_rng(11)
        obs = rng.normal(size=(obs_dim,)).astype(np.float32)
        logits, val = pol.forward(obs)
        # Verify each factorized head defines a valid normalized distribution.
        for lo, hi in pol._slices:
            head = logits[lo:hi]
            probs = np.exp(head - head.max())
            probs /= probs.sum()
            self.assertAlmostEqual(float(probs.sum()), 1.0, places=6)

        act, lp, v = pol.act(obs, rng=rng, deterministic=False)
        self.assertTrue(env.action_space.contains(act))
        self.assertTrue(math.isfinite(lp) and math.isfinite(v))
        self.assertAlmostEqual(v, float(val), places=5)

        # Batch log_prob_and_value must match single-step act().
        b_lp, b_ent, b_val = pol.log_prob_and_value(obs[None, :], act[None, :])
        self.assertAlmostEqual(float(b_lp[0]), lp, places=5)
        self.assertGreater(float(b_ent[0]), 0.0)
        self.assertAlmostEqual(float(b_val[0]), v, places=5)

        # Deterministic save/load round-trip in temporary directory (no repo weights).
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "policy.npz"
            pol.save_npz(p)
            loaded = FactorizedMLPPolicy.load_npz(p)
            self.assertEqual(loaded.parameter_count(), pol.parameter_count())
            a2, lp2, v2 = loaded.act(obs, deterministic=True)
            a1, lp1, v1 = pol.act(obs, deterministic=True)
            np.testing.assert_array_equal(a1, a2)
            self.assertAlmostEqual(lp1, lp2, places=6)
            self.assertAlmostEqual(v1, v2, places=6)

    def test_cpu_inference_p95_latency_under_5ms(self):
        pol = FactorizedMLPPolicy(47, [3, 3, 5, 2, 2, 2, 4], hidden_sizes=(128, 128), seed=1)
        obs = np.zeros(47, dtype=np.float32)
        times_ms = []
        for _ in range(120):
            t0 = time.perf_counter()
            pol.act(obs, deterministic=True)
            times_ms.append((time.perf_counter() - t0) * 1000.0)
        p95 = float(np.percentile(times_ms, 95))
        self.assertLess(p95, 5.0, f"CPU inference P95 too slow: {p95:.3f} ms")


class RolloutBufferGAETests(unittest.TestCase):
    def test_exact_gae_and_episode_boundary_reset(self):
        buf = RolloutBuffer(horizon=3, num_envs=2, obs_dim=4, action_dim=2)
        # Env 0: no terminal -> rewards [1, 2, 3], values [0.5, 1.0, 1.5], last_v=2.0
        # Env 1: terminal at t=1 (done=1) -> bootstrap at t=1 MUST be zeroed!
        rewards = [[1.0, 1.0], [2.0, 2.0], [3.0, 3.0]]
        values = [[0.5, 0.5], [1.0, 1.0], [1.5, 1.5]]
        dones = [[0.0, 0.0], [0.0, 1.0], [0.0, 0.0]]
        for t in range(3):
            buf.add(
                obs=np.zeros((2, 4)),
                actions=np.zeros((2, 2), dtype=np.int64),
                log_probs=np.zeros(2),
                rewards=rewards[t],
                dones=dones[t],
                values=values[t],
            )
        gamma, lam = 0.9, 0.5
        buf.compute_gae(np.array([2.0, 2.0]), gamma=gamma, lam=lam)

        # Env 0 analytic GAE:
        d2 = 3.0 + gamma * 2.0 - 1.5
        d1 = 2.0 + gamma * 1.5 - 1.0
        d0 = 1.0 + gamma * 1.0 - 0.5
        a2 = d2
        a1 = d1 + gamma * lam * a2
        a0 = d0 + gamma * lam * a1
        np.testing.assert_allclose(buf.advantages[:, 0], [a0, a1, a2], atol=1e-5)
        np.testing.assert_allclose(buf.returns[:, 0], [a0 + 0.5, a1 + 1.0, a2 + 1.5], atol=1e-5)

        # Env 1 analytic GAE (done=1 at t=1 cuts off future value & future gae!):
        e1_d2 = 3.0 + gamma * 2.0 - 1.5
        e1_d1 = 2.0 + 0.0 - 1.0
        e1_a1 = e1_d1  # non_terminal=0 so e1_a2 does NOT propagate into t=1!
        e1_d0 = 1.0 + gamma * 1.0 - 0.5
        e1_a0 = e1_d0 + gamma * lam * e1_a1
        np.testing.assert_allclose(buf.advantages[:, 1], [e1_a0, e1_a1, e1_d2], atol=1e-5)

        # Minibatch iterator yields all 6 flattened samples once.
        rng = np.random.default_rng(3)
        batches = list(buf.iter_minibatches(4, rng=rng, normalize_advantages=True))
        self.assertEqual([len(b["obs"]) for b in batches], [4, 2])
        all_adv = np.concatenate([b["advantages"] for b in batches])
        self.assertAlmostEqual(float(all_adv.mean()), 0.0, places=5)


class EvalHarnessTests(unittest.TestCase):
    def test_paired_scorecard_separates_scripted_and_policy(self):
        env = PilotArenaEnv("flat_sprint", decision_ticks=3, enable_sensors=True)
        pol = FactorizedMLPPolicy(env.observation_space.shape[0], env.action_space.nvec, seed=5)
        suite = (("flat_sprint", 0), ("mixed_five_point", 11))
        report = compare_policies([
            {
                "label": "scripted",
                "is_scripted_baseline": True,
                "policy_fn": scripted_pilot_policy,
                "parameter_count": 0,
            },
            {
                "label": "untrained_mlp",
                "is_scripted_baseline": False,
                "policy_fn": lambda obs: pol.act(obs, deterministic=True)[0],
                "parameter_count": pol.parameter_count(),
            },
        ], suite=suite)
        self.assertEqual(len(report), 2)
        self.assertTrue(report[0]["is_scripted_baseline"])
        self.assertEqual(report[0]["completion_rate"], 1.0)
        self.assertFalse(report[1]["is_scripted_baseline"])
        self.assertEqual(report[1]["parameter_count"], pol.parameter_count())
        self.assertLess(report[1]["inference_p95_ms"], 5.0)
        # Strict bool check on is_scripted_baseline.
        with self.assertRaises(ValueError):
            evaluate_policy(scripted_pilot_policy, label="bad", is_scripted_baseline=1, suite=suite)


if __name__ == "__main__":
    unittest.main()
