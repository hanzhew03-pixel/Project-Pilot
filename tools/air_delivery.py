"""Cross-check delayed air jumps against individual pre/post simulation states."""
import argparse
import csv
from functools import lru_cache
import json
from math import isclose
from pathlib import Path
import sys
from tools.pilot_sim import HZ,TAKEOFF
from tools.roof_challenge import air_events
from tools.stream_panel import measure,plan,Window


@lru_cache(maxsize=1)
def cases():
    return plan()


def check_impulse(before,after,action,gravity):
    if (not action.jump or before.jump_held or before.grounded or before.grace
            or not before.air_jump or after.air_jump or after.tick!=before.tick+1
            or "air_jump" not in after.events):
        raise ValueError("invalid air jump transition")
    vz=TAKEOFF-gravity/HZ
    z=before.pos[2]+(TAKEOFF+vz)/(2*HZ)
    if not (isclose(after.vel[2],vz,abs_tol=1e-8,rel_tol=0.) and
            isclose(after.pos[2],z,abs_tol=1e-8,rel_tol=0.)):
        raise ValueError("non-ballistic step; check collision before interpreting impulse")


def inspect(index,mode,expected=None):
    records=[]
    class Audit(Window):
        departure=None
        reason=None
        def step(self,action):
            old=self.state
            state=super().step(action)
            if old.grounded and not state.grounded:
                self.departure=state.tick
                self.reason="jump" if "jump" in state.events else "edge"
            if "air_jump" in state.events:
                check_impulse(old,state,action,self.physics.gravity)
                if self.departure is None:
                    raise ValueError("no prior departure")
                records.append(dict(index=index,mode=mode,departure=self.departure,
                                    reason=self.reason,step=state.tick,
                                    pre_vz=old.vel[2],post_vz=state.vel[2],
                                    gravity=self.physics.gravity))
            return state
    trace=[]
    result=measure(index,cases()[index],mode,trace,Audit)
    if expected is not None and result!=expected:
        raise ValueError("replay mismatch")
    for hit,event in zip(records,air_events(trace),strict=True):
        if not (event["grounded_at_issue"] and not event["grounded_at_delivery"]
                and event["issued"]<hit["departure"]<=event["applied"]==hit["step"]-1):
            raise ValueError("delivery and simulation disagree")
        hit.update(event)
    return records


def read(stream,mode):
    seen=set()
    for text in stream:
        item=json.loads(text)
        i=item["index"]
        if (type(i) is not int or i in seen or not 0<=i<len(cases())
                or tuple(item["case"])!=cases()[i]):
            raise ValueError("unexpected case")
        seen.add(i)
        if item[mode]["air"]:
            yield from inspect(i,mode,item[mode])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("--mode",choices=("aligned","rear","pivot","turn"),default="rear")
    args=parser.parse_args()
    with args.input.open(encoding="utf-8-sig") as f:
        writer=None
        for row in read(f,args.mode):
            if writer is None:
                writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
