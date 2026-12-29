"""Offline verification tests for BC warmstart, sensor raycast optimization, and gated runner."""
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np

from training.bc_core import BCConfig, BCUpdater, bc_loss_and_grads
from training.env import PilotArenaEnv
from training.gate_guard import D016StopConditions, TrainingGateError, TrainingSignoff
from training.policy import FactorizedMLPPolicy
from training.ppo_core import PPOConfig, _iter_policy_params
from training.routes import make_course
from training.runner import ExperimentSpec, GatedExperimentRunner, main as runner_main
from training.sensors import LocalGeometrySensor
from tests.test_training_ppo_core import _synthetic_gate_payload


def _brute_force_sensor_read(sensor, arena, yaw_deg):
    """Unoptimized reference raycast implementation for bit-level equivalence check."""
    cfg = arena.cfg
    geo = arena.geo
    mode = arena.mode
    feet = arena.feet
    yaw_rad = math.radians(yaw_deg)
    fwd = np.array([math.cos(yaw_rad), math.sin(yaw_rad), 0.0], dtype=float)
    torso_z = float(arena.half(arena.hull_low)[2])
    origin = np.array([feet[0], feet[1], feet[2] + torso_z], dtype=float)
    wall_nz = float(cfg["wall_normal_z"])

    out = np.empty(sensor.dim, dtype=np.float32)
    idx = 0
    for rel_deg in sensor.angles_deg:
        ang = math.radians(yaw_deg + rel_deg)
        delta = np.array([math.cos(ang) * sensor.max_range, math.sin(ang) * sensor.max_range, 0.0], dtype=float)
        hit = geo.trace(origin, delta, (0.0, 0.0, 0.0), mode)
        if hit is None:
            out[idx] = 1.0
            out[idx + 1] = 0.0
        else:
            out[idx] = float(hit[0])
            out[idx + 1] = 1.0 if abs(float(hit[1][2])) <= wall_nz else 0.0
        idx += 2

    knee_origin = np.array([feet[0], feet[1], feet[2] + 16.0], dtype=float)
    hit_low = geo.trace(knee_origin, fwd * sensor.max_range, (0.0, 0.0, 0.0), mode)
    out[idx] = 1.0 if hit_low is None else float(hit_low[0])
    idx += 1

    up_delta = np.array([0.0, 0.0, sensor.overhead_range], dtype=float)
    hit_up = geo.trace(origin, up_delta, (0.0, 0.0, 0.0), mode)
    out[idx] = 1.0 if hit_up is None else float(hit_up[0])
    fwd_blocked = geo.trace(origin, fwd * 48.0, (0.0, 0.0, 0.0), mode)
    if fwd_blocked is not None:
        out[idx + 1] = 0.0
    else:
        hit_up_fwd = geo.trace(origin + fwd * 48.0, up_delta, (0.0, 0.0, 0.0), mode)
        out[idx + 1] = 1.0 if hit_up_fwd is None else float(hit_up_fwd[0])
    can_stand = not bool(arena.overlap(feet, arena.half(False)))
    out[idx + 2] = 1.0 if can_stand else 0.0
    idx += 3

    down_delta = np.array([0.0, 0.0, -sensor.ground_probe_range], dtype=float)
    for dist in (0.0, 56.0, 128.0):
        if dist > 0.0 and geo.trace(origin, fwd * dist, (0.0, 0.0, 0.0), mode) is not None:
            out[idx] = 1.0
        else:
            hit_dn = geo.trace(origin + fwd * dist, down_delta, (0.0, 0.0, 0.0), mode)
            out[idx] = 1.0 if hit_dn is None else float(hit_dn[0])
        idx += 1
    return out


class TestSensorEquivalence(unittest.TestCase):
    def test_optimized_sensor_matches_bruteforce_across_courses_and_yaws(self):
        sensor = LocalGeometrySensor()
        for cname in ("flat_sprint", "slide_hurdle", "wall_corridor", "double_wall", "mixed_five_point"):
            env = PilotArenaEnv(make_course(cname, seed=3), enable_sensors=True)
            env.reset(seed=3)
            for yaw in (-135.0, -45.0, 0.0, 37.5, 90.0, 180.0):
                ref = _brute_force_sensor_read(sensor, env.arena, yaw)
                fast = sensor.read(env.arena, yaw, can_stand=env._can_stand)
                np.testing.assert_allclose(fast, ref, atol=1e-6, rtol=1e-6)


