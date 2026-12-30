"""Pure-NumPy exact-backprop PPO update engine for FactorizedMLPPolicy.

Zero PyTorch or external ML framework dependency. Implements:
- Forward pass with cached activations matching FactorizedMLPPolicy.forward()
- Exact analytical backpropagation through Linear -> LayerNorm -> Tanh -> heads
- PPO clipped surrogate objective, optional value clipping, and entropy bonus
- Global L2 gradient clipping and Adam optimizer with bias correction
- Built-in finiteness verification compatible with D-016 StopMonitor

NOTE: This module provides the mathematical update kernel only; it does NOT
launch training loops or bypass training/gate_guard.py.
"""
from dataclasses import dataclass
import math
import numpy as np

_LN_EPS = 1e-5


@dataclass(frozen=True)
class PPOConfig:
    """Hyperparameters for pure-NumPy PPO updates."""

    learning_rate: float = 3e-4
    lr_end_scale: float = 1.0
    clip_eps: float = 0.2
    value_clip_eps: float = 0.0
    value_coef: float = 0.5
    entropy_coef: float = 0.01
    max_grad_norm: float = 0.5
    epochs: int = 4
    minibatch_size: int = 64
    normalize_advantages: bool = True
    target_kl: float = 0.05
    adam_beta1: float = 0.9
    adam_beta2: float = 0.999
    adam_eps: float = 1e-8

    def __post_init__(self):
        if self.learning_rate <= 0 or not math.isfinite(self.learning_rate):
            raise ValueError("learning_rate must be positive finite")
        if not (0.0 < self.lr_end_scale <= 1.0) or not math.isfinite(self.lr_end_scale):
            raise ValueError("lr_end_scale must be in (0, 1]")
        if not (0.0 < self.clip_eps < 1.0):
            raise ValueError("clip_eps must be in (0, 1)")
        if self.value_clip_eps < 0.0 or not math.isfinite(self.value_clip_eps):
            raise ValueError("value_clip_eps must be finite >= 0")
        if self.value_coef < 0 or self.entropy_coef < 0 or self.max_grad_norm <= 0:
            raise ValueError("invalid loss or grad norm coefficient")
        if self.epochs < 1 or self.minibatch_size < 1:
            raise ValueError("epochs and minibatch_size must be >= 1")


def _iter_policy_params(policy):
    """Yield (name, array) pairs for all trainable tensors of FactorizedMLPPolicy."""
    for i in range(len(policy.hidden_sizes)):
        yield f"w_{i}", policy.weights[i]
        yield f"b_{i}", policy.biases[i]
        yield f"g_{i}", policy.ln_gammas[i]
        yield f"bt_{i}", policy.ln_betas[i]
    yield "actor_w", policy.actor_w
    yield "actor_b", policy.actor_b
    yield "value_w", policy.value_w
    yield "value_b", policy.value_b


def forward_with_cache(policy, obs_batch, *, dtype=np.float32):
    """Run forward pass and return (logits, values, cache) for exact backprop."""
    x = np.asarray(obs_batch, dtype=dtype)
    if x.ndim != 2 or x.shape[1] != policy.obs_dim:
        raise ValueError(f"expected (B, {policy.obs_dim}) obs_batch, got {x.shape}")
    layers = []
    for w, b, g, bt in zip(policy.weights, policy.biases, policy.ln_gammas, policy.ln_betas):
        wf = w.astype(dtype, copy=False)
        bf = b.astype(dtype, copy=False)
        gf = g.astype(dtype, copy=False)
        btf = bt.astype(dtype, copy=False)
        z = x @ wf + bf
        mean = z.mean(axis=-1, keepdims=True)
        diff = z - mean
        var = (diff * diff).mean(axis=-1, keepdims=True)
        inv_std = 1.0 / np.sqrt(var + dtype(_LN_EPS))
        z_hat = diff * inv_std
        u = z_hat * gf + btf
        y = np.tanh(u)
        layers.append((x, z_hat, inv_std, gf, wf, y))
        x = y
    aw = policy.actor_w.astype(dtype, copy=False)
    ab = policy.actor_b.astype(dtype, copy=False)
    vw = policy.value_w.astype(dtype, copy=False)
    vb = policy.value_b.astype(dtype, copy=False)
    logits = x @ aw + ab
    values = (x @ vw + vb)[:, 0]
    cache = (layers, x, aw, vw)
    return logits, values, cache


