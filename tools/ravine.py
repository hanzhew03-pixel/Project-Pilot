"""Offline canyon course. Wall transfers and speed are judged at physics rate."""
from dataclasses import replace
from math import dist

from tools.parkour import Parkour, Keys
from tools.pilot_sim import Course, HZ, RUN_SPEED, STANDING, CROUCHED, _blocked
from tools.urban_arena import LIMIT, PUBLIC, Trial


class Pace:
    """Count distinct sustained losses, with recovery hysteresis."""
    def __init__(self):
        self.slow = self.dip = self.recovery = self.errors = 0
        self.armed = False

    def update(self, tick, speed, ordinary, forced=False):
        if tick <= HZ:
            return ""
        self.slow = self.slow + 1 if speed < .55*(105 if forced else RUN_SPEED) else 0
        if self.slow >= 90:
            return "slow"
        if not ordinary:
            self.dip = self.recovery = 0
            self.armed = False
        elif not self.armed:
            self.recovery = self.recovery + 1 if speed >= .90*RUN_SPEED else 0
            self.armed = self.recovery >= 12
        else:
            self.dip = self.dip + 1 if speed < .75*RUN_SPEED else 0
            if self.dip >= 12:
                self.armed = False
                self.dip = self.recovery = 0
                self.errors += 1
                return "drops" if self.errors >= 3 else "dip"
        return ""


def layout(side, walls, extension=0):
    if type(extension) is not int or not -30 <= extension <= 60:
        raise ValueError("extension")
    if side not in (-1, 1):
        raise ValueError("side")
    boxes, targets, gaps = [], [], []
    left, edge = -120, 640
    for i, count in enumerate((2, 3, 4)):
        far = edge + 820 + (count-2)*295 + extension
        boxes.append(((left, -175, -270), (edge, 175, 0)))
        targets.append((f"run{i}", (edge-125, 0, 0)))
        targets.append((f"exit{i}", (far+355, 0, 0)))
        first = side * (-1 if i % 2 else 1)
        gaps.append((edge, far, count, first))
        for j in range(count):
            sign = first * (-1 if j % 2 else 1)
            start = edge + (5 if j == 0 else 295*j+15)
            stop = edge + 295*j + 315
            a, b = sorted((42*sign, 80*sign))
            if walls:
                boxes.append(((start, a, -270), (stop, b, 700)))
        left, edge = far, far+850
    boxes.append(((left, -175, -270), (edge, 175, 0)))
    return Trial(Course((0, 0, 0), edge, -190, boxes), tuple(targets),
                 frozenset(k for k, _ in targets)), gaps


class PacedParkour(Parkour):
    """Optional physics-tick referee for ordinary routes too."""
    def reset(self, yaw=0.):
        self.pace = Pace()
        return super().reset(yaw)

    def observe(self):
        return dict(super().observe(), errors=self.pace.errors, slow_ticks=self.pace.slow)

    def ordinary(self, state):
        if not state.grounded:
            return False
        x, y, z = state.pos
        # Geometry only: choosing to crouch on open ground earns no exemption.
        for lo, hi in self.env.course.boxes:
            if (CROUCHED <= lo[2]-z < STANDING and lo[0]-70 <= x <= hi[0]+70
                    and lo[1]-70 <= y <= hi[1]+70):
                return False
        points = [self.env.course.spawn] + [p for _, p in self.env.trial.targets]
        for a, b, c in zip(points, points[1:], points[2:]):
            dot = sum((b[i]-a[i])*(c[i]-b[i]) for i in (0, 1))
            if dot <= .5*dist(a[:2], b[:2])*dist(b[:2], c[:2]) and dist(state.pos, b) < 110:
                return False
        return True

    def check(self, prev, state, events):
        return ""

    def step(self, keys, ticks=3):
        if type(ticks) is not int or not 1 <= ticks <= HZ:
            raise ValueError("ticks")
        events, reward, bonus = [], 0., 0.
        for step in range(1, ticks+1):
            prev = self.env.state
            _, r, _, info = super().step(keys, 1)
            state = self.env.state
            reward += r
            events.extend(info["events"])
            failure = self.check(prev, state, events)
            forced = state.crouched and _blocked(state.pos, self.env.hulls[0])
            fault = self.pace.update(state.tick, state.speed, self.ordinary(state), forced)
            if fault:
                events.append(fault)
                reward -= .5
            if fault in ("slow", "drops"):
                failure = fault
            if failure and state.end not in ("fall", "timeout"):
                self.env.state = replace(state, end=failure, entries=prev.entries,
                                         progress=prev.progress)
                reward -= info["speed_bonus"]
                reward -= len(state.entries) - len(prev.entries) + 1 + (LIMIT-state.tick)/LIMIT
            else:
                bonus += info["speed_bonus"]
            if self.env.state.end:
                break
        return self.observe(), reward, bool(self.env.state.end), dict(
            ticks=step, events=tuple(events), end=self.env.state.end,
            errors=self.pace.errors, speed_bonus=bonus)


