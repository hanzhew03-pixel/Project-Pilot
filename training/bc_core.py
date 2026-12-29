"""Pure-NumPy exact-backprop Behavioral Cloning (BC) warmstart kernel (D-037/D-038).

Trains FactorizedMLPPolicy actor heads via multi-head cross-entropy on
(obs, action) demonstration batches while leaving the value head untouched.
Zero PyTorch dependency; mathematically verified by central finite differences.
"""
from dataclasses import dataclass
import math
import numpy as np

from .ppo_core import AdamOptimizer, forward_with_cache


@dataclass(frozen=True)
class BCConfig:
    """Hyperparameters for pure-NumPy Behavioral Cloning updates."""

    learning_rate: float = 1e-3
    label_smoothing: float = 0.0
    max_grad_norm: float = 1.0
    batch_size: int = 64

    def __post_init__(self):
        if self.learning_rate <= 0 or not math.isfinite(self.learning_rate):
            raise ValueError("learning_rate must be positive finite")
        if not (0.0 <= self.label_smoothing < 1.0):
            raise ValueError("label_smoothing must be in [0, 1)")
        if self.max_grad_norm <= 0 or self.batch_size < 1:
            raise ValueError("invalid max_grad_norm or batch_size")


def bc_loss_and_grads(policy, obs_batch, action_batch, *, label_smoothing=0.0, dtype=np.float32):
    """Compute multi-head cross-entropy BC loss, accuracy diagnostics, and exact grads."""
    obs = np.asarray(obs_batch, dtype=dtype)
    acts = np.asarray(action_batch, dtype=np.int64)
    if obs.ndim != 2 or acts.ndim != 2 or obs.shape[0] != acts.shape[0]:
        raise ValueError("obs_batch and action_batch must be matching 2D arrays")
    bsz = obs.shape[0]
    if bsz == 0:
        raise ValueError("empty BC batch")
    if acts.shape[1] != len(policy.action_nvec):
        raise ValueError(f"expected {len(policy.action_nvec)} action heads, got {acts.shape[1]}")
    eps = float(label_smoothing)
    if not (0.0 <= eps < 1.0):
        raise ValueError("label_smoothing must be in [0, 1)")

    logits, _, cache = forward_with_cache(policy, obs, dtype=dtype)
    batch_idx = np.arange(bsz)
    d_logits = np.zeros_like(logits)

    total_loss = dtype(0.0)
    head_accs = []
    exact_match = np.ones(bsz, dtype=bool)
    for i, (lo, hi) in enumerate(policy._slices):
        k_dim = hi - lo
        hl = logits[:, lo:hi]
        shifted = hl - hl.max(axis=-1, keepdims=True)
        lse = np.log(np.exp(shifted).sum(axis=-1, keepdims=True))
        lp = shifted - lse
        probs = np.exp(lp)

        target_a = acts[:, i]
        pred_a = np.argmax(hl, axis=-1)
        head_match = pred_a == target_a
        head_accs.append(float(head_match.mean()))
        exact_match &= head_match

        if eps == 0.0:
            total_loss += -lp[batch_idx, target_a].mean()
            g = probs.copy()
            g[batch_idx, target_a] -= dtype(1.0)
        else:
            q = np.full_like(probs, dtype(eps / k_dim))
            q[batch_idx, target_a] += dtype(1.0 - eps)
            total_loss += -(q * lp).sum(axis=-1).mean()
            g = probs - q
        d_logits[:, lo:hi] = g / dtype(bsz)

    layers, feat, aw, vw = cache
    grads = {
        "actor_w": feat.T @ d_logits,
        "actor_b": d_logits.sum(axis=0),
        "value_w": np.zeros_like(vw),
        "value_b": np.zeros(1, dtype=dtype),
    }

    dx = d_logits @ aw.T
    for i in range(len(layers) - 1, -1, -1):
        x_in, z_hat, inv_std, gf, wf, y_out = layers[i]
        du = dx * (dtype(1.0) - y_out * y_out)
        grads[f"g_{i}"] = (du * z_hat).sum(axis=0)
        grads[f"bt_{i}"] = du.sum(axis=0)
        dz_hat = du * gf
        h_dim = dtype(z_hat.shape[-1])
        sum_dz = dz_hat.sum(axis=-1, keepdims=True)
        sum_dz_zhat = (dz_hat * z_hat).sum(axis=-1, keepdims=True)
        dz = (inv_std / h_dim) * (h_dim * dz_hat - sum_dz - z_hat * sum_dz_zhat)
        grads[f"w_{i}"] = x_in.T @ dz
        grads[f"b_{i}"] = dz.sum(axis=0)
        dx = dz @ wf.T

    metrics = {
        "bc_loss": float(total_loss),
        "mean_head_acc": float(np.mean(head_accs)),
        "joint_exact_acc": float(exact_match.mean()),
        "head_accs": head_accs,
    }
    return float(total_loss), metrics, grads


class BCUpdater:
    """Runs supervised minibatch BC epochs on (obs, actions) demonstration arrays."""

    def __init__(self, policy, config=None, *, seed=0):
        self.policy = policy
        self.cfg = config or BCConfig()
        self.rng = np.random.default_rng(seed)
        self.optimizer = AdamOptimizer(
            policy,
            lr=self.cfg.learning_rate,
            max_grad_norm=self.cfg.max_grad_norm,
        )

    def train_epoch(self, obs_all, actions_all):
        """Run one shuffled epoch over demonstration arrays and return averaged metrics."""
        obs = np.asarray(obs_all, dtype=np.float32)
        acts = np.asarray(actions_all, dtype=np.int64)
        n = obs.shape[0]
        if n == 0 or acts.shape[0] != n:
            raise ValueError("mismatched or empty BC dataset")
        perm = self.rng.permutation(n)
        losses, head_accs, joint_accs, grad_norms = [], [], [], []
        for start in range(0, n, self.cfg.batch_size):
            idx = perm[start:start + self.cfg.batch_size]
            _, m, grads = bc_loss_and_grads(
                self.policy,
                obs[idx],
                acts[idx],
                label_smoothing=self.cfg.label_smoothing,
            )
            gn = self.optimizer.step(grads)
            losses.append(m["bc_loss"])
            head_accs.append(m["mean_head_acc"])
            joint_accs.append(m["joint_exact_acc"])
            grad_norms.append(gn)
        return {
            "bc_loss": float(np.mean(losses)),
            "mean_head_acc": float(np.mean(head_accs)),
            "joint_exact_acc": float(np.mean(joint_accs)),
            "grad_norm": float(np.mean(grad_norms)),
            "optimizer_steps": self.optimizer.t,
        }