def ppo_loss_and_grads(policy, obs_batch, action_batch, old_log_probs,
                       advantages, returns, cfg=None, *, old_values=None, dtype=np.float32):
    """Compute scalar PPO total loss, diagnostics, and exact analytical gradients.

    Accepts dtype=np.float64 for high-precision finite-difference verification.
    """
    cfg = cfg or PPOConfig()
    obs = np.asarray(obs_batch, dtype=dtype)
    acts = np.asarray(action_batch, dtype=np.int64)
    old_lp = np.asarray(old_log_probs, dtype=dtype)
    adv = np.asarray(advantages, dtype=dtype)
    ret = np.asarray(returns, dtype=dtype)
    bsz = obs.shape[0]
    if bsz == 0:
        raise ValueError("empty minibatch")

    logits, values, cache = forward_with_cache(policy, obs, dtype=dtype)
    batch_idx = np.arange(bsz)

    # Head log-probs and entropies
    new_lp = np.zeros(bsz, dtype=dtype)
    entropy = np.zeros(bsz, dtype=dtype)
    head_cache = []
    for i, (lo, hi) in enumerate(policy._slices):
        hl = logits[:, lo:hi]
        shifted = hl - hl.max(axis=-1, keepdims=True)
        lse = np.log(np.exp(shifted).sum(axis=-1, keepdims=True))
        lp = shifted - lse
        probs = np.exp(lp)
        h_ent = -(probs * lp).sum(axis=-1)
        new_lp += lp[batch_idx, acts[:, i]]
        entropy += h_ent
        head_cache.append((lo, hi, acts[:, i], lp, probs, h_ent))

    log_ratio = np.clip(new_lp - old_lp, dtype(-20.0), dtype(20.0))
    ratio = np.exp(log_ratio)
    clip_lo = dtype(1.0 - cfg.clip_eps)
    clip_hi = dtype(1.0 + cfg.clip_eps)
    clipped_ratio = np.clip(ratio, clip_lo, clip_hi)

    surr1 = ratio * adv
    surr2 = clipped_ratio * adv
    policy_loss = -np.minimum(surr1, surr2).mean()

    val_err = values - ret
    if cfg.value_clip_eps > 0.0 and old_values is not None:
        old_v = np.asarray(old_values, dtype=dtype)
        v_eps = dtype(cfg.value_clip_eps)
        dv = values - old_v
        v_clipped = old_v + np.clip(dv, -v_eps, v_eps)
        loss_unclipped = dtype(0.5) * (val_err * val_err)
        err_clipped = v_clipped - ret
        loss_clipped = dtype(0.5) * (err_clipped * err_clipped)
        # Inside (-v_eps, +v_eps), d(v_clipped)/dV == 1 even if 1-ULP rounding makes loss_clipped > loss_unclipped.
        v_in_clip = np.abs(dv) < v_eps
        value_loss = np.maximum(loss_unclipped, loss_clipped).mean()
        val_grad_term = np.where(v_in_clip | (loss_unclipped >= loss_clipped), val_err, dtype(0.0))
    else:
        value_loss = dtype(0.5) * (val_err * val_err).mean()
        val_grad_term = val_err
    mean_entropy = entropy.mean()
    total_loss = (
        policy_loss
        + dtype(cfg.value_coef) * value_loss
        - dtype(cfg.entropy_coef) * mean_entropy
    )

    # --- Analytical Backward Pass ---
    # 1. Policy objective gradient w.r.t. joint log_prob
    unclipped_active = ((adv > 0) & (ratio < clip_hi)) | ((adv < 0) & (ratio > clip_lo))
    in_exp_range = (new_lp - old_lp > dtype(-20.0)) & (new_lp - old_lp < dtype(20.0))
    d_new_lp = np.where(unclipped_active & in_exp_range, -ratio * adv / dtype(bsz), dtype(0.0))

    # 2. Gradient w.r.t. actor logits
    d_logits = np.zeros_like(logits)
    ent_scale = dtype(cfg.entropy_coef) / dtype(bsz)
    for lo, hi, a_i, lp, probs, h_ent in head_cache:
        # d(L_pi)/d(z_j) = d_new_lp * (1_{j==a_i} - p_j)
        g = -d_new_lp[:, None] * probs
        g[batch_idx, a_i] += d_new_lp
        # d(-c_ent * mean(H))/d(z_j) = + (c_ent / B) * p_j * (log p_j + H_i)
        g += ent_scale * probs * (lp + h_ent[:, None])
        d_logits[:, lo:hi] = g

    # 3. Value head gradient
    d_values = (dtype(cfg.value_coef) / dtype(bsz)) * val_grad_term

    layers, feat, aw, vw = cache
    grads = {}
    grads["actor_w"] = feat.T @ d_logits
    grads["actor_b"] = d_logits.sum(axis=0)
    grads["value_w"] = feat.T @ d_values[:, None]
    grads["value_b"] = np.array([d_values.sum()], dtype=dtype)

    dx = d_logits @ aw.T + d_values[:, None] @ vw.T

    # 4. Hidden layers (reverse order): Tanh -> LayerNorm -> Linear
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

    approx_kl = float(((ratio - 1.0) - log_ratio).mean())
    clip_fraction = float((np.abs(ratio - 1.0) > cfg.clip_eps).mean())
    metrics = {
        "total_loss": float(total_loss),
        "policy_loss": float(policy_loss),
        "value_loss": float(value_loss),
        "entropy": float(mean_entropy),
        "approx_kl": approx_kl,
        "clip_fraction": clip_fraction,
    }
    return float(total_loss), metrics, grads


