"""Unit tests for Milestone 3 multi-model competitive long-route league."""
import unittest
import numpy as np

from training.angel_city_league import (
    DEFAULT_COMPETITORS,
    LeagueBudget,
    _clone_policy,
    _rank_key,
)
from training.policy import FactorizedMLPPolicy


class TestAngelCityLeague(unittest.TestCase):
    def test_budget_validation_and_ranking_order(self):
        with self.assertRaises(ValueError):
            LeagueBudget(max_wall_seconds=float("nan"))
        with self.assertRaises(ValueError):
            LeagueBudget(max_wall_seconds=-10.0)
        with self.assertRaises(ValueError):
            LeagueBudget(waypoints_per_route=1)

        # Higher canonical & val completion beats speed; faster penalized time beats slower at equal completion
        k_fast = _rank_key({"completion_rate": 1.0}, {"completion_rate": 1.0, "fall_count": 0, "mean_penalized_time_s": 8.2, "mean_speed_xy": 260.0})
        k_slow = _rank_key({"completion_rate": 1.0}, {"completion_rate": 1.0, "fall_count": 0, "mean_penalized_time_s": 9.1, "mean_speed_xy": 265.0})
        k_forget = _rank_key({"completion_rate": 0.75}, {"completion_rate": 1.0, "fall_count": 0, "mean_penalized_time_s": 7.0, "mean_speed_xy": 300.0})
        self.assertGreater(k_fast, k_slow)
        self.assertGreater(k_slow, k_forget)

    def test_clone_policy_exact_and_mutated_finiteness(self):
        self.assertEqual(len(DEFAULT_COMPETITORS), 4)
        p = FactorizedMLPPolicy(47, (3, 3, 5, 2, 2, 2, 4), hidden_sizes=(32, 32), seed=3)
        c_exact = _clone_policy(p, noise_std=0.0)
        c_mut = _clone_policy(p, noise_std=0.015, rng=np.random.default_rng(7))
        obs = np.random.default_rng(1).normal(size=(4, 47)).astype(np.float32)
        l0, v0 = p.forward(obs)
        l1, v1 = c_exact.forward(obs)
        l2, v2 = c_mut.forward(obs)
        np.testing.assert_allclose(l0, l1, atol=1e-7)
        np.testing.assert_allclose(v0, v1, atol=1e-7)
        self.assertTrue(np.isfinite(l2).all() and np.isfinite(v2).all())
        self.assertGreater(float(np.abs(l2 - l0).max()), 1e-6)


if __name__ == "__main__":
    unittest.main()
