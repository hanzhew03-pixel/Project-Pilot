"""From rest through wall start, kick, air jump, slide jump and stable touchdown."""
import csv
from itertools import product
import sys

from tools.contact_area import area
from tools.momentum_lab import fixture
from tools.pilot_sim import Action
from tools.roof_drill import CANDIDATE
from tools.urban_arena import PUBLIC
from tools.wall_chain import scenes
from tools.wall_margin import EDGE

MODES={"public":PUBLIC,"jump":CANDIDATE,"edge":EDGE}
STAGES=("jump","wall_start","wall_jump","air_jump","land","slide_jump","land")
MONITORED=set(STAGES)


def run(profile,scene,side,sign,kick,reset,delay,trace=None,*,drift=None,lag=0,period=1):
    if (any(type(v) is not int for v in (side,sign,kick,reset,delay)) or
            side not in (-1,1) or sign not in (-1,1) or not 35<=kick<=65 or
            not 2<=reset<=60 or not 0<=delay<=12):
        raise ValueError("bad timing or direction")
    if ((drift is not None and (type(drift) is not int or not 0<=drift<=200))
            or type(lag) is not int or not 0<=lag<=30 or (drift is None and lag)
            or type(period) is not int or not 1<=period<=12):
        raise ValueError("bad steering")
    env=fixture(scenes()[scene],(1421-sign*171,201*side,0),(0,0,0),MODES[profile])
    row=dict(profile=profile,scene=scene,side=side,sign=sign,kick=kick,reset=reset,delay=delay)
    stage=0
    turns=0
    turn=False
    hop=final=None
    support=1.
    zero=0
    status="timeout"
    for t in range(1,361):
        before=env.state
        if before.grounded:
            turn=False
        elif drift is not None and t>kick+lag and (t-kick-lag-1)%period==0:
            turn=before.vel[1]*side>drift
        turns+=int(turn)
        a=Action(forward=sign if t<=kick else 0,right=-side if turn else 0,
                 jump=t in (33,kick,kick+reset,hop),crouch=t>kick)
        s=env.step(a)
        if trace is not None:
            trace.append((a,s))
        if s.end:
            status=s.end
            break
        if s.wall and area(s.pos,env.course.boxes,s.wall)<=0:
            raise RuntimeError("invalid wall area")
        if t>=kick and s.speed<1e-8:
            zero+=1
        events=[e for e in s.events if e in MONITORED]
        if "slide_jump" in events:
            if not before.grounded or events!=["slide_jump","jump"]:
                raise RuntimeError("invalid slide jump")
            events.pop()
        if any(e!=STAGES[stage+i] for i,e in enumerate(events)
               if stage+i<len(STAGES)) or stage+len(events)>len(STAGES):
            status="miss_slide" if t==hop else "out_of_order"
            break
        stage+=len(events)
        if "land" in events:
            if hop is None:
                hop=t+delay+1
            else:
                final=t
        if t==kick and stage!=3:
            status="miss_kick"
            break
        if t==kick+reset and stage!=4:
            status="miss_reset"
            break
        if t==hop and stage!=6:
            status="miss_slide"
            break
        if final is not None:
            if not s.grounded:
                status="lost_support"
                break
            support=min(support,area(s.pos,env.course.boxes))
            if t==final+6:
                status=("thin_support" if support<.5 else
                        "stopped" if zero else "complete")
                break
    return dict(row,drift=drift,lag=lag,period=period,turns=turns,outcome=status,stage=stage,ticks=t,hop=hop,touchdown=final,
                support=support if final is not None else None,zero=zero,exit_speed=s.speed)


def matrix(steer=False):
    for args in product(MODES,("city",) if steer else ("isolated","city"),(-1,1),(-1,1),(35,44,52,60),
                        (12,24,36,48),(0,3,6,12)):
        if not steer:
            yield run(*args)
        else:
            for lag,period in product((0,6,12,18),(1,3,6,12)):
                yield run(*args,drift=20,lag=lag,period=period)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steer",action="store_true")
    args=parser.parse_args()
    writer=None
    for row in matrix(args.steer):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
