"""Link two alley gates with a grounded slide jump and a lateral correction."""
import csv
from itertools import product
from math import isfinite
import sys

from tools.alley_pass import trial,LOW,HIGH,FOLLOW
from tools.momentum_lab import fixture
from tools.pilot_sim import Action,HZ
from tools.urban_arena import AIR_PROJECTION
from tools.roof_drill import PROFILES
from tools.wall_chain import scenes

# At x=165 the next hull closes the northern part of the lane.
EXIT=135.
NARROW=-224.5


def steer(y,vy,target=-261.):
    """Brake for the target. Only uses current lateral location and velocity."""
    error=target-y
    desired=max(-90.,min(90.,4*error))
    return int(desired-vy>4)-int(desired-vy< -4)


def predict(y,vy,interval,accel,target=-261.,drift=.25):
    """Score left, neutral and right after one held command plus a short drift."""
    def cost(key):
        pos,v=y,vy
        for _ in range(interval):
            v+=key*min(accel/HZ,max(0.,AIR_PROJECTION-v*key))
            pos+=v/HZ
        return abs(pos+drift*v-target)
    return min((0,-1,1),key=cost)


def link(profile,detach,wait,lag=0,mode="feedback",interval=1,trace=None,*,bias_y=0.,bias_v=0.):
    if any(type(x) not in (float,int) or not -100<=x<=100 or not isfinite(x)
           for x in (bias_y,bias_v)):
        raise ValueError("invalid lateral sensor bias")
    if mode not in ("coast","jump","feedback","predict","long") or type(interval) is not int or not 1<=interval<=12:
        raise ValueError("invalid controller")
    path=[]
    r=trial(profile,detach,wait,lag,trace=path)
    if not r["passed"]:
        raise ValueError("approach did not pass first gate")
    env=fixture(scenes()["city"],(1592,-201,0),(0,0,0),PROFILES[profile])
    # Only the prefix through the first gate is retained. No future state is input.
    for a,expected in path[:r["gate"]]:
        s=env.step(a)
        if s!=expected:
            raise RuntimeError("prefix mismatch")
    start=s.tick
    hop=land=loss=gate=None
    gap=float("inf")
    right=0
    for step in range(1,111):
        old=env.state
        if not old.grounded and step>=2 and (step-2)%interval==0:
            y_obs=old.pos[1]+bias_y
            v_obs=old.vel[1]+bias_v
            if mode=="feedback":
                right=steer(y_obs,v_obs)
            elif mode in ("predict","long"):
                right=predict(y_obs,v_obs,interval,PROFILES[profile].air_accel,
                              drift=.60 if mode=="long" else .25)
        jump=mode!="coast" and step==1
        a=Action(right=right if not old.grounded else 0,jump=jump,crouch=True)
        s=env.step(a)
        if trace is not None:
            trace.append((a,s))
        if s.end or "air_jump" in s.events:
            raise RuntimeError("unexpected termination or air jump")
        if jump:
            if "slide_jump" not in s.events:
                raise RuntimeError("expected a grounded slide jump")
            hop=s.tick
        if "land" in s.events:
            land=s.tick
        x,y,_=s.pos
        gap=min(gap,y-LOW,(NARROW if x<=165 else HIGH)-y)
        if loss is None and s.vel[0]>=0:
            loss=s.tick
        if gate is None and x<=EXIT:
            gate=s.tick
        if gate is not None and s.tick==gate+FOLLOW:
            break
    passed=bool(gate and gate+FOLLOW==s.tick and s.grounded and gap>0 and
                loss is None and (mode=="coast" or (land and land<=gate)))
    return dict(profile=profile,detach=detach,wait=wait,lag=lag,mode=mode,interval=interval,
                start=start,hop=hop,land=land,loss=loss,gate=gate,passed=passed,
                gap=gap,end=s.tick,x=s.pos[0],y=s.pos[1],west=-s.vel[0])


def matrix(dense=False):
    if dense:
        for args in product(PROFILES,range(52,66),range(13),(0,3),("long",),(6,12)):
            yield link(*args)
        return
    for args in product(PROFILES,(52,60,65),(0,1,3,6,12),(0,3)):
        for mode in ("coast","jump","feedback","predict","long"):
            for interval in ((1,2,3,4,6,12) if mode in ("feedback","predict","long") else (1,)):
                yield link(*args,mode,interval)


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
