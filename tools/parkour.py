"""无渲染跑酷。动作仅作用于模拟器，基线只读取与策略相同的观测。"""
from dataclasses import dataclass
import json
from math import atan2, cos, degrees, dist, hypot, isfinite, radians, sin

from tools.pilot_sim import Action, Course, HZ, RUN_SPEED, _blocked, _hit
from tools.urban_arena import Arena, LIMIT, PUBLIC, Trial


def rooftops(side=1):
    """原创屋顶折线，左右镜像共用动作空间。"""
    if side not in (-1, 1):
        raise ValueError("转向应为 ±1")

    def block(x, y, z, u, v, w):
        a, b = sorted((side*y, side*v))
        return ((x, a, z), (u, b, w))

    course = Course((0, 0, 0), 1200, -140, (
        block(-120, -100, -80, 300, 100, 0),
        block(435, -100, -80, 1060, 100, 24),
        block(710, -100, 68, 800, 100, 104),
        block(850, 100, -80, 1060, 600, 24),
        block(850, 240, 24, 1060, 270, 68),
        block(850, 730, -80, 1060, 1030, 56),
    ))
    targets = (("start", (230, 0, 0)), ("loft", (610, 0, 24)),
               ("turn", (955, 0, 24)), ("rail", (955, side*490, 24)),
               ("finish", (955, side*900, 56)))
    return Trial(course, targets, frozenset(k for k, _ in targets))


@dataclass(frozen=True)
class Keys:
    w: bool = False
    a: bool = False
    s: bool = False
    d: bool = False
    jump: bool = False
    duck: bool = False
    yaw: float = 0.
    pitch: float = 0.

    def __post_init__(self):
        if any(type(k) is not bool for k in (self.w, self.a, self.s, self.d,
                                             self.jump, self.duck)):
            raise ValueError("按键必须是布尔值")
        for v in (self.yaw, self.pitch):
            if type(v) not in (float, int) or not -1 <= v <= 1:
                raise ValueError("视角速率应在 [-1,1]")


def _ray(origin, direction, boxes, length=256.):
    # 扫掠碰撞只查进入时刻。蹲行时头部探针可能已在低棚内部。
    if _blocked(origin, boxes):
        return 0.
    delta = tuple(length * v for v in direction)
    return min((length * hit[0] for lo, hi in boxes
                if (hit := _hit(origin, delta, lo, hi)) is not None), default=length)


class SpeedBonus:
    """Only new horizontal progress toward the active gate can earn credit."""
    CAP = .4
    FULL_SPEED = 320.

    def __init__(self, trial):
        self.targets = trial.targets
        self.begin(trial.course.spawn, 0)

    def begin(self, pos, index):
        self.target = self.targets[index][1][:2]
        self.span = self.best = dist(pos[:2], self.target)
        self.pending = 0.

    def advance(self, before, after):
        remaining = dist(after.pos[:2], self.target)
        gain = max(0., self.best - remaining)
        self.best = min(self.best, remaining)
        # Credit only the new portion of this step, even after backtracking.
        closing = (dist(before.pos[:2], self.target) - remaining) * HZ
        speed = min(closing, after.speed)
        if gain and speed > RUN_SPEED + 1e-6:
            weight = min(1., (speed - RUN_SPEED) / (self.FULL_SPEED - RUN_SPEED))
            self.pending += gain * weight
        if len(after.entries) == len(before.entries):
            return 0.
        bonus = self.CAP / len(self.targets) * min(1., self.pending / max(self.span, 1.))
        if not after.end:
            self.begin(after.pos, len(after.entries))
        return bonus


