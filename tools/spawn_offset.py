"""Stress first-heading and full-route movement from shifted roof starts."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from math import sin,cos,atan2
import argparse
import csv
import random
import sys

from tools.pilot_sim import _blocked
from tools.landing_panel import coverage
from tools.roof_drill import PROFILES
from tools.stream_panel import measure,scene,Window


def shifted(base,lateral):
    if type(lateral) is not int or abs(lateral)>48:
        raise ValueError("invalid lateral offset")
    x,y,z=base.course.spawn
    a,b,_=base.trial.targets[0][1]
    yaw=atan2(b-y,a-x)
    start=(x-sin(yaw)*lateral,y+cos(yaw)*lateral,z)
    if coverage(start,base.course.boxes)<1-1e-6 or _blocked(start,base.hulls[0]):
        raise ValueError("unsafe synthetic spawn")
    return replace(base.trial,course=replace(base.course,spawn=start))


def scenarios():
    rng=random.Random(270987)
    items=[]
    for p,h,n,r,d,kind in product(PROFILES,(10,15,20,30,60),scene().data["routes"],
                                  (False,True),(-36,-12,12,36),("wide","burst")):
        angle=rng.randint(-180,179)
        items.append(((p,h,n,r,angle,kind),d))
    rng.shuffle(items)
    return items


def trial(job):
    i,(case,lateral)=job
    p,h,n,r,offset,kind=case
    def record(base,contacts):
        trial=shifted(base,lateral)
        return Window(base,contacts,trial=trial)
    row=dict(index=i,profile=p,hz=h,route=n,reverse=r,angle=offset,lateral=lateral,pattern=kind)
    for distance in (42,54):
        result=measure(50000+i,case,"combined",recorder=record,floor_distance=distance)
        for key in ("end","ticks","gates","air","low","edge","lands"):
            row[f"d{distance}_{key}"]=result[key]
    return row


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
    args=p.parse_args()
    tasks=enumerate(scenarios())
    if args.workers==1:
        export(map(trial,tasks))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            export(pool.map(trial,tasks,chunksize=2))
