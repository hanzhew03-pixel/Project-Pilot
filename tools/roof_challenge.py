"""Fixed synthetic challenge set. Emit JSON lines for paired, offline comparisons."""
import argparse
from itertools import product
import json
import random

from tools.roof_channel import Map,PROFILES,run


def cases(scene):
    rows=list(product(PROFILES,(10,15,20,30),scene.data["routes"],(False,True),
                      (-135,-75,-30,-10,10,30,75,135),
                      ("smooth","burst","spike","lag","variable")))
    random.Random(89417).shuffle(rows)
    return rows


def delays(pattern,index):
    rng=random.Random(892700+index)
    if pattern=="variable":
        return tuple(rng.randrange(8) for _ in range(53))
    return dict(smooth=(2,),burst=(0,0,0,8,8,8,0),spike=(15,0,1,2,2,0,3,1,0),
                lag=(6,))[pattern]


def air_events(trace):
    by_time={}
    events=[]
    for row in trace:
        by_time[row["t"]]=row
        if "air_jump" in row["events"]:
            sent=by_time[row["last"]]
            events.append(dict(issued=sent["t"],applied=row["t"],delay=row["t"]-sent["t"],
                               grounded_at_issue=sent["ground"],grounded_at_delivery=row["ground"]))
    return events


def evaluate(scene,case,index,mode,*,audit=False,observer=None):
    if mode not in ("baseline","candidate","aligned","pivot","rear"):
        raise ValueError("unknown policy")
    profile,hz,name,reverse,offset,pattern=case
    trace=[]
    adjust=mode!="baseline"
    result=run(scene,name,reverse,profile,hz,offset,delays(pattern,index),adjust,trace,
               retain=adjust,align=mode in ("aligned","pivot","rear"),pivot=mode=="pivot",
               observer=observer,rear_only=mode=="rear")
    if result["issued"]!=result["applied"]+result["pending"]+result["skipped"]:
        raise RuntimeError("unbalanced input channel")
    for e in ("air_jump","jump","land","wall_jump"):
        result[e]=sum(row["events"].count(e) for row in trace)
    if audit:
        result["air_events"]=air_events(trace)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("baseline","candidate","aligned","pivot","rear"),default="aligned")
    parser.add_argument("--wide",action="store_true",help="only offsets of plus or minus 135 degrees")
    parser.add_argument("--start",type=int,default=0)
    parser.add_argument("--count",type=int)
    parser.add_argument("--audit",action="store_true",help="include air-jump delivery trace")
    args=parser.parse_args()
    scene=Map()
    rows=cases(scene)
    stop=len(rows) if args.count is None else args.start+args.count
    if not 0<=args.start<stop<=len(rows):
        parser.error("invalid slice")
    for index in range(args.start,stop):
        case=rows[index]
        if args.wide and abs(case[4])!=135:
            continue
        print(json.dumps(dict(index=index,case=case,mode=args.mode,
                              result=evaluate(scene,case,index,args.mode,audit=args.audit))),flush=True)
