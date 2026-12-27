"""原创街区的离线身法环境。规则是待实测的假设，不能作游戏参数真值。"""
from dataclasses import dataclass, replace
from math import cos, dist, exp, hypot, radians, sin

from tools.pilot_sim import (
    Action, Batch, Course, DT, GRAVITY, HZ, Lane, RUN_SPEED, State, TAKEOFF,
    Vec, _blocked, _move, _supported, _vec, free_flight,
)
from tools.route_course import draw_orders, evaluate

# 街心低棚和路障，北侧错层屋顶，南侧长墙、天桥和外环。
BLOCKS = (
    ((-200, -500, -40), (2100, 500, 0)),
    ((310, -65, 44), (455, 65, 80)),
    ((790, -65, 0), (870, 65, 52)),
    ((1200, -100, 120), (1300, 145, 144)),
    ((-40, -265, 0), (370, -90, 96)),
    ((560, -290, 0), (830, -110, 140)),
    ((1080, -250, 0), (1400, -85, 170)),
    ((1640, -285, 0), (1900, -110, 128)),
    ((-40, 120, 0), (740, 260, 216)),
    ((915, 180, 0), (1070, 290, 80)),
    ((1160, 130, 0), (1340, 250, 144)),
    ((1510, 100, 0), (1660, 265, 74)),
    ((1750, 185, 0), (1900, 295, 112)),
)
LIMIT = 45 * HZ
GATE = 28
SLIDE_IN, SLIDE_OUT, SLIDE_DRAG = 265, 165, 45
AIR_ACCEL, AIR_PROJECTION, MAX_SPEED = 400, 90, 430
WALL_MIN, WALL_SPEED, WALL_TICKS = 180, 320, 54
Face = tuple[int, int, float]  # 水平轴，朝外符号，接触面位置


@dataclass(frozen=True)
class Trial:
    course: Course
    targets: tuple[tuple[str, Vec], ...]
    landings: frozenset[str] = frozenset()

    def __post_init__(self):
        targets = tuple((name, _vec(p)) for name, p in self.targets)
        evaluate([name for name, _ in targets], (), limit_s=LIMIT / HZ, extended=True)
        if not self.landings <= {k for k, _ in targets}:
            raise ValueError("落地点必须在路线内")
        object.__setattr__(self, "landings", frozenset(self.landings))
        if any(dist(a, b) <= 2 * GATE for i, (_, a) in enumerate(targets)
               for _, b in targets[i + 1:]):
            raise ValueError("目标区重叠")
        if any(dist(self.course.spawn, p) <= GATE for _, p in targets):
            raise ValueError("出生点不能在目标区内")
        object.__setattr__(self, "targets", targets)


def street(spawn, targets, landings=()):
    # Course 的旧 finish_x 字段只用于兼容几何接口，街区只按目标区结算。
    return Trial(Course(spawn, 2100, -160, BLOCKS), tuple(targets), frozenset(landings))


def line(y):
    return street((0, y, 0), [(str(x), (x, y, 0)) for x in (200, 625, 1050, 1750)])


UNDERPASS = line(0)
BOULEVARD = street((0, 380, 0), [(str(x), (x, 380, 0)) for x in (340, 830, 1320, 1800)],
                   ("340", "830", "1320", "1800"))
ROOFS = street((0, -170, 96), (
    ("west", (280, -170, 96)), ("loft", (720, -170, 140)),
    ("tower", (1250, -170, 170)), ("east", (1790, -170, 128)),
), ("west", "loft", "tower", "east"))
WALL = street((0, 108, 0), (
    ("run", (100, 108, 0)), ("face", (300, 108, 24)),
    ("exit", (450, 108, 18)), ("land", (740, -48, 0)),
), ("land",))


def circuits(seed, count=None):
    """仅声明外环上无障碍直达的有向边，包含双向折返。"""
    points = {"nw": (-110, -355, 0), "ne": (1980, -355, 0),
              "se": (1980, 355, 0), "sw": (-110, 355, 0),
              "pier": (280, -355, 0), "yard": (1590, -355, 0),
              "bay": (280, 355, 0), "square": (1590, 355, 0)}
    links = [(a, b) for a, p in points.items() for b, q in points.items()
             if a != b and (p[1] == q[1] or p[0] == q[0] in (-110, 1980))]
    orders = draw_orders(points, links, {"nw", "sw"}, seed=seed,
                         count=count, span=hypot(2300, 1000))
    return [street((-110, 0, 0), [(k, points[k]) for k in order]) for order in orders]


