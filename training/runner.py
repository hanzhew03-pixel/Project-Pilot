"""Fail-closed gated PPO experiment runner tying together gate, curriculum, rollout, and D-016 reports.

Strictly enforces training/gate_guard.py (motion-90-v1 + owner & Codex sign-off)
BEFORE collecting a single environment step or applying any gradient update.
Running `python -B -m training.runner --dry-run-check` verifies readiness and
exits blocked without starting training.
"""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import time
import numpy as np

from .curriculum import AngelCityCurriculumPlan, CurriculumScheduler, DEFAULT_CURRICULUM
from .env import PilotArenaEnv
from .eval_harness import evaluate_policy
from .gate_guard import (
    D016StopConditions,
    StopMonitor,
    TrainingGateError,
    TrainingSignoff,
    assert_training_authorized,
    build_sanitized_report,
)
from .policy import FactorizedMLPPolicy
from .ppo_core import PPOConfig, PPOUpdater
from .rollout import RolloutBuffer
from .routes import make_course
from .vec_env import SubprocVecEnv, SyncVecEnv


@dataclass(frozen=True)
class ExperimentSpec:
    """Immutable specification for an authorized offline RL run."""

    experiment_id: str
    revision: str
    seed: int = 0
    num_envs: int = 2
    rollout_horizon: int = 64
    total_env_steps: int = 1024
    eval_every_updates: int = 2
    decision_ticks: int = 3
    enable_sensors: bool = True
    allow_tactical: bool = False
    allow_tactical_upgrade: bool = False
    use_subproc: bool = False
    config_path: str = None
    init_checkpoint: str = None
    blind_eval_suite: tuple = ()
    min_blind_completion_rate: float = None
    hidden_sizes: tuple = (128, 128)
    gamma: float = 0.99
    gae_lambda: float = 0.95
    ppo: PPOConfig = PPOConfig()
    stop_conditions: D016StopConditions = D016StopConditions()


