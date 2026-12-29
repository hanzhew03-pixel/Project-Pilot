"""Pre-training motion-90-v1 gate enforcement and D-016 stop-condition monitor.

Implements Project Pilot governance boundaries in code:
- D-044 / D-054 (docs/MOTION_GATE.md): blocks any real/large training launch
  unless tools.motion_gate.evaluate() returns 'eligible_for_review' on 46
  independent held-out sessions AND explicit owner + Codex sign-off is present.
- Never auto-launches training solely from motion_gate exit code 0.
- D-016: monitors every update for NaN/Inf, KL divergence explosion, entropy
  collapse, sustained performance regression, or budget exhaustion, and emits
  sanitized summary payloads free of local paths or credentials.
"""
from dataclasses import dataclass, field
import math
from pathlib import Path
import re
import sys

_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import motion_gate  # noqa: E402


class TrainingGateError(RuntimeError):
    """Raised whenever pre-training authorization or D-054 gate checks fail."""


_ID_RE = re.compile(r"^[a-z0-9._-]{1,64}$")


@dataclass(frozen=True)
class TrainingSignoff:
    """Explicit human owner + Codex authorization record separate from motion_gate."""

    approved_revision: str
    owner_approved: bool
    codex_approved: bool
    experiment_id: str
    seed: int
    baseline_label: str
    max_env_steps: int
    max_wall_seconds: float

    def validate(self):
        if not isinstance(self.approved_revision, str) or not _ID_RE.fullmatch(self.approved_revision):
            raise TrainingGateError("invalid approved_revision identifier")
        if not isinstance(self.experiment_id, str) or not _ID_RE.fullmatch(self.experiment_id):
            raise TrainingGateError("invalid experiment_id identifier")
        if type(self.owner_approved) is not bool or not self.owner_approved:
            raise TrainingGateError("owner_approved must be explicitly True")
        if type(self.codex_approved) is not bool or not self.codex_approved:
            raise TrainingGateError("codex_approved must be explicitly True")
        if type(self.seed) is not int:
            raise TrainingGateError("seed must be an integer")
        if not isinstance(self.baseline_label, str) or not self.baseline_label.strip():
            raise TrainingGateError("baseline_label must be a non-empty string")
        if type(self.max_env_steps) is not int or self.max_env_steps <= 0:
            raise TrainingGateError("max_env_steps must be a positive integer")
        if not isinstance(self.max_wall_seconds, (int, float)) or not math.isfinite(self.max_wall_seconds) or self.max_wall_seconds <= 0:
            raise TrainingGateError("max_wall_seconds must be positive finite")


def assert_training_authorized(gate_payload, signoff, *, requested_revision,
                               requested_env_steps, requested_wall_seconds=None):
    """Fail-closed check combining motion-90-v1 gate evaluation + explicit sign-off.

    Returns the verified motion_gate result dict if and only if BOTH the 46-session
    held-out gate qualifies AND explicit owner/Codex sign-off matches revision & budget.
    """
    if not isinstance(signoff, TrainingSignoff):
        raise TrainingGateError("signoff must be a TrainingSignoff instance")
    signoff.validate()

    if not isinstance(gate_payload, dict) or set(gate_payload) != {"manifest", "rows"}:
        raise TrainingGateError("gate_payload must contain exact keys {'manifest', 'rows'}")
    try:
        gate_result = motion_gate.evaluate(gate_payload["manifest"], gate_payload["rows"])
    except (ValueError, TypeError) as exc:
        raise TrainingGateError(f"motion-90-v1 evidence rejected: {exc}") from exc

    if gate_result.get("status") != "eligible_for_review":
        raise TrainingGateError(
            f"motion-90-v1 gate blocked: observed={gate_result.get('observed')}/"
            f"{gate_result.get('required')}, joint_passes={gate_result.get('joint_passes')}, "
            f"lower95={gate_result.get('joint_lower95'):.4f}, "
            f"below_min={gate_result.get('below_mean_minimum')}"
        )

    manifest_rev = gate_payload["manifest"]["revision"]
    if requested_revision != manifest_rev or signoff.approved_revision != manifest_rev:
        raise TrainingGateError(
            f"revision mismatch: gate={manifest_rev!r}, signoff={signoff.approved_revision!r}, "
            f"requested={requested_revision!r}"
        )
    if type(requested_env_steps) is not int or requested_env_steps <= 0:
        raise TrainingGateError("requested_env_steps must be a positive int")
    if requested_env_steps > signoff.max_env_steps:
        raise TrainingGateError(
            f"requested_env_steps ({requested_env_steps}) exceeds signed cap ({signoff.max_env_steps})"
        )
    if requested_wall_seconds is not None and requested_wall_seconds > signoff.max_wall_seconds:
        raise TrainingGateError(
            f"requested_wall_seconds ({requested_wall_seconds}) exceeds signed cap ({signoff.max_wall_seconds})"
        )
    return gate_result


