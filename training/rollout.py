"""Pre-allocated vectorized rollout buffer with exact GAE advantage calculation.

Supports (T, N) parallel rollout storage for future authorized PPO/BC training
(pure NumPy, zero external dependencies). Properly zeroes bootstrap across
episode terminations so values never leak across episode boundaries.
"""
import numpy as np


class RolloutBuffer:
    """Fixed-horizon rollout storage for N parallel environments."""

    def __init__(self, horizon, num_envs, obs_dim, action_dim):
        if any(type(x) is not int or x <= 0 for x in (horizon, num_envs, obs_dim, action_dim)):
            raise ValueError("buffer dimensions must be positive ints")
        self.horizon = horizon
        self.num_envs = num_envs
        self.obs_dim = obs_dim
        self.action_dim = action_dim

        self.obs = np.zeros((horizon, num_envs, obs_dim), dtype=np.float32)
        self.actions = np.zeros((horizon, num_envs, action_dim), dtype=np.int64)
        self.log_probs = np.zeros((horizon, num_envs), dtype=np.float32)
        self.rewards = np.zeros((horizon, num_envs), dtype=np.float32)
        self.dones = np.zeros((horizon, num_envs), dtype=np.float32)
        self.values = np.zeros((horizon, num_envs), dtype=np.float32)
        self.advantages = np.zeros((horizon, num_envs), dtype=np.float32)
        self.returns = np.zeros((horizon, num_envs), dtype=np.float32)
        self.ptr = 0
        self._gae_ready = False

    def reset(self):
        self.ptr = 0
        self._gae_ready = False

    def add(self, obs, actions, log_probs, rewards, dones, values):
        if self.ptr >= self.horizon:
            raise IndexError("RolloutBuffer is full; call reset() after update")
        t = self.ptr
        self.obs[t] = np.asarray(obs, dtype=np.float32)
        self.actions[t] = np.asarray(actions, dtype=np.int64)
        self.log_probs[t] = np.asarray(log_probs, dtype=np.float32)
        self.rewards[t] = np.asarray(rewards, dtype=np.float32)
        self.dones[t] = np.asarray(dones, dtype=np.float32)
        self.values[t] = np.asarray(values, dtype=np.float32)
        self.ptr += 1
        self._gae_ready = False

    def compute_gae(self, last_values, *, gamma=0.99, lam=0.95):
        """Compute Generalized Advantage Estimation across all filled steps."""
        if self.ptr == 0:
            raise ValueError("cannot compute GAE on an empty buffer")
        if not (0.0 <= gamma <= 1.0 and 0.0 <= lam <= 1.0):
            raise ValueError("gamma and lam must lie in [0, 1]")
        next_val = np.asarray(last_values, dtype=np.float32)
        if next_val.shape != (self.num_envs,):
            raise ValueError(f"last_values must have shape ({self.num_envs},)")

        gae = np.zeros(self.num_envs, dtype=np.float32)
        for t in range(self.ptr - 1, -1, -1):
            non_terminal = 1.0 - self.dones[t]
            delta = self.rewards[t] + gamma * next_val * non_terminal - self.values[t]
            gae = delta + gamma * lam * non_terminal * gae
            self.advantages[t] = gae
            self.returns[t] = gae + self.values[t]
            next_val = self.values[t]
        self._gae_ready = True

    def iter_minibatches(self, batch_size, *, rng, normalize_advantages=True):
        """Yield shuffled flattened mini-batches after compute_gae()."""
        if not self._gae_ready:
            raise RuntimeError("call compute_gae() before iter_minibatches()")
        if type(batch_size) is not int or batch_size <= 0:
            raise ValueError("batch_size must be a positive int")
        total = self.ptr * self.num_envs
        obs_flat = self.obs[:self.ptr].reshape(total, self.obs_dim)
        act_flat = self.actions[:self.ptr].reshape(total, self.action_dim)
        lp_flat = self.log_probs[:self.ptr].reshape(total)
        adv_flat = self.advantages[:self.ptr].reshape(total).copy()
        ret_flat = self.returns[:self.ptr].reshape(total)
        val_flat = self.values[:self.ptr].reshape(total)

        if normalize_advantages and total > 1:
            std = float(adv_flat.std())
            if std > 1e-8:
                adv_flat = (adv_flat - float(adv_flat.mean())) / std

        perm = rng.permutation(total)
        for start in range(0, total, batch_size):
            idx = perm[start:start + batch_size]
            yield {
                "obs": obs_flat[idx],
                "actions": act_flat[idx],
                "log_probs": lp_flat[idx],
                "advantages": adv_flat[idx],
                "returns": ret_flat[idx],
                "values": val_flat[idx],
            }