@dataclass(frozen=True)
class Physics:
    gravity: float = GRAVITY
    air_accel: float = AIR_ACCEL
    grace_ticks: int = 0
    # Isolate measured single-jump hypotheses from wall/air impulses.
    ground_takeoff: float = TAKEOFF
    wall_accel: float = 360.
    wall_speed: float = WALL_SPEED
    slide_in: float = SLIDE_IN
    slide_out: float = SLIDE_OUT
    slide_drag: float = SLIDE_DRAG
    slide_boost: float = 0.
    slide_cooldown_ticks: int = 0
    # Optional straight-line start hypothesis. Braking and turns keep their old rate.
    straight_accel: float = 1200.
    air_takeoff: float = TAKEOFF
    kick_normal: float = 175.
    kick_vertical: float = TAKEOFF
    horizontal_cap: float = MAX_SPEED
    held_kick_min: float = WALL_MIN
    wall_decay: float = 0.
    wall_limit: int = WALL_TICKS
    wall_entry_ticks: int = 0

    def __post_init__(self):
        if not (all(type(x) in (float,int) for x in
                    (self.gravity,self.air_accel,self.ground_takeoff,self.wall_accel,
                     self.wall_speed,self.slide_in,self.slide_out,self.slide_drag,self.slide_boost))
                and type(self.straight_accel) in (float,int) and 0 < self.straight_accel <= 5000
                and type(self.air_takeoff) in (float,int) and 0 < self.air_takeoff <= 5000
                and type(self.horizontal_cap) in (float,int) and MAX_SPEED <= self.horizontal_cap <= 720
                and type(self.kick_normal) in (float,int) and 0 < self.kick_normal <= self.horizontal_cap
                and type(self.kick_vertical) in (float,int) and 0 < self.kick_vertical <= 5000
                and type(self.held_kick_min) in (float,int) and 0 < self.held_kick_min <= WALL_MIN
                and type(self.wall_decay) in (float,int) and 0 <= self.wall_decay <= 20
                and type(self.wall_limit) is int and 1 <= self.wall_limit <= 180
                and type(self.wall_entry_ticks) is int and 0 <= self.wall_entry_ticks <= self.wall_limit
                and 0 <= self.slide_boost <= MAX_SPEED
                and type(self.slide_cooldown_ticks) is int and 0 <= self.slide_cooldown_ticks <= LIMIT
                and 0 < self.ground_takeoff <= 5000
                and 0 <= self.wall_accel <= 5000 and WALL_MIN <= self.wall_speed <= MAX_SPEED
                and 0 < self.slide_out < self.slide_in <= MAX_SPEED
                and 0 <= self.slide_drag <= 5000 and self.slide_drag * DT <= self.slide_out
                and 0 < self.gravity <= 5000 and 0 <= self.air_accel <= 5000
                and type(self.grace_ticks) is int and 0 <= self.grace_ticks <= HZ):
            raise ValueError("运动参数超出范围")


LEGACY = Physics()
# 公开值候选，含映射假设。仅新场地显式选用，见 HEADLESS_SIM。
PUBLIC = Physics(750., 500., round(.2 * HZ))


@dataclass(frozen=True)
class Motion(State):
    grace: int = 0
    sliding: bool = False
    air_jump: bool = True
    wall: Face | None = None
    used_wall: Face | None = None
    wall_ticks: int = 0
    events: tuple[str, ...] = ()
    entries: tuple[tuple[float, str], ...] = ()
    next_slide_boost: int = 0
    landing_slide: bool = False


def _wish(action):
    yaw = radians(action.yaw_deg)
    f, r = action.forward, action.right
    scale = max(1., hypot(f, r))
    return ((f * cos(yaw) - r * sin(yaw)) / scale,
            (f * sin(yaw) + r * cos(yaw)) / scale)


def _limit(x, y, speed):
    scale = min(1., speed / max(1e-9, hypot(x, y)))
    return x * scale, y * scale


