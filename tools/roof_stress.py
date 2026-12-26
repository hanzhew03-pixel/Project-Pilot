"""Reproducible decision-delay stress tests. No fitting, weights or real data."""
from collections import Counter, deque
from dataclasses import dataclass
from math import atan2, degrees
import json

from tools.parkour import Parkour, Keys, guide
from tools.pilot_sim import HZ
from tools.roof_curriculum import courses, PROFILES


@dataclass(frozen=True)
class Scenario:
    rate: int
    phase: int
    delay: int
    yaw: int

    def __post_init__(self):
        if (any(type(v) is not int for v in (self.rate, self.phase, self.delay, self.yaw))
                or self.rate not in (10, 15, 20, 30, 60)
                or not 0 <= self.phase < HZ//self.rate
                or not 0 <= self.delay <= HZ or abs(self.yaw) > 180):
            raise ValueError("invalid timing or yaw")


class DelayedGuide:
    """Feed forward the rotation already issued but not yet applied.

    Only uses the same observations as guide, known cadence and past outputs.
    This is a controller comparison, not an adjustment to physics or rewards.
    """
    def __init__(self, case):
        self.dticks = case.delay
        self.stride = HZ // case.rate
        self.turns = deque([0.] * case.delay, maxlen=case.delay)

    def heading_error(self, obs):
        ahead, side, _ = obs["goal"]
        vf, vs, _ = obs["velocity"]
        delta = self.dticks / HZ
        heading = degrees(atan2(side - vs*delta, ahead - vf*delta))
        error = (heading - sum(self.turns) + 180) % 360 - 180
        yaw = max(-1., min(1., error / (6*self.stride)))
        self.turns.extend([yaw*6] * self.stride)
        return error

    def __call__(self, obs):
        error = self.heading_error(obs)
        yaw = max(-1., min(1., error / (6*self.stride)))
        aligned = abs(error) < 25
        duck = not obs["can_stand"] or (obs["high"] < 55 and obs["low"] > 55)
        jump = aligned and obs["grounded"] and not duck and (
            obs["floor"] > 18 or obs["low"] < 75)
        return Keys(w=aligned, jump=jump, duck=duck, yaw=yaw)


def play(trial, case, reverse=False, *, physics=PROFILES["public"],
         policy=guide, record=False):
    """Delay input application, not the observation. One queue per rollout."""
    sim = Parkour(physics=physics, trial=trial)
    if policy is DelayedGuide:
        policy = DelayedGuide(case)
    obs = sim.reset((180 if reverse else 0) + case.yaw)
    pending = deque()
    action = Keys()
    stride = HZ//case.rate
    t = requests = applied = 0
    counts = Counter()
    trace = []
    while True:
        if t % stride == case.phase:
            keys = policy(obs)
            if not isinstance(keys, Keys):
                raise TypeError("policy did not return Keys")
            pending.append((t+case.delay, keys))
            requests += 1
        if pending and pending[0][0] == t:
            _, action = pending.popleft()
            applied += 1
        next_request = t + ((case.phase - t - 1) % stride + 1)
        update_at = min(next_request, pending[0][0]) if pending else next_request
        start = t
        obs, _, done, info = sim.step(action, ticks=update_at-t)
        t += info["ticks"]
        counts.update(info["events"])
        if record:
            s = sim.env.state
            trace.append((start,t,action.w,action.jump,round(action.yaw,4),
                          len(s.entries),tuple(round(v,3) for v in s.pos),info["events"]))
        if done:
            return dict(end=info["end"], gates=len(sim.env.state.entries), ticks=t,
                        requests=requests, applied=applied, events=dict(counts), trace=trace)


def panel(rate, delay, yaw_abs, *, policy=guide, subset=None, phases=None):
    lines = courses() if subset is None else tuple(subset)
    if not lines or rate not in (10,15,20,30,60) or yaw_abs < 0:
        raise ValueError("invalid benchmark")
    phases = tuple(range(HZ//rate)) if phases is None else tuple(phases)
    if not phases or len(set(phases)) != len(phases):
        raise ValueError("invalid phase selection")
    yaws = (-yaw_abs, yaw_abs) if yaw_abs else (0,)
    counts, failures = Counter(), Counter()
    count = ticks = 0
    first = None
    for line in lines:
        for reverse in (False, True):
            trial = line.trial(reverse)
            for phase in phases:
                for yaw in yaws:
                    case = Scenario(rate, phase, delay, yaw)
                    result = play(trial, case, reverse, policy=policy)
                    count += 1
                    outcome = result["end"]
                    counts[outcome] += 1
                    if outcome == "finish":
                        ticks += result["ticks"]
                    else:
                        failures[result["gates"]] += 1
                        if first is None:
                            first = dict(route=line.name, reverse=reverse, phase=phase, yaw=yaw,
                                         ticks=result["ticks"], gates=result["gates"], end=outcome)
    return dict(rate=rate, delay_ticks=delay, yaw_abs=yaw_abs, n=count, outcomes=dict(counts),
                average_finish_ticks=ticks/counts["finish"] if counts["finish"] else None,
                failures_after_gate=dict(failures), first_failure=first)


def experiment(policy=guide):
    for delay, yaw in ((0,0), (0,30), (3,30), (6,30), (9,30), (12,30)):
        yield panel(20, delay, yaw, policy=policy)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compensate", action="store_true")
    args = parser.parse_args()
    for row in experiment(DelayedGuide if args.compensate else guide):
        row["controller"] = "compensated" if args.compensate else "baseline"
        print(json.dumps(row, sort_keys=True), flush=True)
