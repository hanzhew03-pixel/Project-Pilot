"""Deterministic asynchronous input tests, offline only. Newest issued input wins."""
from collections import Counter
from heapq import heappop, heappush
import json

from tools.district import PROFILES, ROUTES, setup, rolling, steer
from tools.parkour import Keys, Parkour
from tools.roof_stress import DelayedGuide, Scenario

PATTERNS = {"ideal": (0,), "fixed": (3,), "varying": (1,5,2,4,3),
            "late": (9,0,0,3,3)}


class Channel:
    def __init__(self):
        self.queue = []
        self.last = -1
        self.keys = Keys()
        self.skipped = self.applied = 0

    def send(self, tick, delay, keys):
        heappush(self.queue,(tick+delay,tick,keys))

    def read(self, tick):
        best = self.last
        count = 0
        while self.queue and self.queue[0][0] <= tick:
            _,sent,keys = heappop(self.queue)
            count += 1
            if sent > best:
                best,self.keys = sent,keys
        changed = best > self.last
        self.skipped += count-int(changed)
        self.last = best
        self.applied += int(changed)
        return self.keys


def run(name, profile, reverse, pattern, compensate=False):
    if (type(pattern) is not tuple or not 1 <= len(pattern) <= 60
            or any(type(d) is not int or not 0 <= d <= 60 for d in pattern)):
        raise ValueError("invalid tick offsets")
    trial,yaw = setup(name,profile,reverse)
    sim = Parkour(physics=PROFILES[profile],trial=trial)
    obs = sim.reset(yaw)
    q = Channel()
    # The predictor knows only the nominal delay, never future delivery times.
    model = DelayedGuide(Scenario(20,0,round(sum(pattern)/len(pattern)),yaw))
    def policy(obs):
        return steer(obs,model.heading_error(obs)) if compensate else rolling(obs)
    issued = tick = 0
    while True:
        if tick%3 == 0:
            q.send(tick,pattern[issued%len(pattern)],policy(obs))
            issued += 1
        keys = q.read(tick)
        next_tick = tick+3-tick%3
        if q.queue:
            next_tick = min(next_tick,q.queue[0][0])
        obs,_,done,info = sim.step(keys,ticks=next_tick-tick)
        tick += info["ticks"]
        if done:
            return dict(end=info["end"],ticks=tick,gates=len(sim.env.state.entries),
                        issued=issued,skipped=q.skipped,applied=q.applied,pending=len(q.queue))


def panel(pattern,compensate):
    results = [run(n,p,r,pattern,compensate)
               for n in ROUTES for p in PROFILES for r in (False,True)]
    return dict(outcomes=dict(Counter(r["end"] for r in results)),
                skipped=sum(r["skipped"] for r in results),
                gates=sum(r["gates"] for r in results))


if __name__ == "__main__":
    for name,pattern in PATTERNS.items():
        for predict in (False,True):
            print(json.dumps(dict(pattern=name,predict=predict,**panel(pattern,predict))),flush=True)