class GatedExperimentRunner:
    """Executes an offline PPO experiment ONLY after passing D-054 + D-016 dual-lock gate."""

    def __init__(self, spec, *, checkpoint_dir=None, curriculum_plan=None):
        if not isinstance(spec, ExperimentSpec):
            raise TypeError("spec must be an ExperimentSpec")
        if curriculum_plan is not None and not isinstance(curriculum_plan, AngelCityCurriculumPlan):
            raise TypeError("curriculum_plan must be an AngelCityCurriculumPlan or None")
        self.spec = spec
        self.checkpoint_dir = None if checkpoint_dir is None else Path(checkpoint_dir)
        self.curriculum_plan = curriculum_plan

    def _resolve_suite(self, raw_suite):
        resolved = []
        for course_item, seed in raw_suite:
            if (self.curriculum_plan is not None
                    and isinstance(course_item, str)
                    and course_item == "angel_city_nav"):
                resolved.append((self.curriculum_plan.resolve_bundle(seed), int(seed)))
            else:
                resolved.append((course_item, int(seed)))
        return tuple(resolved)

    def run(self, gate_payload, signoff):
        """Verify authorization, then execute bounded rollout/update/eval loop with D-016 stops."""
        gate_result = assert_training_authorized(
            gate_payload,
            signoff,
            requested_revision=self.spec.revision,
            requested_env_steps=self.spec.total_env_steps,
            requested_wall_seconds=self.spec.stop_conditions.max_wall_seconds,
        )

        if self.curriculum_plan is not None and self.spec.use_subproc:
            raise TrainingGateError("use_subproc=True is not supported with in-memory AngelCityCurriculumPlan")

        stages = self.curriculum_plan.stages if self.curriculum_plan is not None else DEFAULT_CURRICULUM
        scheduler = CurriculumScheduler(
            stages,
            seed=self.spec.seed,
            require_blind_min_completion=self.spec.min_blind_completion_rate,
        )

        # Fail closed if explicit spec.blind_eval_suite leaks any curriculum train/eval (course, seed).
        if self.spec.blind_eval_suite:
            non_blind = set()
            for st in scheduler.stages:
                for s in (*st.train_seeds, *st.eval_seeds):
                    non_blind.add((st.course_name, int(s)))
            for item, s in self.spec.blind_eval_suite:
                if isinstance(item, str) and (item, int(s)) in non_blind:
                    raise TrainingGateError(
                        f"blind_eval_suite leakage detected: ({item!r}, {int(s)}) overlaps train/eval seeds"
                    )

        def _build_vec_for_stage():
            stage = scheduler.current_stage
            seeds = stage.train_seeds
            env_specs = []
            for i in range(self.spec.num_envs):
                # When promoted past stage 0 with >= 2 envs, reserve last slot for D-026 anti-forgetting replay.
                if scheduler.current_index > 0 and self.spec.num_envs >= 2 and i == self.spec.num_envs - 1:
                    _, r_course, r_seed = scheduler.sample_training_spec()
                    cn, sd = r_course, r_seed
                else:
                    cn, sd = stage.course_name, int(seeds[i % len(seeds)])
                sp = {
                    "course": cn,
                    "course_seed": sd,
                    "decision_ticks": self.spec.decision_ticks,
                    "enable_sensors": self.spec.enable_sensors,
                    "allow_tactical": self.spec.allow_tactical,
                }
                if self.spec.config_path is not None:
                    sp["config_path"] = str(self.spec.config_path)
                env_specs.append(sp)
            if self.spec.use_subproc:
                return SubprocVecEnv(env_specs)
            env_fns = []
            for sp in env_specs:
                def _make(sp=sp):
                    kw = dict(sp)
                    c_seed = kw.pop("course_seed")
                    c_name = kw.pop("course")
                    if self.curriculum_plan is not None and c_name == "angel_city_nav":
                        course_obj = self.curriculum_plan.resolve_bundle(c_seed)
                    else:
                        course_obj = make_course(c_name, seed=c_seed)
                    return PilotArenaEnv(course_obj, **kw)
                env_fns.append(_make)
            return SyncVecEnv(env_fns)

        vec = _build_vec_for_stage()
        tactical_upgraded_from_phase1 = False
        target_obs_dim = int(vec.observation_space.shape[0])
        target_nvec = tuple(int(x) for x in vec.action_space.nvec)
        if self.spec.init_checkpoint is not None:
            can_upgrade = bool(self.spec.allow_tactical_upgrade and self.spec.allow_tactical)
            try:
                raw_policy = FactorizedMLPPolicy.load_npz(Path(self.spec.init_checkpoint))
            except ValueError as exc:
                vec.close()
                raise TrainingGateError("init_checkpoint failed validation") from exc
            if (raw_policy.obs_dim, raw_policy.action_nvec) == (target_obs_dim, target_nvec):
                policy = raw_policy
            elif (can_upgrade
                    and raw_policy.obs_dim + 2 == target_obs_dim
                    and (*raw_policy.action_nvec, 2) == target_nvec):
                policy = raw_policy.upgrade_for_tactical()
                tactical_upgraded_from_phase1 = True
            else:
                vec.close()
                raise TrainingGateError("init_checkpoint observation/action dimensions do not match env")
        else:
            policy = FactorizedMLPPolicy(
                target_obs_dim,
                target_nvec,
                hidden_sizes=self.spec.hidden_sizes,
                seed=self.spec.seed,
            )
        if policy.parameter_count() > 100_000_000:
            vec.close()
            raise TrainingGateError("policy exceeds D-023 100M parameter budget")

        buf = RolloutBuffer(
            horizon=self.spec.rollout_horizon,
            num_envs=self.spec.num_envs,
            obs_dim=vec.observation_space.shape[0],
            action_dim=len(vec.action_space.nvec),
        )
        updater = PPOUpdater(policy, self.spec.ppo, seed=self.spec.seed)
        stop_cond = D016StopConditions(
            max_env_steps=min(self.spec.total_env_steps, self.spec.stop_conditions.max_env_steps),
            max_wall_seconds=min(signoff.max_wall_seconds, self.spec.stop_conditions.max_wall_seconds),
            max_approx_kl=self.spec.stop_conditions.max_approx_kl,
            min_entropy=self.spec.stop_conditions.min_entropy,
            max_grad_norm=self.spec.stop_conditions.max_grad_norm,
            max_regression_windows=self.spec.stop_conditions.max_regression_windows,
            completion_drop_tolerance=self.spec.stop_conditions.completion_drop_tolerance,
        )
        monitor = StopMonitor(stop_cond)

        rng = np.random.default_rng(self.spec.seed)
        obs, _ = vec.reset(seed=self.spec.seed)
        env_steps = 0
        updates = 0
        stage_promotions = 0
        t_start = time.perf_counter()
        last_update_stats = {}
        last_eval = None
        last_blind_eval = None
        best_eval_key = None
        best_eval_summary = None
        best_checkpoint_saved = False
        stop_reason = "completed"

        def _policy_is_finite():
            for arr in (*policy.weights, *policy.biases, *policy.ln_gammas, *policy.ln_betas,
                        policy.actor_w, policy.actor_b, policy.value_w, policy.value_b):
                if not np.isfinite(arr).all():
                    return False
            return True

        try:
            while env_steps < stop_cond.max_env_steps:
                updater.set_progress(env_steps / max(float(stop_cond.max_env_steps), 1.0))
                buf.reset()
                steps_this_rollout = min(
                    self.spec.rollout_horizon,
                    max(1, (stop_cond.max_env_steps - env_steps + self.spec.num_envs - 1) // self.spec.num_envs),
                )
                for _ in range(steps_this_rollout):
                    acts, lps, vals = policy.act_batch(obs, rng=rng, deterministic=False)
                    next_obs, rews, terms, truncs, _ = vec.step(acts)
                    dones = np.logical_or(terms, truncs)
                    buf.add(obs, acts, lps, rews, dones, vals)
                    obs = next_obs
                    env_steps += self.spec.num_envs

                _, last_vals = policy.forward(obs)
                buf.compute_gae(last_vals, gamma=self.spec.gamma, lam=self.spec.gae_lambda)
                last_update_stats = updater.update(buf)
                updates += 1

                wall_s = time.perf_counter() - t_start
                dec = monitor.check_update(env_steps=env_steps, wall_seconds=wall_s, metrics=last_update_stats)
                if dec.should_stop:
                    stop_reason = dec.reason
                    break

                if self.spec.eval_every_updates > 0 and updates % self.spec.eval_every_updates == 0:
                    last_eval = evaluate_policy(
                        lambda o: policy.act(o, deterministic=True)[0],
                        label=f"{self.spec.experiment_id}_u{updates}",
                        is_scripted_baseline=False,
                        suite=self._resolve_suite(scheduler.eval_suite(include_prior=False)),
                        decision_ticks=self.spec.decision_ticks,
                        enable_sensors=self.spec.enable_sensors,
                        parameter_count=policy.parameter_count(),
                        config_path=self.spec.config_path,
                        allow_tactical=self.spec.allow_tactical,
                    )
                    edec = monitor.check_eval(env_steps=env_steps, completion_rate=last_eval["completion_rate"])
                    # D-029/D-016: preserve best known-good checkpoint before any future regression or anomaly.
                    ev_key = (
                        float(last_eval["completion_rate"]),
                        -float(last_eval.get("mean_penalized_time_s", 1e9)),
                        float(last_eval.get("mean_speed_xy", 0.0)),
                    )
                    if (best_eval_key is None or ev_key > best_eval_key) and _policy_is_finite():
                        best_eval_key = ev_key
                        best_eval_summary = {
                            "update": updates,
                            "env_steps": env_steps,
                            "completion_rate": float(last_eval["completion_rate"]),
                            "mean_penalized_time_s": last_eval.get("mean_penalized_time_s"),
                            "mean_speed_xy": last_eval.get("mean_speed_xy"),
                        }
                        if self.checkpoint_dir is not None:
                            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
                            policy.save_npz(self.checkpoint_dir / f"{self.spec.experiment_id}_best.npz")
                            best_checkpoint_saved = True
                    if edec.should_stop:
                        stop_reason = edec.reason
                        break
                    blind_rate = None
                    active_blind_suite = self._resolve_suite(
                        self.spec.blind_eval_suite or scheduler.blind_eval_suite(include_prior=False)
                    )
                    if active_blind_suite:
                        last_blind_eval = evaluate_policy(
                            lambda o: policy.act(o, deterministic=True)[0],
                            label=f"{self.spec.experiment_id}_u{updates}_blind",
                            is_scripted_baseline=False,
                            suite=active_blind_suite,
                            decision_ticks=self.spec.decision_ticks,
                            enable_sensors=self.spec.enable_sensors,
                            parameter_count=policy.parameter_count(),
                            config_path=self.spec.config_path,
                            allow_tactical=self.spec.allow_tactical,
                        )
                        blind_rate = last_blind_eval["completion_rate"]
                    if scheduler.maybe_promote(
                        completion_rate=last_eval["completion_rate"],
                        mean_speed_xy=last_eval["mean_speed_xy"],
                        blind_completion_rate=blind_rate,
                    ):
                        stage_promotions += 1
                        vec.close()
                        vec = _build_vec_for_stage()
                        obs, _ = vec.reset(seed=self.spec.seed + stage_promotions * 1000)
        finally:
            vec.close()

        checkpoint_saved = False
        latest_finite = _policy_is_finite()
        if self.checkpoint_dir is not None and latest_finite:
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
            policy.save_npz(self.checkpoint_dir / f"{self.spec.experiment_id}_latest.npz")
            checkpoint_saved = True

        key_metrics = {
            "updates": updates,
            "stop_reason": stop_reason,
            "parameter_count": policy.parameter_count(),
            "stage_reached": scheduler.current_stage.name,
            "stage_promotions": stage_promotions,
            "warmstarted_from_checkpoint": self.spec.init_checkpoint is not None,
            "tactical_upgraded_from_phase1": tactical_upgraded_from_phase1,
            "use_subproc": bool(self.spec.use_subproc),
            "best_checkpoint_saved": best_checkpoint_saved,
            "latest_weights_finite": latest_finite,
            "best_eval": best_eval_summary,
            "gate_joint_passes": gate_result["joint_passes"],
            "last_update": last_update_stats,
            "last_eval_completion_rate": None if last_eval is None else last_eval["completion_rate"],
            "last_blind_eval_completion_rate": None if last_blind_eval is None else last_blind_eval["completion_rate"],
            "last_eval_p95_ms": None if last_eval is None else last_eval["inference_p95_ms"],
        }
        report = build_sanitized_report(
            experiment_id=self.spec.experiment_id,
            revision=self.spec.revision,
            seed=self.spec.seed,
            env_steps=env_steps,
            config_diff={
                "num_envs": self.spec.num_envs,
                "rollout_horizon": self.spec.rollout_horizon,
                "learning_rate": self.spec.ppo.learning_rate,
                "lr_end_scale": self.spec.ppo.lr_end_scale,
                "clip_eps": self.spec.ppo.clip_eps,
                "value_clip_eps": self.spec.ppo.value_clip_eps,
                "allow_tactical": bool(self.spec.allow_tactical),
                "config_name": None if self.spec.config_path is None else Path(self.spec.config_path).name,
            },
            key_metrics=key_metrics,
            first_anomaly=monitor.first_anomaly,
            repro_command=f"python -B -m training.eval_harness --seed {self.spec.seed}",
        )
        return {
            "report": report,
            "checkpoint_saved": checkpoint_saved,
            "best_checkpoint_saved": best_checkpoint_saved,
            "policy": policy,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run-check", action="store_true", help="Verify offline config & gate status without training")
    args = parser.parse_args(argv)
    if args.dry_run_check:
        probe = SyncVecEnv([lambda: PilotArenaEnv("flat_sprint", decision_ticks=3, enable_sensors=True)])
        try:
            pol = FactorizedMLPPolicy(probe.observation_space.shape[0], probe.action_space.nvec, seed=0)
            out = {
                "status": "blocked_pending_motion_90_v1_and_signoff",
                "obs_dim": int(probe.observation_space.shape[0]),
                "action_nvec": [int(x) for x in probe.action_space.nvec],
                "parameter_count": pol.parameter_count(),
                "d023_budget_ok": pol.parameter_count() <= 100_000_000,
                "curriculum_stages": [s.name for s in DEFAULT_CURRICULUM],
            }
        finally:
            probe.close()
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 2
    print('{"status":"blocked","reason":"explicit_gate_payload_and_signoff_required"}')
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
