"""D-026 staged movement curriculum and Angel City offline route factory.

Provides deterministic progression from basic sprinting to low-soffit slides,
single wallruns, double-wall transfers, and D-033 random-order 5-point routes,
with anti-forgetting replay mixing and strict train/eval seed separation.
"""
from dataclasses import dataclass
import numpy as np

from .routes import CourseBundle, make_course, routes_from_angel_city_geometry


@dataclass(frozen=True)
class CurriculumStage:
    """Definition of one D-026 movement curriculum stage."""

    stage_id: int
    name: str
    course_name: str
    train_seeds: tuple
    eval_seeds: tuple
    min_completion_rate: float = 0.85
    min_mean_speed_xy: float = 180.0
    description: str = ""

    def __post_init__(self):
        if not self.train_seeds or not self.eval_seeds:
            raise ValueError("train_seeds and eval_seeds must be non-empty")
        overlap = set(self.train_seeds).intersection(self.eval_seeds)
        if overlap:
            raise ValueError(f"train/eval seed leakage detected in stage {self.name}: {sorted(overlap)}")
        if not (0.0 < self.min_completion_rate <= 1.0):
            raise ValueError("min_completion_rate must be in (0, 1]")


DEFAULT_CURRICULUM = (
    CurriculumStage(
        stage_id=0,
        name="sprint_basics",
        course_name="flat_sprint",
        train_seeds=(100, 101, 102, 103),
        eval_seeds=(0, 1),
        min_completion_rate=0.95,
        min_mean_speed_xy=220.0,
        description="Flat ground sprint acceleration, yaw alignment, continuous waypoint crossing.",
    ),
    CurriculumStage(
        stage_id=1,
        name="slide_and_hurdle",
        course_name="slide_hurdle",
        train_seeds=(200, 201, 202, 203),
        eval_seeds=(10, 11),
        min_completion_rate=0.90,
        min_mean_speed_xy=200.0,
        description="Crouch/slide under 54 HU low soffit followed by jump over 28 HU hurdle.",
    ),
    CurriculumStage(
        stage_id=2,
        name="wallrun_single",
        course_name="wall_corridor",
        train_seeds=(300, 301, 302, 303),
        eval_seeds=(20, 21),
        min_completion_rate=0.85,
        min_mean_speed_xy=220.0,
        description="Attach to runnable side wall across 520 HU chasm and wall-kick onto landing pad.",
    ),
    CurriculumStage(
        stage_id=3,
        name="wallrun_chain",
        course_name="double_wall",
        train_seeds=(400, 401, 402, 403),
        eval_seeds=(30, 31),
        min_completion_rate=0.80,
        min_mean_speed_xy=220.0,
        description="Alternating left-to-right wallrun transfer across 680 HU gap.",
    ),
    CurriculumStage(
        stage_id=4,
        name="d033_generalization",
        course_name="mixed_five_point",
        train_seeds=(500, 501, 502, 503, 504, 505, 506, 507),
        eval_seeds=(11, 23, 37, 53),
        min_completion_rate=0.85,
        min_mean_speed_xy=210.0,
        description="D-033 random-order 5-point courtyard navigation with unseen evaluation permutations.",
    ),
)


class CurriculumScheduler:
    """Deterministic staged curriculum with anti-forgetting replay mix."""

    def __init__(self, stages=DEFAULT_CURRICULUM, *, replay_ratio=0.25, seed=0):
        stages = tuple(stages)
        if not stages:
            raise ValueError("stages must be non-empty")
        if not (0.0 <= replay_ratio < 1.0):
            raise ValueError("replay_ratio must be in [0, 1)")
        self.stages = stages
        self.replay_ratio = float(replay_ratio)
        self.current_index = 0
        self.rng = np.random.default_rng(seed)

    @property
    def current_stage(self):
        return self.stages[self.current_index]

    @property
    def is_final_stage(self):
        return self.current_index >= len(self.stages) - 1

    def sample_training_spec(self):
        """Return (stage, course_name, seed) using current stage + earlier replay mix."""
        if self.current_index > 0 and float(self.rng.random()) < self.replay_ratio:
            idx = int(self.rng.integers(0, self.current_index))
        else:
            idx = self.current_index
        stage = self.stages[idx]
        s = int(stage.train_seeds[int(self.rng.integers(0, len(stage.train_seeds)))])
        return stage, stage.course_name, s

    def sample_training_course(self):
        """Instantiate a CourseBundle for the sampled training stage and seed."""
        _, course_name, seed = self.sample_training_spec()
        return make_course(course_name, seed=seed)

    def eval_suite(self, *, include_prior=True):
        """Return paired (course_name, seed) list for the active stage (and optionally prior stages)."""
        indices = range(self.current_index + 1) if include_prior else (self.current_index,)
        suite = []
        for idx in indices:
            st = self.stages[idx]
            for s in st.eval_seeds:
                suite.append((st.course_name, int(s)))
        return tuple(suite)

    def maybe_promote(self, *, completion_rate, mean_speed_xy):
        """Promote to the next stage when current-stage eval thresholds are met."""
        if self.is_final_stage:
            return False
        st = self.current_stage
        if float(completion_rate) >= st.min_completion_rate and float(mean_speed_xy) >= st.min_mean_speed_xy:
            self.current_index += 1
            return True
        return False


class AngelCityRouteFactory:
    """Offline factory building train/eval CourseBundles on unpacked Angel City Geometry."""

    def __init__(self, geo, *, clip_mode=None, count=4, train_seeds=(1000, 1001, 1002, 1003),
                 eval_seeds=(9000, 9001), min_sep=220.0, time_limit=45.0):
        if clip_mode is not None and clip_mode not in getattr(geo, "layers", {}):
            raise ValueError(f"clip_mode {clip_mode!r} not in geometry layers")
        if set(train_seeds).intersection(eval_seeds):
            raise ValueError("train_seeds and eval_seeds must be disjoint")
        self.geo = geo
        self.clip_mode = clip_mode
        self.count = int(count)
        self.train_seeds = tuple(int(s) for s in train_seeds)
        self.eval_seeds = tuple(int(s) for s in eval_seeds)
        self.min_sep = float(min_sep)
        self.time_limit = float(time_limit)

    def build_split(self, split="train", *, num_orders=2):
        """Return deterministic list of CourseBundles for 'train' or 'eval'."""
        if split == "train":
            seeds = self.train_seeds
        elif split == "eval":
            seeds = self.eval_seeds
        else:
            raise ValueError("split must be 'train' or 'eval'")
        bundles = []
        for s in seeds:
            routes = routes_from_angel_city_geometry(
                self.geo,
                count=self.count,
                seed=s,
                num_orders=num_orders,
                min_sep=self.min_sep,
                time_limit=self.time_limit,
            )
            for route in routes:
                bundles.append(CourseBundle(self.geo, route, clip_mode=self.clip_mode))
        return bundles