def _contact(pos, boxes):
    for lo, hi in boxes:
        if lo[2] < pos[2] < hi[2]:
            for i in (0, 1):
                j = 1 - i
                if lo[j] < pos[j] < hi[j]:
                    if pos[i] == lo[i]:
                        return i, -1, lo[i]
                    if pos[i] == hi[i]:
                        return i, 1, hi[i]
    return None


def _motion(s, a, crouch, boxes, physics):
    """根据本帧开始时的接触决定冲量，碰撞后的接触由下一帧消费。"""
    vx, vy, vz = s.vel
    wx, wy = wish = _wish(a)
    jump = a.jump and not s.jump_held
    gravity = physics.gravity
    grace = max(0, s.grace - 1)
    events = []
    air_jump = s.air_jump
    wall, used, ticks = None, s.used_wall, 0
    on_wall = False
    next_boost = s.next_slide_boost
    sliding_at_start = s.grounded and crouch and s.speed >= (
        physics.slide_out if s.sliding else physics.slide_in)
    if s.grounded:
        if sliding_at_start:
            # Optional hypothesis. On landing the first grounded step owns
            # the impulse. A held slide cannot retrigger on cooldown expiry.
            if (physics.slide_boost and (not s.sliding or s.landing_slide)
                    and s.tick >= next_boost and s.speed < physics.horizontal_cap):
                gain = min(physics.slide_boost, physics.horizontal_cap-s.speed)
                vx,vy = vx*(1+gain/s.speed),vy*(1+gain/s.speed)
                next_boost = s.tick + physics.slide_cooldown_ticks
                events.append("slide_boost")
            vx, vy = _limit(vx, vy, hypot(vx,vy) - physics.slide_drag * DT)
            if jump:
                events.append("slide_jump")
        else:
            speed = 105 if crouch else RUN_SPEED
            accel=1200.
            if (physics.straight_accel!=1200 and not crouch and not jump
                    and s.speed<RUN_SPEED and hypot(wx,wy)>=1-1e-12
                    and vx*wx+vy*wy>=0 and abs(vx*wy-vy*wx)<1e-8):
                accel=physics.straight_accel
            dx, dy = _limit(speed * wx - vx, speed * wy - vy, accel * DT)
            vx, vy = vx + dx, vy + dy
        if jump:
            vz = physics.ground_takeoff
            events.append("jump")
    else:
        face = None if crouch else _contact(s.pos, boxes)
        if face and (face == s.wall or face != used):
            axis, sign, _ = face
            tangent = 1 - axis
            vt = s.vel[tangent]
            threshold=physics.held_kick_min if jump and face==s.wall else WALL_MIN
            driving=wish[tangent]*vt>0
            holding=(physics.wall_decay>0 and face==s.wall and not jump
                     and wish[tangent]*vt>=0)
            if ((holding or (abs(vt)>=threshold and driving))
                    and wish[axis] * sign <= 1e-9 and s.wall_ticks < physics.wall_limit):
                grace = 0
                on_wall = True
                wall = used = face
                ticks = s.wall_ticks + 1
                if face != s.wall:
                    events.append("wall_start")
                if physics.wall_decay:
                    target=physics.wall_speed*wish[tangent]
                    vt=target+(vt-target)*exp(-physics.wall_decay*DT)
                elif abs(vt) < physics.wall_speed:
                    vt = (1 if vt > 0 else -1) * min(
                        physics.wall_speed, abs(vt) + physics.wall_accel * DT)
                kick = 0.
                if jump:
                    vz, kick = physics.kick_vertical, sign * physics.kick_normal
                    wall, ticks = None, 0
                    events.append("wall_jump")
                elif physics.wall_decay:
                    # Experimental attached phase only. Recover downward speed
                    # gradually under drive, keep falling under neutral input.
                    gravity = 800. if ticks<=physics.wall_entry_ticks and vz>0 else gravity*.72
                    if abs(wish[tangent])>1e-9 and vz-gravity*DT < -60:
                        next_v=-60+min(0.,vz+60)*exp(-physics.wall_decay*DT)
                        gravity=(vz-next_v)/DT
                else:
                    # 蹬墙冲量在步首生效，只有继续贴墙才使用低重力。
                    gravity *= .2
                    vz = min(vz, 80.)
                vx, vy = (kick, vt) if axis == 0 else (vt, kick)
        if not on_wall:
            # 只沿输入方向增加有限投影，松开方向键保留水平动量。
            strength = hypot(wx, wy)
            if strength:
                ux, uy = wx / strength, wy / strength
                gain = min(physics.air_accel * DT * strength,
                           max(0., AIR_PROJECTION * strength - vx * ux - vy * uy))
                vx, vy = vx + gain * ux, vy + gain * uy
            if jump and s.grace:
                grace, vz = 0, TAKEOFF
                events.append("jump")
            elif jump and air_jump:
                vz, air_jump = physics.air_takeoff, False
                events.append("air_jump")
    vx, vy = _limit(vx, vy, physics.horizontal_cap)
    dz, vz = free_flight(0., vz, DT, gravity=gravity)
    p, v = _move(s.pos, (vx * DT, vy * DT, dz), (vx, vy, vz), boxes)
    grounded = v[2] == 0 and _supported(p, boxes)
    if grounded:
        if not s.grounded:
            events.append("land")
        grace = 0
        air_jump, used = True, None
    elif s.grounded and not jump:
        grace = physics.grace_ticks
    if wall and (grounded or _contact(p, boxes) != wall):
        wall, ticks = None, 0
    # 初次接触可能在同一步越过墙端、着地或立即蹬离。
    if (s.wall or on_wall) and not wall:
        events.append("wall_end")
    # After qualifying at tick start, apply the exit threshold to post-drag speed.
    # A new landing still needs the entry threshold. Jumping leaves the ground.
    sliding = grounded and crouch and hypot(*v[:2]) >= (
        physics.slide_out if sliding_at_start else physics.slide_in)
    if sliding and not s.sliding:
        events.append("slide_start")
    return Motion(pos=p, vel=v, grounded=grounded, crouched=crouch, jump_held=a.jump,
                  tick=s.tick + 1, grace=grace, sliding=sliding, air_jump=air_jump, wall=wall,
                  used_wall=used, wall_ticks=ticks, events=tuple(events),
                  next_slide_boost=next_boost,
                  landing_slide=bool(physics.slide_boost and sliding and not s.grounded))