class TestBCCoreMath(unittest.TestCase):
    def test_bc_analytical_gradients_match_central_finite_differences(self):
        policy = FactorizedMLPPolicy(7, (3, 4, 2), hidden_sizes=(8, 6), seed=5)
        for i in range(len(policy.hidden_sizes)):
            policy.weights[i] = policy.weights[i].astype(np.float64)
            policy.biases[i] = policy.biases[i].astype(np.float64)
            policy.ln_gammas[i] = (policy.ln_gammas[i] + 0.1 * np.arange(policy.hidden_sizes[i])).astype(np.float64)
            policy.ln_betas[i] = (0.05 * np.linspace(-1, 1, policy.hidden_sizes[i])).astype(np.float64)
        policy.actor_w = policy.actor_w.astype(np.float64)
        policy.actor_b = policy.actor_b.astype(np.float64)
        policy.value_w = policy.value_w.astype(np.float64)
        policy.value_b = policy.value_b.astype(np.float64)

        rng = np.random.default_rng(17)
        obs = rng.normal(size=(6, 7))
        acts = np.column_stack([rng.integers(0, k, size=6) for k in policy.action_nvec])

        for smooth in (0.0, 0.1):
            _, _, grads = bc_loss_and_grads(policy, obs, acts, label_smoothing=smooth, dtype=np.float64)
            eps = 1e-6
            for name, param in _iter_policy_params(policy):
                g_ana = grads[name]
                it = np.nditer(param, flags=["multi_index"])
                while not it.finished:
                    idx = it.multi_index
                    orig = float(param[idx])
                    param[idx] = orig + eps
                    l_plus, _, _ = bc_loss_and_grads(policy, obs, acts, label_smoothing=smooth, dtype=np.float64)
                    param[idx] = orig - eps
                    l_minus, _, _ = bc_loss_and_grads(policy, obs, acts, label_smoothing=smooth, dtype=np.float64)
                    param[idx] = orig
                    g_num = (l_plus - l_minus) / (2.0 * eps)
                    diff = abs(float(g_ana[idx]) - g_num)
                    denom = max(1.0, abs(float(g_ana[idx])), abs(g_num))
                    self.assertLess(diff / denom, 1e-6, f"BC grad mismatch {name}{idx} smooth={smooth}")
                    it.iternext()

    def test_bc_updater_reduces_synthetic_loss_without_changing_value_head(self):
        policy = FactorizedMLPPolicy(8, (3, 2), hidden_sizes=(16, 16), seed=2)
        val_w_before = policy.value_w.copy()
        val_b_before = policy.value_b.copy()
        rng = np.random.default_rng(21)
        obs = rng.normal(size=(32, 8)).astype(np.float32)
        acts = np.column_stack([
            (obs[:, 0] > 0).astype(np.int64) + (obs[:, 1] > 0).astype(np.int64),
            (obs[:, 2] > 0).astype(np.int64),
        ])
        updater = BCUpdater(policy, BCConfig(learning_rate=1e-2, batch_size=16), seed=0)
        first = updater.train_epoch(obs, acts)
        last = first
        for _ in range(10):
            last = updater.train_epoch(obs, acts)
        self.assertLess(last["bc_loss"], first["bc_loss"])
        self.assertGreater(last["mean_head_acc"], 0.85)
        np.testing.assert_array_equal(policy.value_w, val_w_before)
        np.testing.assert_array_equal(policy.value_b, val_b_before)


class TestGatedExperimentRunner(unittest.TestCase):
    def test_cli_blocks_by_default_and_dry_run_exits_2(self):
        self.assertEqual(runner_main([]), 2)
        self.assertEqual(runner_main(["--dry-run-check"]), 2)

    def test_runner_blocks_without_valid_gate_and_executes_tiny_contract_with_synthetic_fixture(self):
        spec = ExperimentSpec(
            experiment_id="contract-test",
            revision="rev-test",
            seed=0,
            num_envs=2,
            rollout_horizon=4,
            total_env_steps=8,
            eval_every_updates=1,
            hidden_sizes=(16, 16),
            ppo=PPOConfig(epochs=1, minibatch_size=4),
            stop_conditions=D016StopConditions(max_env_steps=16, max_wall_seconds=30.0),
        )
        signoff = TrainingSignoff(
            approved_revision="rev-test",
            owner_approved=True,
            codex_approved=True,
            experiment_id="contract-test",
            seed=0,
            baseline_label="scripted_baseline",
            max_env_steps=16,
            max_wall_seconds=60.0,
        )
        runner = GatedExperimentRunner(spec)
        # 44/46 must hard-block BEFORE stepping any environment
        with self.assertRaises(TrainingGateError):
            runner.run(_synthetic_gate_payload(passing_sessions=44, revision="rev-test"), signoff)

        # Synthetic 45/46 in-memory contract fixture verifies end-to-end plumbing in temp dir
        with tempfile.TemporaryDirectory() as tmp:
            ckpt_dir = Path(tmp)
            runner_ok = GatedExperimentRunner(spec, checkpoint_dir=ckpt_dir)
            result = runner_ok.run(_synthetic_gate_payload(passing_sessions=45, revision="rev-test"), signoff)
            self.assertTrue(result["checkpoint_saved"])
            self.assertTrue((ckpt_dir / "contract-test_latest.npz").exists())
            rep = result["report"]
            self.assertEqual(rep["schema"], "project-pilot-d016-report-v1")
            self.assertEqual(rep["env_steps"], 8)
            self.assertIsNone(rep["first_anomaly"])


if __name__ == "__main__":
    unittest.main()
