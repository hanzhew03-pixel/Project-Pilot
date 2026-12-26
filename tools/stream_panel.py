"""Replay identical, nonperiodic per-command delays in the original headless city."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import random
from tools.roof_channel import run
from tools.roof_challenge import air_events
from tools.roof_drill import PROFILES
from tools.support_report import describe
from tools.support_window import scene,Window


def plan():
    jobs=list(product(PROFILES,(10,15,20,30),scene().data["routes"],(False,True),
                      (-170,-107,-86,-38,38,86,107,170),("short","wide","burst")))
    random.Random(270956).shuffle(jobs)
    return jobs


def stream(pattern,seed):
    rng=random.Random(910000+seed)
    remaining=0
    while True:
        if pattern=="short":
            yield rng.randrange(4)
        elif pattern=="wide":
            yield rng.randrange(11)
        elif pattern=="burst":
            if remaining==0 and rng.random()<.04:
                remaining=rng.randrange(2,6)
            if remaining:
                remaining-=1
                yield rng.randrange(7,13)
            else:
                yield rng.randrange(3)
        else:
            raise ValueError("bad pattern")


MODES=("aligned","rear","ground","pivot","turn","local","combined")


def measure(idx,case,mode,trace=None,recorder=Window,*,floor_distance=54):
    if mode not in MODES:
        raise ValueError("invalid mode")
    p,hz,n,r,offset,kind=case
    contacts=[]
    if trace is None:
        trace=[]
    result=run(scene(),n,r,p,hz,offset,"ideal",True,trace,retain=True,align=True,
               rear_only=mode not in ("aligned","pivot"),pivot=mode=="pivot",
               continue_turn=mode in ("turn","combined"),local_jump=mode in ("local","combined"),
               floor_distance=floor_distance,
               latency=stream(kind,idx),ground_only=mode=="ground",
               observer=lambda b:recorder(b,contacts))
    details=[describe(c,result["ticks"]) for c in contacts]
    result.update(air=len(air_events(trace)),lands=len(details),
                  low=sum(d["minimum"]<.5 for d in details),
                  edge=sum(d["outcome"]=="edge" for d in details))
    if result["issued"]!=result["applied"]+result["pending"]+result["skipped"]:
        raise RuntimeError("unbalanced input counts")
    return result


def trial(job):
    i,c,modes=job
    return dict(index=i,case=c,**{m:measure(i,c,m) for m in modes})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    p.add_argument("--modes",nargs="+",choices=MODES,
                   default=["aligned","rear","ground"])
    p.add_argument("--index",type=int)
    args=p.parse_args()
    cases=plan()
    if args.index is not None and not 0<=args.index<len(cases):
        p.error("invalid scenario index")
    tasks=[(i,c,args.modes) for i,c in enumerate(cases) if args.index in (None,i)]
    if args.workers==1:
        for row in map(trial,tasks):
            print(json.dumps(row),flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for row in pool.map(trial,tasks,chunksize=2):
                print(json.dumps(row),flush=True)
