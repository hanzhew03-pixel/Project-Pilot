"""A fixed westbound alley gate. Judge traversal, not just speed after a turn."""
import csv
from itertools import product
import sys

from tools.momentum_lab import fixture
from tools.pilot_sim import Action
from tools.roof_drill import PROFILES
from tools.wall_chain import run,scenes

# Adjacent facades end at y=-319.5 and begin at -154. Hull radius is 12.
LOW,HIGH=-307.5,-166.
GATE=520.
FOLLOW=10


def margin(y):
    return min(y-LOW,HIGH-y)


def crossing(a,b):
    """Interpolate the centre's y at first westward crossing of the gate."""
    if a[0]>GATE>=b[0]:
        weight=(a[0]-GATE)/(a[0]-b[0])
        return a[1]+(b[1]-a[1])*weight
    return None


def trial(profile,detach,wait,lag,trace=None):
    if (type(detach) is not int or not 52<=detach<=65 or
            (lag is not None and (type(lag) is not int or not 0<=lag<=60))):
        raise ValueError("invalid approach or strafe delay")
    control=[]
    row=run(profile,-1,-1,detach,wait,assist=True,trace=control)
    env=fixture(scenes()["city"],(1592,-201,0),(0,0,0),PROFILES[profile])
    landed=gate=gap=lost=first=None
    safe=True
    for tick in range(1,row["second"]+73):
        old=env.state
        if tick<=row["hop"]:
            action=control[tick-1][0]
        else:
            strafe=lag is not None and tick>row["hop"]+lag and not old.grounded
            action=Action(right=int(strafe),crouch=True)
            if strafe and first is None:
                first=tick
        s=env.step(action)
        if trace is not None:
            trace.append((action,s))
        if s.end or "air_jump" in s.events:
            raise RuntimeError("unexpected exit")
        if tick<=row["hop"]:
            if s!=control[tick-1][1]:
                raise RuntimeError("approach changed")
            continue
        if s.vel[0]>=0 and lost is None:
            lost=tick
        if "land" in s.events and landed is None:
            landed=tick
        y=crossing(old.pos,s.pos)
        if gate is None and y is not None:
            gate=tick
            gap=margin(y)
        if gate is not None:
            safe=safe and gap>0 and s.grounded and margin(s.pos[1])>0 and s.vel[0]<0
            if tick==gate+FOLLOW:
                break
    if landed is None:
        raise RuntimeError("missing landing")
    return dict(profile=profile,detach=detach,wait=wait,lag=lag,hop=row["hop"],
                first=first,landed=landed,blocked=lost,gate=gate,gap=gap,
                passed=bool(gate is not None and safe and tick==gate+FOLLOW and lost is None),
                end_tick=tick,x=s.pos[0],y=s.pos[1],west=-s.vel[0])


def matrix(dense=False):
    cases=(product(PROFILES,range(52,66),range(13),(None,0,3,5,6)) if dense else
           product(PROFILES,(52,60,65),(0,1,3,6,12),(None,0,3,6,9,12,18,24,30,36)))
    for args in cases:
        yield trial(*args)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dense",action="store_true")
    args=parser.parse_args()
    writer=None
    for row in matrix(args.dense):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
