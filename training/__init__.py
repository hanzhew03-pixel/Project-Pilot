"""Offline RL training arena scaffolding built on tools/headless_arena.

Pure Python + NumPy (no PyTorch or Gymnasium required). Provides standardized
observation/action spaces, egocentric local geometry sensors (D-055), ordered
and D-033 random-order route curricula, D-024/D-025/D-040 anti-exploit speed
retention rewards, single/vectorized headless environments, and offline
benchmarks. Never launches the game client or unauthorized training runs.
"""
from .spaces import ActionCodec, Box, Discrete, MultiDiscrete, PilotAction
from .sensors import LocalGeometrySensor
from .routes import CourseBundle, RouteSpec, Waypoint, make_course, sample_ordered_routes
from .rewards import EpisodeMetrics, RewardConfig, RouteReferee
from .env import PilotArenaEnv
from .vec_env import SubprocVecEnv, SyncVecEnv
from .baselines import scripted_pilot_policy
from .policy import FactorizedMLPPolicy
from .rollout import RolloutBuffer

__all__ = [
    "ActionCodec",
    "Box",
    "CourseBundle",
    "Discrete",
    "EpisodeMetrics",
    "FactorizedMLPPolicy",
    "LocalGeometrySensor",
    "MultiDiscrete",
    "PilotAction",
    "PilotArenaEnv",
    "RewardConfig",
    "RolloutBuffer",
    "RouteReferee",
    "RouteSpec",
    "SubprocVecEnv",
    "SyncVecEnv",
    "Waypoint",
    "make_course",
    "sample_ordered_routes",
    "scripted_pilot_policy",
]