class Arena(Lane):
    def __init__(self, trial, *, physics=LEGACY, spatial=None):
        self.physics = physics
        self.trial = trial
        super().__init__(trial.course)
        if spatial is not None and (spatial.boxes != self.course.boxes
                or spatial.reach < physics.horizontal_cap*DT):
            raise ValueError("spatial index mismatch")
        self.spatial = spatial

    def reset(self):
        p = self.course.spawn
        self.state = Motion(p, (0., 0., 0.), _supported(p, self.hulls[0]))
        return self.state

    @property
    def target(self):
        if not self.state.end:
            return self.trial.targets[len(self.state.entries)][1]
        return None

    def step(self, action: Action):
        s = self.state
        if s.end:
            raise RuntimeError("本回合已结束，需 reset")
        hulls = self.hulls if self.spatial is None else self.spatial.near(s.pos)
        crouch = action.crouch or (s.crouched and _blocked(s.pos, hulls[0]))
        m = _motion(s, action, crouch, hulls[crouch], self.physics)
        entries = s.entries
        name, target = self.trial.targets[len(entries)]

        def inside(state):
            return ((state.grounded or name not in self.trial.landings)
                    and dist(state.pos, target) <= GATE)

        end = ""
        if m.pos[2] <= self.course.fall_z:
            end = "fall"
        elif not inside(s) and inside(m):
            entries += ((m.tick / HZ, name),)
            if len(entries) == len(self.trial.targets):
                end = "finish"
        if not end and m.tick >= LIMIT:
            end = "timeout"
        self.state = replace(m, entries=entries, progress=len(entries) / len(self.trial.targets),
                             end=end)
        return self.state

    def result(self):
        order = [k for k, _ in self.trial.targets]
        end = {"fall": "death", "": "reset"}.get(self.state.end, "timeout")
        score = evaluate(order, self.state.entries, limit_s=LIMIT / HZ, end=end, extended=True)
        if self.state.end in ("slow", "drops", "skipped_wall"):
            return replace(score, outcome=self.state.end, charged_s=LIMIT / HZ)
        return score


class ArenaBatch(Batch):
    def __init__(self, trials):
        self.lanes = tuple(Arena(t) for t in trials)
        if not self.lanes:
            raise ValueError("至少需要一条路线")
