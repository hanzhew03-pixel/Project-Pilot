"""原创无渲染运动试验场。单位与真实游戏的对应关系尚待验证。"""
from dataclasses import dataclass
import json
from math import cos, hypot, radians, sin

from tools.check_observations import unique

Vec = tuple[float, float, float]
Box = tuple[Vec, Vec]
HZ = 60
DT = 1 / HZ
RADIUS = 12
STANDING, CROUCHED = 64, 36
RUN_SPEED = 260
GRAVITY = 800
TAKEOFF = 340
MAX_TICKS = 6 * HZ


def _scalar(value):
    if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
        raise ValueError("数值无效或超出范围")
    return float(value)


def _vec(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("需要三维坐标")
    return tuple(_scalar(x) for x in value)


@dataclass(frozen=True)
class Course:
    spawn: Vec
    finish_x: float
    fall_z: float
    boxes: tuple[Box, ...]

    def __post_init__(self):
        spawn = _vec(self.spawn)
        if _scalar(self.finish_x) <= spawn[0] or _scalar(self.fall_z) >= spawn[2]:
            raise ValueError("终点或坠落线无效")
        if not isinstance(self.boxes, (list, tuple)) or not 1 <= len(self.boxes) <= 256:
            raise ValueError("障碍物数量无效")
        boxes = []
        for box in self.boxes:
            if not isinstance(box, (list, tuple)) or len(box) != 2:
                raise ValueError("每个障碍物需要两个对角点")
            lo, hi = map(_vec, box)
            if any(a >= b for a, b in zip(lo, hi)):
                raise ValueError("障碍物尺寸无效")
            boxes.append((lo, hi))
        object.__setattr__(self, "spawn", spawn)
        object.__setattr__(self, "boxes", tuple(boxes))

    @classmethod
    def load(cls, stream):
        data = json.load(stream, object_pairs_hook=unique)
        if (not isinstance(data, dict)
                or data.keys() != {"version", "spawn", "finish_x", "fall_z", "boxes"}
                or type(data["version"]) is not int or data["version"] != 1):
            raise ValueError("场地格式无效")
        return cls(data["spawn"], data["finish_x"], data["fall_z"], data["boxes"])


TRACK = Course((0, 0, 0), 900, -160, (
    ((-100, -100, -32), (1050, 100, 0)),
    ((220, -100, 0), (245, 100, 36)),
    ((530, -100, 44), (650, 100, 120)),
))


@dataclass(frozen=True)
class Action:
    forward: float = 0
    right: float = 0
    yaw_deg: float = 0
    jump: bool = False
    crouch: bool = False

    def __post_init__(self):
        if (abs(_scalar(self.forward)) > 1 or abs(_scalar(self.right)) > 1
                or abs(_scalar(self.yaw_deg)) > 180
                or type(self.jump) is not bool or type(self.crouch) is not bool):
            raise ValueError("动作无效")


@dataclass(frozen=True)
class State:
    pos: Vec
    vel: Vec
    grounded: bool
    crouched: bool = False
    jump_held: bool = False
    tick: int = 0
    progress: float = 0
    end: str = ""

    @property
    def speed(self):
        return hypot(*self.vel[:2])


def free_flight(z, vz, dt, *, gravity=GRAVITY):
    """无接触、无输入时的竖直运动，供单步模拟和归档诊断共用。"""
    return z + (vz - gravity * dt / 2) * dt, vz - gravity * dt


def _expanded(boxes, height):
    # 把角色宽高加到障碍上，之后只需检测脚底中心的运动线段。
    for (x, y, z), (u, v, w) in boxes:
        yield (x - RADIUS, y - RADIUS, z - height), (u + RADIUS, v + RADIUS, w)


def _blocked(p, boxes):
    return any(all(a < x < b for a, x, b in zip(lo, p, hi)) for lo, hi in boxes)


def _supported(p, boxes):
    x, y, z = p
    return any(z == hi[2] and lo[0] < x < hi[0] and lo[1] < y < hi[1]
               for lo, hi in boxes)


def _hit(p, delta, lo, hi):
    """求线段进入开盒的时刻及接触平面。允许平行贴面和擦边。"""
    entry, leave = -float("inf"), float("inf")
    faces = {}
    for i, d in enumerate(delta):
        if not d:
            if not lo[i] < p[i] < hi[i]:
                return None
            continue
        near, far = (lo[i], hi[i]) if d > 0 else (hi[i], lo[i])
        t = (near - p[i]) / d
        if t > entry:
            faces = {}
            entry = t
        if t == entry:
            faces[i] = near
        leave = min(leave, (far - p[i]) / d)
        if entry >= leave:
            return None
    if 0 <= entry <= 1:
        return entry, faces
    return None


def _move(p, delta, velocity, boxes):
    # 每次最早接触至少消去一个轴，保留剩余时间的切向位移。
    v = list(velocity)
    for _ in range(3):
        first, faces = 1.0, {}
        for lo, hi in boxes:
            hit = _hit(p, delta, lo, hi)
            if hit is not None and hit[0] <= first:
                t, axes = hit
                if t < first:
                    first, faces = t, {}
                faces.update(axes)
        p = tuple(faces.get(i, x + first * delta[i]) for i, x in enumerate(p))
        if not faces:
            break
        for i in faces:
            v[i] = 0.0
        delta = tuple(0.0 if i in faces else d * (1 - first)
                      for i, d in enumerate(delta))
        if not any(delta):
            break
    # 平地同高跳跃可能恰在步末触地，累计舍入会留下极小的正高度。
    # 仅修正下降且脚下确有支撑面的情况，不放宽水平边界或其他碰撞。
    if delta[2] < 0 and v[2] < 0:
        x, y, z = p
        floor = max((hi[2] for lo, hi in boxes if 0 <= z - hi[2] <= 1e-9
                     and lo[0] < x < hi[0] and lo[1] < y < hi[1]), default=None)
        if floor is not None:
            p = (x, y, floor)
            v[2] = 0.
    return p, tuple(v)


class Lane:
    """独立的状态与时钟。场地只读，无跨实例碰撞。"""

    def __init__(self, course=TRACK):
        self.course = course
        self.hulls = tuple(tuple(_expanded(course.boxes, h)) for h in (STANDING, CROUCHED))
        if _blocked(course.spawn, self.hulls[0]):
            raise ValueError("起点与障碍物重叠")
        self.reset()

    def reset(self):
        p = self.course.spawn
        self.state = State(p, (0., 0., 0.), _supported(p, self.hulls[0]))
        return self.state

    def step(self, action: Action):
        s = self.state
        if s.end:
            raise RuntimeError("本回合已结束，需 reset")
        crouch = action.crouch or (s.crouched and _blocked(s.pos, self.hulls[0]))
        boxes = self.hulls[crouch]
        vx, vy, vz = s.vel
        if s.grounded:
            yaw = radians(action.yaw_deg)
            f, r = action.forward, action.right
            scale = RUN_SPEED / max(1., hypot(f, r))
            dx = scale * (f * cos(yaw) - r * sin(yaw)) - vx
            dy = scale * (f * sin(yaw) + r * cos(yaw)) - vy
            gain = min(1., 1200 * DT / max(1., hypot(dx, dy)))
            vx, vy = vx + gain * dx, vy + gain * dy
            if action.jump and not s.jump_held:
                vz = TAKEOFF
        dz, new_vz = free_flight(0., vz, DT)
        p, v = _move(s.pos, (vx * DT, vy * DT, dz), (vx, vy, new_vz), boxes)
        grounded = v[2] == 0 and _supported(p, boxes)
        course = self.course
        progress = min(course.finish_x, p[0]) - course.spawn[0]
        tick = s.tick + 1
        end = ""
        if p[2] <= course.fall_z:
            end = "fall"
        elif p[0] >= course.finish_x:
            end = "finish"
        elif tick >= MAX_TICKS:
            end = "timeout"
        self.state = State(p, v, grounded, crouch, action.jump, tick,
                           max(s.progress, progress), end)
        return self.state


class Batch:
    """按固定顺序接收多路独立动作。保留每一路的终帧，允许单独重置。"""

    def __init__(self, courses):
        self.lanes = tuple(Lane(course) for course in courses)
        if not self.lanes:
            raise ValueError("至少需要一个场地")

    @property
    def states(self):
        return tuple(lane.state for lane in self.lanes)

    def reset(self, index):
        return self.lanes[index].reset()

    def step(self, actions, ticks=1):
        actions = tuple(actions)
        if type(ticks) is not int or not 1 <= ticks <= HZ or len(actions) != len(self.lanes):
            raise ValueError("步数或动作数量无效")
        # 全批校验通过后才推进，避免前几路先走一步。
        for lane, action in zip(self.lanes, actions):
            if lane.state.end:
                if action is not None:
                    raise ValueError("已结束的场地应传入 None 或先重置")
            elif not isinstance(action, Action):
                raise ValueError("每路需要一个动作")
        for lane, action in zip(self.lanes, actions):
            for _ in range(ticks):
                if lane.state.end:
                    break
                lane.step(action)
        return self.states