@dataclass(frozen=True)
class D016StopConditions:
    """Automatic D-016 anomaly and budget stop thresholds."""

    max_env_steps: int = 100_000
    max_wall_seconds: float = 1800.0
    max_approx_kl: float = 0.15
    min_entropy: float = 0.05
    max_grad_norm: float = 1000.0
    max_regression_windows: int = 3
    completion_drop_tolerance: float = 0.15


@dataclass
class StopDecision:
    should_stop: bool
    reason: str
    is_anomaly: bool
    step: int
    details: dict = field(default_factory=dict)


class StopMonitor:
    """Stateful D-016 runtime stop-condition checker."""

    def __init__(self, conditions=None):
        self.cond = conditions or D016StopConditions()
        self.best_completion_rate = None
        self.regression_streak = 0
        self.first_anomaly = None

    def check_update(self, *, env_steps, wall_seconds, metrics):
        """Check PPO update diagnostics for non-finite values, KL spikes, or budget."""
        for key in ("policy_loss", "value_loss", "entropy", "approx_kl", "grad_norm"):
            val = metrics.get(key)
            if val is None or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                return self._record_anomaly(
                    "non_finite_metric", env_steps, {"metric": key, "value": repr(val)}
                )
        if float(metrics["approx_kl"]) > self.cond.max_approx_kl:
            return self._record_anomaly(
                "kl_divergence_spike", env_steps,
                {"approx_kl": float(metrics["approx_kl"]), "limit": self.cond.max_approx_kl},
            )
        if float(metrics["entropy"]) < self.cond.min_entropy:
            return self._record_anomaly(
                "entropy_collapse", env_steps,
                {"entropy": float(metrics["entropy"]), "limit": self.cond.min_entropy},
            )
        if float(metrics["grad_norm"]) > self.cond.max_grad_norm:
            return self._record_anomaly(
                "gradient_explosion", env_steps,
                {"grad_norm": float(metrics["grad_norm"]), "limit": self.cond.max_grad_norm},
            )
        if env_steps >= self.cond.max_env_steps:
            return StopDecision(True, "env_step_budget_reached", False, env_steps, {"env_steps": env_steps})
        if wall_seconds >= self.cond.max_wall_seconds:
            return StopDecision(True, "wall_time_budget_reached", False, env_steps, {"wall_seconds": round(wall_seconds, 2)})
        return StopDecision(False, "continue", False, env_steps, {})

    def check_eval(self, *, env_steps, completion_rate):
        """Track paired eval completion rate for sustained regression."""
        rate = float(completion_rate)
        if not math.isfinite(rate) or rate < 0.0 or rate > 1.0:
            return self._record_anomaly("invalid_eval_rate", env_steps, {"completion_rate": repr(completion_rate)})
        if self.best_completion_rate is None or rate >= self.best_completion_rate:
            self.best_completion_rate = rate
            self.regression_streak = 0
            return StopDecision(False, "continue", False, env_steps, {"best_completion_rate": rate})
        if self.best_completion_rate - rate > self.cond.completion_drop_tolerance:
            self.regression_streak += 1
            if self.regression_streak >= self.cond.max_regression_windows:
                return self._record_anomaly(
                    "performance_regression", env_steps,
                    {
                        "best_completion_rate": self.best_completion_rate,
                        "current_completion_rate": rate,
                        "streak": self.regression_streak,
                    },
                )
        else:
            self.regression_streak = 0
        return StopDecision(False, "continue", False, env_steps, {"regression_streak": self.regression_streak})

    def _record_anomaly(self, reason, step, details):
        decision = StopDecision(True, reason, True, int(step), dict(details))
        if self.first_anomaly is None:
            self.first_anomaly = {
                "reason": reason,
                "step": int(step),
                "details": dict(details),
            }
        return decision


def build_sanitized_report(*, experiment_id, revision, seed, env_steps, config_diff,
                           key_metrics, first_anomaly=None, repro_command=""):
    """Build a D-016 sanitized summary suitable for GitHub mailbox exchange."""
    if not isinstance(experiment_id, str) or not _ID_RE.fullmatch(experiment_id):
        raise ValueError("experiment_id must match [a-z0-9._-]{1,64}")
    if not isinstance(revision, str) or not _ID_RE.fullmatch(revision):
        raise ValueError("revision must match [a-z0-9._-]{1,64}")
    return {
        "schema": "project-pilot-d016-report-v1",
        "experiment_id": experiment_id,
        "revision": revision,
        "seed": int(seed),
        "env_steps": int(env_steps),
        "config_diff": dict(config_diff),
        "key_metrics": dict(key_metrics),
        "first_anomaly": None if first_anomaly is None else dict(first_anomaly),
        "repro_command": str(repro_command),
    }
