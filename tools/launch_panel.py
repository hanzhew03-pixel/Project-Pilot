"""Compare first-gate access from distinct roof starts under yaw and input delay."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import random
import sys

from tools.roof_channel import run
from tools.support_window import Arena,scene,coverage
from tools.roof_drill import PROFILES


class Reached(Exception):
    pass


class FirstGate(Arena):
    def __init__(self,base,result):
        self.result=result
        super().__init__(base.trial,physics=base.physics,spatial=base.spatial)

    def step(self,action):
        state=super().step(action)
        row=self.result
        if "land" in state.events:
            row["lands"]+=1
            if row["lands"]==1:
                row["height_error"]=state.pos[2]-self.trial.targets[0][1][2]
                row["support"]=coverage(state.pos,self.course.boxes)
                row["landing"]=state.tick
        if "air_jump" in state.events:
            row["air"]+=1
        if state.entries or state.end or state.tick>=300:
            row["ticks"]=state.tick
            row["outcome"]="gate" if state.entries else state.end or "cutoff"
            raise Reached
        return state


def starts(city):
    distinct={}
    for key,(trial,_) in city.trials.items():
        if key[0] in city.data["routes"]:
            distinct.setdefault((trial.course.spawn,trial.targets[0][1]),key)
    return tuple(distinct.values())


def schedule(kind,seed):
    if kind=="delay":
        return (4,)
    if kind=="clump":
        return (2,9,9,1,6,0,2,0,0,4)
    if kind=="random":
        rng=random.Random(360920+seed)
        return tuple(rng.randrange(11) for _ in range(59))
    if kind=="smooth":
        return (0,)
    if kind=="burst":
        return (0,0,0,8,8,8,0)
    if kind=="jitter":
        rng=random.Random(93000+seed)
        return tuple(rng.randrange(9) for _ in range(47))
    raise ValueError("unknown schedule")


def test_pair(item):
    index,case=item
    (name,reverse),profile,hz,offset,kind=case
    lag=schedule(kind,index)
    output=dict(index=index,route=name,reverse=reverse,profile=profile,hz=hz,
                offset=offset,pattern=kind)
    for prefix in ("aligned","pivot","rear"):
        row=dict(lands=0,height_error=None,support=None,landing=None,air=0)
        try:
            run(scene(),name,reverse,profile,hz,offset,lag,True,retain=True,align=True,
                pivot=prefix=="pivot",rear_only=prefix=="rear",observer=lambda base:FirstGate(base,row))
        except Reached:
            output.update({prefix+"_"+k:v for k,v in row.items()})
        else:
            raise RuntimeError("missing first-gate result")
    return output


def matrix(extra=False):
    if extra:
        angles=[s*d for d in (5,30,60,80,86,88,89,90,91,92,95,100,110,125,145,160,175)
                for s in (-1,1)]
        return enumerate(product(starts(scene()),PROFILES,(10,15,20,30),angles,("delay","clump","random")))
    angles=[0,180]+[s*d for d in (14,15,16,44,45,46,75,89,90,91,120,135,150,179) for s in (-1,1)]
    return enumerate(product(starts(scene()),PROFILES,(10,20,30),angles,("smooth","burst","jitter")))


def export(rows):
    writer=None
    for row in rows:
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    p.add_argument("--extra",action="store_true",help="use distinct delays and more near-side angles")
    args=p.parse_args()
    if args.workers==1:
        export(map(test_pair,matrix(args.extra)))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            export(pool.map(test_pair,matrix(args.extra),chunksize=8))
