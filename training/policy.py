"""Compact pure-NumPy factorized actor-critic policy (D-023 CPU-first budget).

Architecture: obs_dim -> hidden -> hidden (Tanh + LayerNorm) -> 7 factorized
discrete action heads (MultiDiscrete) + scalar value head V(s).
Default (47 -> 128 -> 128 -> [3,3,5,2,2,2,4] + 1) has ~25k parameters
(4,000x below D-023's 100M budget) and sub-millisecond single-step CPU latency.
Zero PyTorch required; deterministic .npz serialization with schema validation.
"""
import json
import math
from pathlib import Path
import numpy as np

FORMAT_VERSION = 1


def _layer_norm(x, gamma, beta, eps=1e-5):
    mean = x.mean(axis=-1, keepdims=True)
    var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
    return (x - mean) / np.sqrt(var + eps) * gamma + beta


def _log_softmax(logits):
    shifted = logits - logits.max(axis=-1, keepdims=True)
    lse = np.log(np.exp(shifted).sum(axis=-1, keepdims=True))
    return shifted - lse


class FactorizedMLPPolicy:
    """Factorized discrete actor-critic network in pure NumPy."""

    def __init__(self, obs_dim, action_nvec, *, hidden_sizes=(128, 128), seed=0):
        if type(obs_dim) is not int or obs_dim <= 0:
            raise ValueError("obs_dim must be a positive int")
        nvec = tuple(int(k) for k in action_nvec)
        if not nvec or any(k <= 0 for k in nvec):
            raise ValueError("action_nvec must contain positive ints")
        hidden = tuple(int(h) for h in hidden_sizes)
        if not hidden or any(h <= 0 for h in hidden):
            raise ValueError("hidden_sizes must contain positive ints")

        self.obs_dim = obs_dim
        self.action_nvec = nvec
        self.hidden_sizes = hidden
        self.total_logits = sum(nvec)

        rng = np.random.default_rng(seed)
        self.weights = []
        self.biases = []
        self.ln_gammas = []
        self.ln_betas = []

        in_dim = obs_dim
        for h in hidden:
            # Orthogonal-like Xavier init scaled for Tanh.
            scale = math.sqrt(2.0 / (in_dim + h))
            self.weights.append(rng.normal(0.0, scale, size=(in_dim, h)).astype(np.float32))
            self.biases.append(np.zeros(h, dtype=np.float32))
            self.ln_gammas.append(np.ones(h, dtype=np.float32))
            self.ln_betas.append(np.zeros(h, dtype=np.float32))
            in_dim = h

        self.actor_w = rng.normal(0.0, 0.01, size=(in_dim, self.total_logits)).astype(np.float32)
        self.actor_b = np.zeros(self.total_logits, dtype=np.float32)
        self.value_w = rng.normal(0.0, 0.1, size=(in_dim, 1)).astype(np.float32)
        self.value_b = np.zeros(1, dtype=np.float32)

        # Precompute head slice offsets.
        self._slices = []
        off = 0
        for k in nvec:
            self._slices.append((off, off + k))
            off += k

    def parameter_count(self):
        total = 0
        for arr in (*self.weights, *self.biases, *self.ln_gammas, *self.ln_betas,
                    self.actor_w, self.actor_b, self.value_w, self.value_b):
            total += int(arr.size)
        return total

    def forward(self, obs):
        """Return (logits_all [..., total_logits], values [...])."""
        x = np.asarray(obs, dtype=np.float32)
        if x.shape[-1] != self.obs_dim:
            raise ValueError(f"expected obs dim {self.obs_dim}, got {x.shape[-1]}")
        for w, b, g, bt in zip(self.weights, self.biases, self.ln_gammas, self.ln_betas):
            x = np.tanh(_layer_norm(x @ w + b, g, bt))
        logits = x @ self.actor_w + self.actor_b
        values = (x @ self.value_w + self.value_b)[..., 0]
        return logits, values

    def act(self, obs, *, rng=None, deterministic=False):
        """Choose one factorized action vector for a single observation.

        Returns (action_vec [int64], log_prob [float], value [float]).
        """
        x = np.asarray(obs, dtype=np.float32)
        if x.ndim != 1:
            raise ValueError("act() expects a single 1D observation vector")
        logits, value = self.forward(x)
        action = np.empty(len(self.action_nvec), dtype=np.int64)
        log_prob = 0.0
        for i, (lo, hi) in enumerate(self._slices):
            head_lp = _log_softmax(logits[lo:hi])
            if deterministic:
                choice = int(np.argmax(head_lp))
            else:
                if rng is None:
                    raise ValueError("rng is required when deterministic=False")
                probs = np.exp(head_lp)
                probs /= probs.sum()
                choice = int(rng.choice(len(probs), p=probs))
            action[i] = choice
            log_prob += float(head_lp[choice])
        return action, float(log_prob), float(value)

    def act_batch(self, obs_batch, *, rng=None, deterministic=False):
        """Vectorized action selection for a 2D batch of observations (B, obs_dim).

        Runs a single batched forward pass and vectorized inverse-CDF categorical
        sampling per head, avoiding per-env Python loops during parallel rollouts.
        Returns (actions [B, n_heads int64], log_probs [B float32], values [B float32]).
        """
        x = np.asarray(obs_batch, dtype=np.float32)
        if x.ndim != 2:
            raise ValueError("act_batch() expects a 2D (B, obs_dim) observation batch")
        bsz = x.shape[0]
        if bsz == 0:
            raise ValueError("act_batch() received an empty batch")
        if not deterministic and rng is None:
            raise ValueError("rng is required when deterministic=False")

        logits, values = self.forward(x)
        n_heads = len(self.action_nvec)
        actions = np.empty((bsz, n_heads), dtype=np.int64)
        log_probs = np.zeros(bsz, dtype=np.float32)
        batch_idx = np.arange(bsz)
        u_all = None if deterministic else rng.random((bsz, n_heads))

        for i, (lo, hi) in enumerate(self._slices):
            head_lp = _log_softmax(logits[:, lo:hi])
            if deterministic:
                choice = np.argmax(head_lp, axis=-1).astype(np.int64, copy=False)
            else:
                probs = np.exp(head_lp.astype(np.float64))
                probs /= probs.sum(axis=-1, keepdims=True)
                cdf = np.cumsum(probs, axis=-1)
                cdf[:, -1] = 2.0
                choice = (cdf <= u_all[:, i:i + 1]).sum(axis=-1).astype(np.int64, copy=False)
            actions[:, i] = choice
            log_probs += head_lp[batch_idx, choice]
        return actions, log_probs, values.astype(np.float32, copy=False)

    def log_prob_and_value(self, obs_batch, action_batch):
        """Evaluate joint log_prob, entropy, and value on a batch of (obs, actions)."""
        obs = np.asarray(obs_batch, dtype=np.float32)
        acts = np.asarray(action_batch, dtype=np.int64)
        if obs.ndim != 2 or acts.ndim != 2 or obs.shape[0] != acts.shape[0]:
            raise ValueError("expected matching 2D (B, obs_dim) and (B, n_heads) batches")
        if acts.shape[1] != len(self.action_nvec):
            raise ValueError(f"expected {len(self.action_nvec)} action heads, got {acts.shape[1]}")
        logits, values = self.forward(obs)
        batch_idx = np.arange(obs.shape[0])
        total_lp = np.zeros(obs.shape[0], dtype=np.float32)
        total_ent = np.zeros(obs.shape[0], dtype=np.float32)
        for i, (lo, hi) in enumerate(self._slices):
            head_lp = _log_softmax(logits[:, lo:hi])
            probs = np.exp(head_lp)
            total_lp += head_lp[batch_idx, acts[:, i]]
            total_ent -= (probs * head_lp).sum(axis=-1)
        return total_lp, total_ent, values

    def save_npz(self, path):
        """Save architecture metadata and float32 weights to a .npz file."""
        meta = json.dumps({
            "version": FORMAT_VERSION,
            "obs_dim": self.obs_dim,
            "action_nvec": list(self.action_nvec),
            "hidden_sizes": list(self.hidden_sizes),
        }, sort_keys=True)
        arrays = {
            "meta_json": np.array(meta),
            "actor_w": self.actor_w,
            "actor_b": self.actor_b,
            "value_w": self.value_w,
            "value_b": self.value_b,
        }
        for i, (w, b, g, bt) in enumerate(zip(self.weights, self.biases, self.ln_gammas, self.ln_betas)):
            arrays[f"w_{i}"] = w
            arrays[f"b_{i}"] = b
            arrays[f"g_{i}"] = g
            arrays[f"bt_{i}"] = bt
        np.savez(Path(path), **arrays)

    def upgrade_for_tactical(self, *, core_obs_dim=26, tactical_obs_dim=2,
                             tactical_action_bins=2, tactical_head_bias=(0.0, -4.0)):
        """Return a new Phase 2 policy upgraded from a Phase 1 (no-tactical) policy.

        In PilotArenaEnv._build_obs(), tactical features are inserted between
        core kinematics [0:core_obs_dim] and trailing local geometry sensors
        [core_obs_dim:]. Shifting weights[0] rows around the zero-initialized
        tactical slice preserves all Phase 1 logits and value outputs bit-for-bit
        regardless of tactical observation values, while appending a conservative
        tactical action head.
        """
        if type(core_obs_dim) is not int or core_obs_dim <= 0 or core_obs_dim > self.obs_dim:
            raise ValueError(f"core_obs_dim must be in [1, {self.obs_dim}], got {core_obs_dim!r}")
        if type(tactical_obs_dim) is not int or tactical_obs_dim <= 0:
            raise ValueError("tactical_obs_dim must be a positive int")
        if type(tactical_action_bins) is not int or tactical_action_bins < 2:
            raise ValueError("tactical_action_bins must be an int >= 2")
        bias = np.asarray(tactical_head_bias, dtype=np.float32)
        if bias.shape != (tactical_action_bins,) or not np.isfinite(bias).all():
            raise ValueError(f"tactical_head_bias must be finite with shape ({tactical_action_bins},)")

        upgraded = type(self)(
            self.obs_dim + tactical_obs_dim,
            (*self.action_nvec, tactical_action_bins),
            hidden_sizes=self.hidden_sizes,
            seed=0,
        )
        # First layer: [core(core_obs_dim), zero(tactical_obs_dim), sensor(obs_dim - core_obs_dim)]
        new_w0 = np.zeros((upgraded.obs_dim, self.weights[0].shape[1]), dtype=np.float32)
        new_w0[:core_obs_dim, :] = self.weights[0][:core_obs_dim, :]
        if self.obs_dim > core_obs_dim:
            new_w0[core_obs_dim + tactical_obs_dim:, :] = self.weights[0][core_obs_dim:, :]
        upgraded.weights[0] = new_w0

        for i in range(1, len(self.weights)):
            upgraded.weights[i] = self.weights[i].copy()
        for i in range(len(self.biases)):
            upgraded.biases[i] = self.biases[i].copy()
            upgraded.ln_gammas[i] = self.ln_gammas[i].copy()
            upgraded.ln_betas[i] = self.ln_betas[i].copy()

        new_actor_w = np.zeros((self.actor_w.shape[0], upgraded.total_logits), dtype=np.float32)
        new_actor_w[:, :self.total_logits] = self.actor_w
        new_actor_b = np.zeros(upgraded.total_logits, dtype=np.float32)
        new_actor_b[:self.total_logits] = self.actor_b
        new_actor_b[self.total_logits:] = bias
        upgraded.actor_w = new_actor_w
        upgraded.actor_b = new_actor_b
        upgraded.value_w = self.value_w.copy()
        upgraded.value_b = self.value_b.copy()
        return upgraded

    @classmethod
    def load_npz(cls, path, *, target_obs_dim=None, target_action_nvec=None,
                 allow_tactical_upgrade=False, core_obs_dim=26,
                 tactical_obs_dim=2, tactical_action_bins=2,
                 tactical_head_bias=(0.0, -4.0)):
        """Load and strictly validate a saved FactorizedMLPPolicy.

        When target_obs_dim / target_action_nvec are supplied, fails closed on
        any mismatch unless allow_tactical_upgrade=True and the checkpoint
        matches the exact Phase 1 -> Phase 2 tactical expansion contract.
        """
        with np.load(Path(path), allow_pickle=False) as data:
            meta = json.loads(str(data["meta_json"].item()))
            if meta.get("version") != FORMAT_VERSION:
                raise ValueError(f"unsupported policy version: {meta.get('version')}")
            policy = cls(
                int(meta["obs_dim"]),
                meta["action_nvec"],
                hidden_sizes=tuple(meta["hidden_sizes"]),
                seed=0,
            )
            for i in range(len(policy.hidden_sizes)):
                for attr, prefix in ((policy.weights, "w"), (policy.biases, "b"),
                                     (policy.ln_gammas, "g"), (policy.ln_betas, "bt")):
                    arr = np.asarray(data[f"{prefix}_{i}"], dtype=np.float32)
                    if arr.shape != attr[i].shape or not np.isfinite(arr).all():
                        raise ValueError(f"invalid tensor {prefix}_{i}")
                    attr[i] = arr.copy()
            for name in ("actor_w", "actor_b", "value_w", "value_b"):
                arr = np.asarray(data[name], dtype=np.float32)
                expected = getattr(policy, name).shape
                if arr.shape != expected or not np.isfinite(arr).all():
                    raise ValueError(f"invalid tensor {name}")
                setattr(policy, name, arr.copy())

        if target_obs_dim is not None or target_action_nvec is not None:
            tgt_obs = policy.obs_dim if target_obs_dim is None else int(target_obs_dim)
            tgt_nvec = (
                policy.action_nvec
                if target_action_nvec is None
                else tuple(int(k) for k in target_action_nvec)
            )
            if (policy.obs_dim, policy.action_nvec) == (tgt_obs, tgt_nvec):
                return policy
            if (allow_tactical_upgrade
                    and policy.obs_dim + tactical_obs_dim == tgt_obs
                    and (*policy.action_nvec, tactical_action_bins) == tgt_nvec):
                return policy.upgrade_for_tactical(
                    core_obs_dim=core_obs_dim,
                    tactical_obs_dim=tactical_obs_dim,
                    tactical_action_bins=tactical_action_bins,
                    tactical_head_bias=tactical_head_bias,
                )
            raise ValueError(
                f"checkpoint shape (obs_dim={policy.obs_dim}, action_nvec={policy.action_nvec}) "
                f"incompatible with target (obs_dim={tgt_obs}, action_nvec={tgt_nvec})"
            )
        return policy
