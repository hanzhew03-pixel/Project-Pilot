"""Check actual body overlap while crossing the exchange's corners and roof edge."""
import csv
from dataclasses import replace
from itertools import product
import sys

from tools.contact_area import area
from tools.landing_panel import coverage
from tools.momentum_lab import fixture
from tools.pilot_sim import Action
from tools.roof_drill import CANDIDATE
from tools.urban_arena import _contact
from tools.wall_chain import scenes

EDGE=replace(CANDIDATE,straight_accel=3000,air_takeoff=240,
             kick_normal=205,kick_vertical=230,held_kick_min=150,horizontal_cap=500,
             wall_decay=4,wall_limit=90,wall_speed=380,wall_entry_ticks=7)
MODES={"reference":CANDIDATE,"edge":EDGE}


def trial(profile,axis,side,sign,height,vz,speed,detach,trace=None,*,guard=None):
    if guard is not None and (type(guard) is not int or not 0<=guard<=60):
        raise ValueError("bad delay")
    physics=MODES[profile]
    scene=scenes()["city"]
    pos=(1421+197*side,-175*sign,height) if axis==0 else (1421-171*sign,201*side,height)
    dx,dy=(0,sign) if axis==0 else (sign,0)
    env=fixture(scene,pos,(dx*speed,dy*speed,vz),physics)
    boxes=env.course.boxes
    consecutive=longest=low=touch=0
    minimum=1.
    kicked=None
    event="timeout"
    for tick in range(1,121):
        old=env.state
        jump=tick==detach
        if guard is not None and detach<=tick<=detach+guard:
            face=_contact(old.pos,env.hulls[0])
            jump=bool(face and area(old.pos,boxes,face)>=.5)
        s=env.step(Action(dx,dy,jump=jump))
        if s.end:
            raise RuntimeError("early termination")
        if s.grounded:
            foot=area(s.pos,boxes)
            if foot<=0 or abs(foot-coverage(s.pos,boxes))>1e-7:
                raise RuntimeError("invalid ground support")
        if "wall_jump" in s.events:
            before=_contact(old.pos,env.hulls[0])
            if not before:
                raise RuntimeError("kick without surface")
            kicked=area(old.pos,boxes,before)
            if kicked<=0:
                raise RuntimeError("kick without contact area")
        if s.wall:
            fraction=area(s.pos,boxes,s.wall,s.crouched)
            if fraction<=0:
                raise RuntimeError("wall without contact area")
            touch+=1
            minimum=min(minimum,fraction)
            low+=int(fraction<.5)
            consecutive=consecutive+1 if fraction>=.5 else 0
            longest=max(longest,consecutive)
        else:
            consecutive=0
        if trace is not None:
            trace.append(s)
        if not s.wall:
            event=("kick" if kicked is not None else "land" if s.grounded else
                   "air_jump" if "air_jump" in s.events else "lost")
            break
    return dict(profile=profile,axis=axis,side=side,sign=sign,height=height,vz=vz,speed=speed,
                detach=detach,guard=guard,exit=event,ticks=tick,touch=touch,low=low,
                minimum=minimum if touch else None,longest_half=longest,kick_area=kicked)


def matrix(guards=(None,)):
    for args in product(MODES,(0,1),(-1,1),(-1,1),(50,130,210,232.75),
                        (-80,0,180),(180,260,400),(1,7,32,54,75)):
        for guard in guards:
            yield trial(*args,guard=guard)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guard",action="store_true")
    args=parser.parse_args()
    writer=None
    for row in matrix((None,0,6,12,24) if args.guard else (None,)):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
