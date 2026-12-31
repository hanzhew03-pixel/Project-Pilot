"""D-026 staged movement curriculum and Angel City offline route factory.

Provides deterministic progression from basic sprinting to low-soffit slides,
single wallruns, double-wall transfers, and D-033 random-order 5-point routes,
with anti-forgetting replay mixing and strict train/eval seed separation.
"""
from dataclasses import dataclass
import math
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
    blind_eval_seeds: tuple = ()
    min_blind_completion_rate: float = None

    def __post_init__(self):
        if not self.train_seeds or not self.eval_seeds:
            raise ValueError("train_seeds and eval_seeds must be non-empty")
        overlap = set(self.train_seeds).intersection(self.eval_seeds)
        if overlap:
            raise ValueError(f"train/eval seed leakage detected in stage {self.name}: {sorted(overlap)}")
        if self.blind_eval_seeds:
            bset = set(self.blind_eval_seeds)
            leak_train = bset.intersection(self.train_seeds)
            leak_eval = bset.intersection(self.eval_seeds)
            if leak_train or leak_eval:
                raise ValueError(
                    f"blind_eval_seeds leakage detected in stage {self.name}: "
                    f"train={sorted(leak_train)}, eval={sorted(leak_eval)}"
                )
        if not (0.0 < self.min_completion_rate <= 1.0):
            raise ValueError("min_completion_rate must be in (0, 1]")
        if self.min_blind_completion_rate is not None:
            if not (0.0 < float(self.min_blind_completion_rate) <= 1.0):
                raise ValueError("min_blind_completion_rate must be in (0, 1]")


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

    def __init__(self, stages=DEFAULT_CURRICULUM, *, replay_ratio=0.25, seed=0,
                 require_blind_min_completion=None):
        stages = tuple(stages)
        if not stages:
            raise ValueError("stages must be non-empty")
        if not (0.0 <= replay_ratio < 1.0):
            raise ValueError("replay_ratio must be in [0, 1)")
        if require_blind_min_completion is not None:
            if not (0.0 < float(require_blind_min_completion) <= 1.0):
                raise ValueError("require_blind_min_completion must be in (0, 1]")
        self.stages = stages
        self.replay_ratio = float(replay_ratio)
        self.require_blind_min_completion = (
            None if require_blind_min_completion is None else float(require_blind_min_completion)
        )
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

    def blind_eval_suite(self, *, include_prior=False):
        """Return paired (course_name, seed) list for held-out blind evaluation seeds."""
        indices = range(self.current_index + 1) if include_prior else (self.current_index,)
        suite = []
        for idx in indices:
            st = self.stages[idx]
            for s in st.blind_eval_seeds:
                suite.append((st.course_name, int(s)))
        return tuple(suite)

    def maybe_promote(self, *, completion_rate, mean_speed_xy, blind_completion_rate=None):
        """Promote to the next stage when current-stage eval (and optional blind) thresholds are met."""
        if self.is_final_stage:
            return False
        comp = float(completion_rate)
        spd = float(mean_speed_xy)
        if not (math.isfinite(comp) and math.isfinite(spd)):
            return False
        st = self.current_stage
        blind_floors = [
            f for f in (st.min_blind_completion_rate, self.require_blind_min_completion)
            if f is not None
        ]
        if blind_floors:
            if blind_completion_rate is None:
                return False
            blind_val = float(blind_completion_rate)
            if not math.isfinite(blind_val) or blind_val < max(float(f) for f in blind_floors):
                return False
        if comp >= st.min_completion_rate and spd >= st.min_mean_speed_xy:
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


@dataclass(frozen=True)
class AngelCityCurriculumPlan:
    """Opt-in curriculum plan pairing staged specs with real Angel City CourseBundles."""

    stages: tuple
    factory: AngelCityRouteFactory
    train_bundles: tuple
    eval_suite: tuple
    blind_eval_suite: tuple
    train_suite: tuple = ()

    def resolve_bundle(self, seed):
        """Return deterministic CourseBundle for a seed across train/eval/blind suites."""
        s_int = int(seed)
        for suite in (self.train_suite, self.eval_suite, self.blind_eval_suite):
            for bundle, s in suite:
                if int(s) == s_int:
                    return bundle
        raise ValueError(f"seed {seed!r} not found in AngelCityCurriculumPlan")


def build_angel_city_curriculum(
    geo,
    *,
    clip_mode=None,
    count=4,
    train_seeds=(1000, 1001, 1002, 1003),
    eval_seeds=(9000, 9001),
    blind_eval_seeds=(9500, 9501),
    min_sep=220.0,
    time_limit=45.0,
    num_orders=1,
    min_completion_rate=0.80,
    min_blind_completion_rate=0.75,
    min_mean_speed_xy=200.0,
    include_synthetic_stages=True,
):
    """Build an opt-in offline curriculum extending DEFAULT_CURRICULUM with Angel City geometry.

    Leaves DEFAULT_CURRICULUM untouched while enforcing strict disjointness
    across Angel City train, eval, and held-out blind evaluation seeds.
    """
    t_seeds = tuple(int(s) for s in train_seeds)
    e_seeds = tuple(int(s) for s in eval_seeds)
    b_seeds = tuple(int(s) for s in blind_eval_seeds)
    if not b_seeds:
        raise ValueError("blind_eval_seeds must be non-empty")

    factory = AngelCityRouteFactory(
        geo,
        clip_mode=clip_mode,
        count=count,
        train_seeds=t_seeds,
        eval_seeds=e_seeds,
        min_sep=min_sep,
        time_limit=time_limit,
    )
    stage_id = len(DEFAULT_CURRICULUM) if include_synthetic_stages else 0
    ac_stage = CurriculumStage(
        stage_id=stage_id,
        name="angel_city_nav",
        course_name="angel_city_nav",
        train_seeds=t_seeds,
        eval_seeds=e_seeds,
        blind_eval_seeds=b_seeds,
        min_completion_rate=min_completion_rate,
        min_blind_completion_rate=min_blind_completion_rate,
        min_mean_speed_xy=min_mean_speed_xy,
        description="Offline real Angel City geometry navigation with held-out blind evaluation seeds.",
    )

    train_suite = []
    for s in t_seeds:
        for route in routes_from_angel_city_geometry(
            geo, count=count, seed=s, num_orders=num_orders, min_sep=min_sep, time_limit=time_limit
        ):
            train_suite.append((CourseBundle(geo, route, clip_mode=clip_mode), s))
    train_bundles = tuple(b for b, _ in train_suite)
    eval_suite = []
    for s in e_seeds:
        for route in routes_from_angel_city_geometry(
            geo, count=count, seed=s, num_orders=num_orders, min_sep=min_sep, time_limit=time_limit
        ):
            eval_suite.append((CourseBundle(geo, route, clip_mode=clip_mode), s))
    blind_suite = []
    for s in b_seeds:
        for route in routes_from_angel_city_geometry(
            geo, count=count, seed=s, num_orders=num_orders, min_sep=min_sep, time_limit=time_limit
        ):
            blind_suite.append((CourseBundle(geo, route, clip_mode=clip_mode), s))

    stages = (*DEFAULT_CURRICULUM, ac_stage) if include_synthetic_stages else (ac_stage,)
    return AngelCityCurriculumPlan(
        stages=stages,
        factory=factory,
        train_bundles=train_bundles,
        eval_suite=tuple(eval_suite),
        blind_eval_suite=tuple(blind_suite),
        train_suite=tuple(train_suite),
    )