class AdamOptimizer:
    """Pure-NumPy Adam optimizer with global L2 gradient clipping."""

    def __init__(self, policy, *, lr=3e-4, beta1=0.9, beta2=0.999, eps=1e-8, max_grad_norm=0.5):
        self.policy = policy
        self.lr = float(lr)
        self.beta1 = float(beta1)
        self.beta2 = float(beta2)
        self.eps = float(eps)
        self.max_grad_norm = float(max_grad_norm)
        self.t = 0
        self.m = {name: np.zeros_like(arr, dtype=np.float32) for name, arr in _iter_policy_params(policy)}
        self.v = {name: np.zeros_like(arr, dtype=np.float32) for name, arr in _iter_policy_params(policy)}

    def step(self, grads):
        """Apply one Adam update in-place; returns pre-clip global gradient L2 norm."""
        sq_sum = 0.0
        for name, _ in _iter_policy_params(self.policy):
            g = grads[name]
            if not np.isfinite(g).all():
                return float("nan")
            sq_sum += float(np.sum(g.astype(np.float64) ** 2))
        grad_norm = math.sqrt(sq_sum)
        scale = 1.0
        if grad_norm > self.max_grad_norm and grad_norm > 0.0:
            scale = self.max_grad_norm / grad_norm

        self.t += 1
        bc1 = 1.0 - (self.beta1 ** self.t)
        bc2 = 1.0 - (self.beta2 ** self.t)
        step_size = self.lr * math.sqrt(bc2) / bc1

        for name, param in _iter_policy_params(self.policy):
            g = grads[name].astype(np.float32, copy=False) * np.float32(scale)
            m = self.m[name]
            v = self.v[name]
            m *= np.float32(self.beta1)
            m += np.float32(1.0 - self.beta1) * g
            v *= np.float32(self.beta2)
            v += np.float32(1.0 - self.beta2) * (g * g)
            param -= np.float32(step_size) * m / (np.sqrt(v) + np.float32(self.eps))
        return grad_norm


class PPOUpdater:
    """Runs multi-epoch minibatch PPO updates from a filled RolloutBuffer."""

    def __init__(self, policy, config=None, *, seed=0):
        self.policy = policy
        self.cfg = config or PPOConfig()
        self.rng = np.random.default_rng(seed)
        self.optimizer = AdamOptimizer(
            policy,
            lr=self.cfg.learning_rate,
            beta1=self.cfg.adam_beta1,
            beta2=self.cfg.adam_beta2,
            eps=self.cfg.adam_eps,
            max_grad_norm=self.cfg.max_grad_norm,
        )

    def set_progress(self, progress):
        """Linearly anneal learning rate between learning_rate and learning_rate * lr_end_scale."""
        frac = max(0.0, min(1.0, float(progress)))
        scale = 1.0 - frac * (1.0 - self.cfg.lr_end_scale)
        self.optimizer.lr = float(self.cfg.learning_rate * scale)
        return self.optimizer.lr

    def update(self, rollout_buffer):
        """Perform PPO epochs over rollout_buffer and return averaged diagnostics."""
        if not getattr(rollout_buffer, "_gae_ready", False):
            raise RuntimeError("call compute_gae() on RolloutBuffer before update()")
        n_steps = rollout_buffer.ptr
        flat_ret = rollout_buffer.returns[:n_steps].reshape(-1)
        flat_val = rollout_buffer.values[:n_steps].reshape(-1)
        var_y = float(np.var(flat_ret))
        explained_var = 0.0 if var_y < 1e-12 else float(1.0 - np.var(flat_ret - flat_val) / var_y)

        agg = {k: [] for k in ("total_loss", "policy_loss", "value_loss", "entropy", "approx_kl", "clip_fraction", "grad_norm")}
        early_stop = False
        for _ in range(self.cfg.epochs):
            for batch in rollout_buffer.iter_minibatches(
                self.cfg.minibatch_size,
                rng=self.rng,
                normalize_advantages=self.cfg.normalize_advantages,
            ):
                _, metrics, grads = ppo_loss_and_grads(
                    self.policy,
                    batch["obs"],
                    batch["actions"],
                    batch["log_probs"],
                    batch["advantages"],
                    batch["returns"],
                    self.cfg,
                    old_values=batch["values"],
                )
                grad_norm = self.optimizer.step(grads)
                metrics["grad_norm"] = grad_norm
                for k in agg:
                    agg[k].append(metrics[k])
                if not math.isfinite(grad_norm) or metrics["approx_kl"] > self.cfg.target_kl * 1.5:
                    early_stop = True
                    break
            if early_stop:
                break

        out = {k: float(np.mean(v)) if v else float("nan") for k, v in agg.items()}
        out["explained_variance"] = explained_var
        out["early_stopped_kl"] = early_stop
        out["optimizer_steps"] = self.optimizer.t
        out["learning_rate"] = float(self.optimizer.lr)
        return out