class Ravine(PacedParkour):
    def __init__(self, side=1, *, walls=True, physics=PUBLIC, extension=0):
        trial, self.gaps = layout(side, walls, extension)
        super().__init__(trial=trial, physics=physics)

    def reset(self, yaw=0.):
        self.transfers = [0]*len(self.gaps)
        return super().reset(yaw)

    def section(self):
        return min(len(self.env.state.entries)//2, len(self.gaps)-1)

    def observe(self):
        obs = super().observe()
        s = self.env.state
        i = self.section()
        edge, far, count, first = self.gaps[i]
        n = self.transfers[i]
        obs.update(edge=edge-s.pos[0], bank=far-s.pos[0], lateral=s.pos[1],
                   sideways=s.vel[1], heading=self.yaw, wall_ticks=s.wall_ticks,
                   side=first*(-1 if n % 2 else 1), remaining=count-n,
                   release=edge + 275 + n*295 - s.pos[0])
        return obs

    def ordinary(self, state):
        x = state.pos[0]
        return state.grounded and all(x < a-100 or x > b+140 for a, b, _, _ in self.gaps)

    def check(self, prev, state, events):
        i = min(len(prev.entries)//2, len(self.gaps)-1)
        edge, far, count, first = self.gaps[i]
        n = self.transfers[i]
        sign = first*(-1 if n % 2 else 1)
        if ("wall_jump" in state.events and n < count and prev.wall_ticks >= 10
                and prev.wall == (1, -sign, sign*30)
                and 295*n-7 <= prev.pos[0]-edge <= 295*n+327):
            self.transfers[i] += 1
            events.append("transfer")
        if state.grounded and state.pos[0] <= edge+12:
            self.transfers[i] = 0
        if state.grounded and state.pos[0] >= far-12 and self.transfers[i] < count:
            return "skipped_wall"
        return ""

    def step(self, keys, ticks=3):
        o, r, done, info = super().step(keys, ticks)
        return o, r, done, dict(info, transfers=tuple(self.transfers))


def coach(o):
    side = o["side"]
    if o["grounded"]:
        drift = o["lateral"] + .09*o["sideways"]
        return Keys(w=True, a=drift > 4, d=drift < -4,
                    jump=0 < o["edge"] < 32)
    if not o["remaining"]:
        drift = o["lateral"] + .19*o["sideways"]
        return Keys(a=drift > 5, d=drift < -5)
    on_face = side*o["lateral"] >= 29.99
    return Keys(w=on_face, a=side < 0, d=side > 0,
                jump=on_face and o["wall"] and o["release"] < 10)


def run(policy=coach, side=1, walls=True, trace=False):
    sim = Ravine(side, walls=walls)
    o = sim.reset()
    while True:
        o, _, done, info = sim.step(policy(o))
        if trace and (info["events"] or done):
            s = sim.env.state
            print(s.tick, tuple(round(v, 1) for v in s.pos), info)
        if done:
            return sim.env.state, info


if __name__ == "__main__":
    run(trace=True)
