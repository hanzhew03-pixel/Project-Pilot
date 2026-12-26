"""Headless Breakwater. No renderer, game process, model or network dependencies."""
from functools import lru_cache
from math import floor, atan2, degrees
from pathlib import Path
from time import perf_counter
import json

from tools.check_observations import unique
from tools.pilot_sim import Course, HZ, STANDING, CROUCHED, _expanded
from tools.urban_arena import Trial, PUBLIC
from tools.parkour import Parkour
from tools.district import rolling
from tools.cadence import SUPPORTED_HZ
from dataclasses import replace

DATA=Path(__file__).with_name("breakwater.json")


def controller(obs,hz=20):
    """Choose a single action held over one complete decision interval."""
    if type(hz) is not int or hz not in SUPPORTED_HZ:
        raise ValueError("invalid control frequency")
    keys=rolling(obs)
    x,y,_=obs["goal"]
    angle=degrees(atan2(y,x))
    return replace(keys,yaw=max(-1.,min(1.,angle/(360//hz))))


class Spatial:
    """Conservative XY broad phase. Exact contact tests still use the original order."""
    reach=16
    cell=128

    def __init__(self,boxes):
        self.boxes=boxes
        self.hulls=tuple(tuple(_expanded(boxes,h)) for h in (STANDING,CROUCHED))
        # Per-map bounded caches, shared by all agents in the batch.
        self.moves=lru_cache(maxsize=1024)(self._moves)
        self.rays=lru_cache(maxsize=1024)(self._rays)

    def key(self,p):
        return floor(p[0]/self.cell),floor(p[1]/self.cell)

    def near(self,p):
        return self.moves(*self.key(p))

    def visible(self,p):
        return self.rays(*self.key(p))

    def _filter(self,boxes,i,j,margin):
        x,y=i*self.cell,j*self.cell
        return tuple((a,b) for a,b in boxes
                     if a[0]<=x+self.cell+margin and a[1]<=y+self.cell+margin
                     and b[0]>=x-margin and b[1]>=y-margin)

    def _moves(self,i,j):
        return tuple(self._filter(h,i,j,self.reach) for h in self.hulls)

    def _rays(self,i,j):
        # Eye/torso rays are 256 units. The vertical foot probe starts at most 64 ahead.
        return self._filter(self.boxes,i,j,257)


class Map:
    def __init__(self,path=DATA):
        data=json.loads(Path(path).read_bytes(),object_pairs_hook=unique)
        if (data["format"]!="breakwater-1" or data["up"]!="Z"
                or data["training_allowed"] is not False or data["status"]!="synthetic_only"
                or data["routes"].keys() & data["streets"].keys()):
            raise ValueError("unsupported training scene")
        self.data=data
        self.trials={}
        self.spatial=None
        for group,fall in (("routes","roof_fall_cutoff"),("streets","street_fall_cutoff")):
            for name,points in data[group].items():
                for rev in (False,True):
                    pts=points[::-1] if rev else points
                    course=Course(pts[0],3000,data[fall],data["colliders"])
                    gates=tuple((f"g{i}",p) for i,p in enumerate(pts[1:]))
                    trial=Trial(course,gates,frozenset(k for k,_ in gates))
                    (x,y,_),(u,v,_)=pts[:2]
                    yaw=degrees(atan2(v-y,u-x))
                    self.trials[name,rev]=(trial,yaw)
                    if self.spatial is None:
                        self.spatial=Spatial(course.boxes)
        if not self.trials:
            raise ValueError("empty scene")

    def runner(self,name,reverse=False,*,physics=PUBLIC,indexed=True,floor_distance=54):
        trial,yaw=self.trials[name,reverse]
        env=Parkour(trial=trial,physics=physics,spatial=self.spatial if indexed else None,
                    floor_distance=floor_distance)
        return env,yaw

    def play(self,name,reverse=False,*,physics=PUBLIC,indexed=True,hz=20):
        runner,yaw=self.runner(name,reverse,physics=physics,indexed=indexed)
        obs=runner.reset(yaw)
        while True:
            obs,_,done,_=runner.step(controller(obs,hz),ticks=HZ//hz)
            if done:
                return runner.env.state


def compare(scene,name,rev=False,physics=PUBLIC):
    """Compare every physical state, observation, reward and event without saving traces."""
    a,yaw=scene.runner(name,rev,physics=physics,indexed=False)
    b,_=scene.runner(name,rev,physics=physics)
    obs=a.reset(yaw)
    if obs!=b.reset(yaw):
        raise ValueError("reset disagreement")
    for tick in range(45*HZ):
        if tick%3==0:
            action=rolling(obs)
        result=a.step(action,ticks=1)
        if result!=b.step(action,ticks=1) or a.env.state!=b.env.state:
            raise ValueError(f"trajectory divergence at {name} {rev} {tick}")
        obs,_,done,_=result
        if done:
            return b.env.state
    raise RuntimeError("missing termination")


def benchmark(scene,name="steps",rounds=3):
    from statistics import median
    times={False:[],True:[]}
    end=None
    for indexed in (False,True):
        env,yaw=scene.runner(name,indexed=indexed)
        for i in range(rounds+1):
            start=perf_counter()
            obs=env.reset(yaw)
            while True:
                obs,_,done,_=env.step(rolling(obs),ticks=3)
                if done:
                    break
            elapsed=perf_counter()-start
            if end is not None and end!=env.env.state:
                raise RuntimeError("mismatched timing workloads")
            end=env.env.state
            if i:
                times[indexed].append(elapsed)
    if end.end!="finish":
        raise RuntimeError("unfinished benchmark")
    t0,t1=map(median,times.values())
    return dict(name=name,ticks=end.tick,rounds=rounds,full_s=t0,indexed_s=t1,
                speedup=t0/t1,indexed_ticks_per_second=end.tick/t1)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--benchmark",action="store_true")
    p.add_argument("--compare",action="store_true")
    p.add_argument("--hz",type=int,choices=SUPPORTED_HZ,default=20)
    args=p.parse_args()
    if args.hz!=20 and (args.compare or args.benchmark):
        p.error("reference comparison and benchmark use 20 Hz only")
    scene=Map()
    if args.benchmark:
        print(json.dumps(benchmark(scene)))
    else:
        for name,rev in scene.trials:
            result=compare(scene,name,rev) if args.compare else scene.play(name,rev,hz=args.hz)
            print(name,rev,result.end,result.tick,len(result.entries),flush=True)
            if result.end!="finish":
                raise SystemExit(1)
