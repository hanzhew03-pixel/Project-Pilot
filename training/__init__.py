"""Offline RL training arena scaffolding built on tools/headless_arena.

Pure Python + NumPy (no PyTorch or Gymnasium required). Provides standardized
observation/action spaces, egocentric local geometry sensors (D-055), ordered
and D-033 random-order route curricula, D-024/D-025/D-040 anti-exploit speed
retention rewards, single/vectorized headless environments, and offline
benchmarks. Never launches the game client or unauthorized training runs.
"""
from .spaces import ActionCodec, Box, Discrete, MultiDiscrete, PilotAction
from .sensors import LocalGeometrySensor
from .routes import CourseBundle, RouteSpec, Waypoint, make_course, routes_from_angel_city_geometry, sample_ordered_routes
from .rewards import EpisodeMetrics, RewardConfig, RouteReferee
from .env import PilotArenaEnv
from .vec_env import SubprocVecEnv, SyncVecEnv
from .baselines import scripted_pilot_policy
from .policy import FactorizedMLPPolicy
from .rollout import RolloutBuffer
from .gate_guard import (
    D016StopConditions,
    StopDecision,
    StopMonitor,
    TrainingGateError,
    TrainingSignoff,
    assert_training_authorized,
    build_sanitized_report,
)
from .curriculum import (
    AngelCityRouteFactory,
    CurriculumScheduler,
    CurriculumStage,
    DEFAULT_CURRICULUM,
)
from .ppo_core import AdamOptimizer, PPOConfig, PPOUpdater, forward_with_cache, ppo_loss_and_grads
from .bc_core import BCConfig, BCUpdater, bc_loss_and_grads
from .demo_collector import (
    DemoDataset,
    collect_scripted_demos,
    load_demo_npz,
    save_demo_npz,
    verify_bc_to_ppo_checkpoint_handoff,
)
from .movement_metrics import StepRecord, analyze_movement_episode
from .transfer_eval import UNSEEN_BLIND_SUITE, evaluate_transfer_and_forgetting, make_unseen_course

__all__ = [
    "ActionCodec",
    "AdamOptimizer",
    "AngelCityRouteFactory",
    "BCConfig",
    "BCUpdater",
    "Box",
    "CourseBundle",
    "CurriculumScheduler",
    "CurriculumStage",
    "D016StopConditions",
    "DEFAULT_CURRICULUM",
    "DemoDataset",
    "Discrete",
    "EpisodeMetrics",
    "FactorizedMLPPolicy",
    "LocalGeometrySensor",
    "MultiDiscrete",
    "PPOConfig",
    "PPOUpdater",
    "PilotAction",
    "PilotArenaEnv",
    "RewardConfig",
    "RolloutBuffer",
    "RouteReferee",
    "RouteSpec",
    "StepRecord",
    "StopDecision",
    "StopMonitor",
    "SubprocVecEnv",
    "SyncVecEnv",
    "TrainingGateError",
    "TrainingSignoff",
    "UNSEEN_BLIND_SUITE",
    "Waypoint",
    "analyze_movement_episode",
    "assert_training_authorized",
    "bc_loss_and_grads",
    "build_sanitized_report",
    "collect_scripted_demos",
    "evaluate_transfer_and_forgetting",
    "forward_with_cache",
    "load_demo_npz",
    "make_course",
    "make_unseen_course",
    "ppo_loss_and_grads",
    "routes_from_angel_city_geometry",
    "sample_ordered_routes",
    "save_demo_npz",
    "scripted_pilot_policy",
    "verify_bc_to_ppo_checkpoint_handoff",
]