class Parkour:
    """60 Hz 物理，动作是相对转速和按键。step 返回观测、奖励、结束标志和诊断。"""
    def __init__(self, side=1, *, physics=PUBLIC, trial=None, spatial=None,floor_distance=54):
        if type(floor_distance) is not int or not 1<=floor_distance<=64:
            raise ValueError("invalid floor probe offset")
        self.floor_distance=floor_distance
        self.env = Arena(rooftops(side) if trial is None else trial, physics=physics,
                         spatial=spatial)
        self.reset()

    def reset(self, yaw=0.):
        if not isfinite(yaw):
            raise ValueError("初始角度无效")
        self.yaw, self.pitch = (yaw + 180) % 360 - 180, 0.
        self.env.reset()
        self.speed_bonus = SpeedBonus(self.env.trial)
        return self.observe()

    def observe(self):
        s = self.env.state
        x, y, z = s.pos
        a, b = radians(self.yaw), radians(self.pitch)
        c, d = cos(a), sin(a)
        spatial = self.env.spatial
        boxes = self.env.course.boxes if spatial is None else spatial.visible(s.pos)
        standing = self.env.hulls[0] if spatial is None else spatial.near(s.pos)[0]

        def local(vec):
            u, v, w = vec
            return (u*c + v*d, -u*d + v*c, w)

        target = self.env.target or s.pos
        delta = tuple(u - v for u, v in zip(target, s.pos))
        eye = (x, y, z + (30 if s.crouched else 56))
        depth = []
        for offset in (-35, 0, 35):
            h = a + radians(offset)
            depth.append(_ray(eye, (cos(h)*cos(b), sin(h)*cos(b), sin(b)), boxes))
        # 身体前方两条净空射线和一道向下的探地射线，独立于俯仰。
        low, high = (_ray((x, y, z + h), (c, d, 0), boxes) for h in (16, 58))
        floor = _ray((x + self.floor_distance*c, y + self.floor_distance*d, z + 8), (0, 0, -1), boxes)
        return dict(goal=local(delta), velocity=local(s.vel), speed=s.speed,
                    can_stand=not _blocked(s.pos, standing),
                    grounded=s.grounded, crouched=s.crouched, sliding=s.sliding,
                    wall=s.wall is not None, air_jump=s.air_jump, grace=s.grace,
                    pitch=self.pitch, depth=tuple(depth), low=low, high=high, floor=floor)

    def step(self, keys, ticks=3):
        if not isinstance(keys, Keys) or type(ticks) is not int or not 1 <= ticks <= HZ:
            raise ValueError("需要 Keys 和 1 至 60 个物理步")
        start = self.env.state
        if start.end:
            raise RuntimeError("请先 reset")
        events = []
        bonus = 0.
        for _ in range(ticks):
            before = self.env.state
            self.yaw = (self.yaw + keys.yaw * 360/HZ + 180) % 360 - 180
            self.pitch = min(85., max(-85., self.pitch + keys.pitch * 240/HZ))
            s = self.env.step(Action(keys.w - keys.s, keys.d - keys.a,
                                     self.yaw, keys.jump, keys.duck))
            bonus += self.speed_bonus.advance(before, s)
            events.extend(s.events)
            if s.end:
                break
        # 只奖励新到达的有序目标。回合结束按原有裁判结果评估。
        reward = bonus + len(s.entries) - len(start.entries) - (s.tick - start.tick) / LIMIT
        if s.end in ("fall", "timeout"):
            reward -= 1. + (LIMIT - s.tick) / LIMIT
        return self.observe(), reward, bool(s.end), dict(events=tuple(events), end=s.end,
                                                         ticks=s.tick-start.tick, speed_bonus=bonus)


def guide(obs):
    """解析反馈基线，无训练权重，不读关卡名称、坐标或时钟。"""
    f, r, z = obs["goal"]
    angle = degrees(atan2(r, f))
    tilt = degrees(atan2(z, max(1., hypot(f, r))))
    aligned = abs(angle) < 30
    duck = not obs["can_stand"] or (obs["high"] < 55 and obs["low"] > 55)
    jump = aligned and obs["grounded"] and not duck and (
        obs["floor"] > 18 or obs["low"] < 75)
    return Keys(w=aligned, a=angle < -55, d=angle > 55, jump=jump, duck=duck,
                yaw=max(-1., min(1., angle / 18)), pitch=max(-1., min(1., (tilt-obs["pitch"])/12)))


def run(side=1, yaw=0., policy=guide):
    sim = Parkour(side)
    obs = sim.reset(yaw)
    events = []
    while True:
        obs, _, done, info = sim.step(policy(obs))
        events.extend(info["events"])
        if done:
            s = sim.env.state
            return dict(side=side, yaw=yaw, end=s.end, ticks=s.tick, gates=len(s.entries),
                        jumps=events.count("jump"), lands=events.count("land"))


if __name__ == "__main__":
    for sign in (-1, 1):
        for start in (-45, 0, 45):
            print(json.dumps(run(sign, start)))
