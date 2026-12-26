"""Track landing and six consecutive follow-up ticks in delayed roof trials."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
from tools.landing_panel import coverage,scene
from tools.roof_challenge import cases,evaluate
from tools.urban_arena import Arena


class Window(Arena):
    def __init__(self,base,records,*,trial=None):
        self.records=records
        super().__init__(base.trial if trial is None else trial,physics=base.physics,spatial=base.spatial)

    def reset(self):
        self.records.clear()
        return super().reset()

    def step(self,action):
        state=super().step(action)
        if "land" in state.events:
            self.records.append(dict(tick=state.tick,pos=state.pos,speed=state.speed,
                                     support=[],left=None,reason=None))
        if self.records:
            contact=self.records[-1]
            dt=state.tick-contact["tick"]
            if dt<=6 and contact["left"] is None:
                if not state.grounded:
                    contact["left"]=dt
                    contact["reason"]="jump" if "jump" in state.events else "edge"
                else:
                    fraction=coverage(state.pos,self.course.boxes)
                    if fraction<=0:
                        raise RuntimeError("unsupported grounded state")
                    contact["support"].append(fraction)
        return state


@lru_cache(maxsize=1)
def plan():
    return cases(scene())


def measure(job):
    index,mode=job
    case=plan()[index]
    records=[]
    result=evaluate(scene(),case,index,mode,observer=lambda base:Window(base,records))
    if len(records)!=result["land"]:
        raise RuntimeError("landing count mismatch")
    return dict(index=index,mode=mode,case=case,result=result,contacts=records)


def jobs(start,stop,modes):
    for i in range(start,stop):
        for mode in modes:
            if mode!="pivot" or abs(plan()[i][4])==135:
                yield i,mode


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    parser.add_argument("--start",type=int,default=0)
    parser.add_argument("--count",type=int)
    parser.add_argument("--modes",nargs="+",choices=("baseline","candidate","aligned","pivot"),
                        default=("baseline","aligned","pivot"))
    args=parser.parse_args()
    end=args.start+args.count if args.count is not None else len(plan())
    if not 0<=args.start<end<=len(plan()) or len(set(args.modes))!=len(args.modes):
        parser.error("invalid panel")
    work=jobs(args.start,end,args.modes)
    if args.workers==1:
        for item in map(measure,work):
            print(json.dumps(item),flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for item in pool.map(measure,work,chunksize=2):
                print(json.dumps(item),flush=True)
