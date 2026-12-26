"""Test an optional lateral air command after the second launch, using short local rays."""
from itertools import product
from math import copysign
import csv
import sys
from tools.parkour import _ray
from tools.wall_chain import run,scenes
from tools.momentum_lab import fixture
from tools.roof_drill import PROFILES
from tools.pilot_sim import Action


def choose(before,spatial,distance):
    """Only intervene when one component remains and the path ahead is blocked."""
    x,y,_=before.vel
    if before.grounded or bool(x)==bool(y):
        return None
    normal=(copysign(1.,x),0.,0.) if x else (0.,copysign(1.,y),0.)
    origin=before.pos
    boxes=spatial.visible(origin)
    eye=origin[0],origin[1],origin[2]+16
    if _ray(eye,normal,boxes,distance)>=distance:
        return None
    sides=[(-normal[1],normal[0],0.),(normal[1],-normal[0],0.)]
    choices=[(_ray(eye,d,boxes,96.),d) for d in sides]
    room,direction=max(choices)
    if room<36:
        return None
    return Action(direction[0],direction[1],crouch=True)


def follow(row,trace,distance,delay=0):
    if type(distance) is not int or not 1<=distance<=256:
        raise ValueError("bad distance")
    if type(delay) is not int or not 0<=delay<=60:
        raise ValueError("bad delay")
    if not trace or trace[-1][1].tick!=row["second"]:
        raise ValueError("incomplete reference")
    scene=scenes()[row["scene"]]
    side,sign=row["side"],row["sign"]
    env=fixture(scene,(1421-sign*171,201*side,0),(0,0,0),PROFILES[row["profile"]])
    held=start=pending=issued=None
    stopped=0
    for original,expected in trace:
        if expected.tick!=env.state.tick+1:
            raise RuntimeError("bad reference clock")
        if expected.tick>row["hop"]:
            if pending is None:
                pending=choose(env.state,scene.spatial,distance)
                if pending is not None:
                    issued=expected.tick
            if pending is not None and expected.tick==issued+delay:
                held=pending
                start=expected.tick
        s=env.step(held or original)
        if s.end or "air_jump" in s.events:
            raise RuntimeError("unexpected termination or air jump")
        if held is None and s!=expected:
            raise RuntimeError("unmodified prefix mismatch")
        if s.tick>row["hop"]:
            stopped+=int(s.speed<1e-8)
            if "land" in s.events:
                break
    else:
        raise RuntimeError("did not reach second landing on benchmark clock")
    _,last=trace[-1]
    return dict(distance=distance,delay=delay,issued=issued,intervention=start,after=s.speed,stopped=stopped,
                before_stopped=sum(v.tick>row["hop"] and v.speed<1e-8 for _,v in trace),
                tick_delta=s.tick-last.tick,progress=(s.pos[0]-last.pos[0])*sign,
                lateral=(s.pos[1]-last.pos[1])*side)


def matrix(delays=(0,)):
    for args in product(PROFILES,(-1,1),(-1,1),(35,39,44,52,60,65),(0,1,3,6,12)):
        trace=[]
        row=run(*args,trace=trace,assist=True)
        for distance,delay in product((36,72,144),delays):
            yield {**row,**follow(row,trace,distance,delay)}


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--latency",action="store_true")
    args=parser.parse_args()
    writer=None
    for row in matrix((0,3,6,9,12,18) if args.latency else (0,)):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
