"""Measure actual landing support in the headless city, without changing movement."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import sys
from time import perf_counter

from tools.breakwater import Map,controller
from tools.pilot_sim import HZ,RADIUS
from tools.roof_drill import PROFILES
from tools.urban_arena import Arena


def coverage(pos,boxes):
    """Union area of horizontal coplanar support under a square footprint."""
    x,y,z=pos
    rects=[]
    for (a,b,_),(u,v,h) in boxes:
        if h!=z:
            continue
        lo,hi=max(a,x-RADIUS),min(u,x+RADIUS)
        bottom,top=max(b,y-RADIUS),min(v,y+RADIUS)
        if lo<hi and bottom<top:
            rects.append((lo,hi,bottom,top))
    cuts=sorted({i for r in rects for i in r[:2]})
    area=0.
    for left,right in zip(cuts,cuts[1:]):
        end=y-RADIUS
        for low,high in sorted((b,t) for l,r,b,t in rects if l<=left and right<=r):
            area+=(right-left)*max(0.,high-max(low,end))
            end=max(end,high)
    return min(1.,area/(4*RADIUS**2))


class Recorder(Arena):
    def reset(self):
        self.contacts=[]
        return super().reset()

    def step(self,action):
        state=super().step(action)
        if "land" in state.events:
            support=coverage(state.pos,self.course.boxes)
            if support<=0:
                raise RuntimeError("landing without positive support")
            self.contacts.append(dict(tick=state.tick,x=state.pos[0],y=state.pos[1],z=state.pos[2],
                                      speed=state.speed,initial=support,after3=None,after6=None))
        for record in reversed(self.contacts):
            dt=state.tick-record["tick"]
            if dt>6:
                break
            if dt in (3,6):
                record[f"after{dt}"]=coverage(state.pos,self.course.boxes) if state.grounded else 0.
        return state


@lru_cache(maxsize=1)
def scene():
    return Map()


def run(case):
    profile,name,reverse,hz=case
    city=scene()
    sim,yaw=city.runner(name,reverse,physics=PROFILES[profile])
    sim.env=Recorder(sim.env.trial,physics=PROFILES[profile],spatial=city.spatial)
    obs=sim.reset(yaw)
    while True:
        obs,_,done,_=sim.step(controller(obs,hz),ticks=HZ//hz)
        if done:
            s=sim.env.state
            return dict(profile=profile,route=name,reverse=reverse,hz=hz,
                        end=s.end,ticks=s.tick,contacts=sim.env.contacts)


def plan():
    return [(p,n,r,h) for p in PROFILES for n in scene().data["routes"]
            for r in (False,True) for h in (10,20,30)]


def batch(workers):
    cases=plan()
    start=perf_counter()
    if workers==1:
        rows=list(map(run,cases))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            rows=list(pool.map(run,cases))
    seconds=perf_counter()-start
    ticks=sum(row["ticks"] for row in rows)
    print(f"{workers} workers {len(rows)} trials {ticks} ticks {seconds:.3f} s "
          f"{ticks/seconds:.0f} ticks/s",file=sys.stderr)
    return rows


def export(rows,stream):
    writer=None
    for row in rows:
        if row["end"]!="finish" or not row["contacts"]:
            raise RuntimeError("incomplete roof run")
        for hit in row["contacts"]:
            item={k:v for k,v in row.items() if k!="contacts"}
            item.update(hit)
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=list(item),lineterminator="\n")
                writer.writeheader()
            writer.writerow(item)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    parser.add_argument("--compare",action="store_true")
    args=parser.parse_args()
    rows=batch(args.workers)
    if args.compare and args.workers>1 and rows!=batch(1):
        raise RuntimeError("parallel mismatch")
    export(rows,sys.stdout)
