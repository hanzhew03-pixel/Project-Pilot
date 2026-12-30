"""Offline D-037/D-038 scripted demonstration collector and BC->PPO checkpoint verifier.

Collects verified (obs, action) transitions from deterministic scripted baselines on
synthetic courses (zero game launch, zero unauthorized RL training), supports compact
.npz persistence for local datasets/, and validates lossless .npz checkpoint handoff
from Behavioral Cloning warmstart into PPO.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import numpy as np

from .baselines import scripted_pilot_policy
from .env import PilotArenaEnv
from .policy import FactorizedMLPPolicy
from .routes import make_course


@dataclass(frozen=True)
class DemoDataset:
    """Validated supervised demonstration dataset for Behavioral Cloning warmstart."""

    obs: np.ndarray
    actions: np.ndarray
    obs_dim: int
    action_nvec: tuple
    episodes: tuple

    @property
    def num_transitions(self):
        return int(self.obs.shape[0])


def collect_scripted_demos(
    courses=("flat_sprint", "slide_hurdle", "wall_corridor", "mixed_five_point"),
    *,
    seeds_per_course=2,
    decision_ticks=3,
    enable_sensors=True,
    config_path=None,
    allow_tactical=False,
    use_stim=False,
    require_completed=True,
    max_steps_per_episode=600,
):
    """Roll out deterministic scripted_pilot_policy to gather clean BC demonstrations."""
    if not courses:
        raise ValueError("courses must be non-empty")
    if type(seeds_per_course) is not int or seeds_per_course < 1:
        raise ValueError("seeds_per_course must be a positive int")
    if use_stim and not allow_tactical:
        raise ValueError("use_stim=True requires allow_tactical=True")

    obs_chunks = []
    act_chunks = []
    episodes = []
    obs_dim = None
    action_nvec = None

    for course_name in courses:
        for seed in range(seeds_per_course):
            bundle = make_course(course_name, seed=seed)
            kwargs = dict(
                decision_ticks=decision_ticks,
                enable_sensors=enable_sensors,
                allow_tactical=allow_tactical,
            )
            if config_path is not None:
                kwargs["config_path"] = Path(config_path)
            env = PilotArenaEnv(bundle, **kwargs)
            if obs_dim is None:
                obs_dim = int(env.observation_space.shape[0])
                action_nvec = tuple(int(x) for x in env.action_space.nvec)
            obs, _ = env.reset(seed=seed)
            ep_obs = []
            ep_acts = []
            metrics = None
            for _ in range(max_steps_per_episode):
                raw_act = scripted_pilot_policy(obs, use_stim=use_stim)
                if hasattr(raw_act, "forward"):
                    act = np.asarray(env.action_codec.encode(raw_act), dtype=np.int64)
                else:
                    act = np.asarray(raw_act, dtype=np.int64)
                if act.shape != (len(action_nvec),):
                    raise ValueError(f"unexpected scripted action shape: {act.shape}")
                for head_i, lim in enumerate(action_nvec):
                    if not (0 <= int(act[head_i]) < lim):
                        raise ValueError(f"action head {head_i} out of bounds: {act[head_i]} vs {lim}")
                ep_obs.append(np.asarray(obs, dtype=np.float32))
                ep_acts.append(act)
                obs, _, term, trunc, info = env.step(act)
                if term or trunc:
                    metrics = info["metrics"]
                    break
            completed = bool(metrics is not None and metrics.completed)
            if require_completed and not completed:
                continue
            obs_chunks.append(np.stack(ep_obs, axis=0))
            act_chunks.append(np.stack(ep_acts, axis=0))
            episodes.append({
                "course": str(course_name),
                "seed": int(seed),
                "steps": len(ep_obs),
                "completed": completed,
                "mean_speed_xy": 0.0 if metrics is None else round(float(metrics.mean_speed_xy), 2),
                "wallrun_count": 0 if metrics is None else int(metrics.wallrun_count),
                "slide_count": 0 if metrics is None else int(metrics.slide_count),
            })

    if not obs_chunks:
        raise ValueError("no valid demonstration episodes collected")
    obs_all = np.concatenate(obs_chunks, axis=0).astype(np.float32, copy=False)
    acts_all = np.concatenate(act_chunks, axis=0).astype(np.int64, copy=False)
    if not np.isfinite(obs_all).all():
        raise ValueError("non-finite observation in collected demonstrations")
    return DemoDataset(
        obs=obs_all,
        actions=acts_all,
        obs_dim=obs_dim,
        action_nvec=action_nvec,
        episodes=tuple(episodes),
    )


def save_demo_npz(path, dataset):
    """Persist DemoDataset to a local .npz file (for datasets/ — never commit raw blobs)."""
    if not isinstance(dataset, DemoDataset):
        raise TypeError("dataset must be a DemoDataset")
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out,
        obs=dataset.obs.astype(np.float32),
        actions=dataset.actions.astype(np.int64),
        obs_dim=np.array(dataset.obs_dim, dtype=np.int64),
        action_nvec=np.asarray(dataset.action_nvec, dtype=np.int64),
        episodes_json=np.array(json.dumps(list(dataset.episodes), ensure_ascii=False)),
    )
    return out


def load_demo_npz(path):
    """Load and validate a DemoDataset from a local .npz archive."""
    with np.load(Path(path), allow_pickle=False) as data:
        obs = np.asarray(data["obs"], dtype=np.float32)
        actions = np.asarray(data["actions"], dtype=np.int64)
        obs_dim = int(data["obs_dim"].item())
        action_nvec = tuple(int(x) for x in data["action_nvec"].tolist())
        episodes = tuple(json.loads(str(data["episodes_json"].item())))
    if obs.ndim != 2 or actions.ndim != 2 or obs.shape[0] != actions.shape[0]:
        raise ValueError("corrupted demo dataset shape")
    if obs.shape[1] != obs_dim or actions.shape[1] != len(action_nvec):
        raise ValueError("demo dataset dim mismatch")
    if not np.isfinite(obs).all():
        raise ValueError("non-finite observations in demo archive")
    return DemoDataset(
        obs=obs,
        actions=actions,
        obs_dim=obs_dim,
        action_nvec=action_nvec,
        episodes=episodes,
    )


def verify_bc_to_ppo_checkpoint_handoff(policy, checkpoint_path, sample_obs, *, atol=1e-6):
    """Save policy checkpoint and prove reloaded policy matches logits/values & parameter budget."""
    ckpt = Path(checkpoint_path)
    ckpt.parent.mkdir(parents=True, exist_ok=True)
    policy.save_npz(ckpt)
    reloaded = FactorizedMLPPolicy.load_npz(ckpt)
    if reloaded.parameter_count() != policy.parameter_count():
        raise ValueError("checkpoint parameter count mismatch after reload")
    if tuple(reloaded.action_nvec) != tuple(policy.action_nvec) or reloaded.obs_dim != policy.obs_dim:
        raise ValueError("checkpoint architecture mismatch after reload")
    obs = np.asarray(sample_obs, dtype=np.float32)
    l_orig, v_orig = policy.forward(obs)
    l_rel, v_rel = reloaded.forward(obs)
    if not (np.isfinite(l_rel).all() and np.isfinite(v_rel).all()):
        raise ValueError("reloaded checkpoint produced non-finite outputs")
    max_logit_diff = float(np.max(np.abs(l_orig - l_rel)))
    max_value_diff = float(np.max(np.abs(v_orig - v_rel)))
    if max_logit_diff > atol or max_value_diff > atol:
        raise ValueError(
            f"checkpoint handoff drift exceeded atol={atol}: "
            f"logit={max_logit_diff:.2e}, value={max_value_diff:.2e}"
        )
    return {
        "checkpoint": str(ckpt),
        "parameter_count": reloaded.parameter_count(),
        "max_logit_diff": max_logit_diff,
        "max_value_diff": max_value_diff,
        "verified": True,
    }
