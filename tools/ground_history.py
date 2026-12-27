"""Sensitivity of early straight movement to unknown key onset within an observation."""
from dataclasses import replace
from math import dist,hypot,ceil
from pathlib import Path
import json
import argparse

from tools.control_history import load
from tools.jump_phase import envelope
from tools.momentum_lab import fixture
from tools.pilot_sim import Action,HZ,RUN_SPEED
from tools.urban_arena import PUBLIC
from tools.wall_chain import scenes

RATES=(1200,1800,2100,2400,2700,3000,3300)


def simulate(rate):
    env=fixture(scenes()["isolated"],(0,0,0),(0,0,0),replace(PUBLIC,straight_accel=rate))
    drive=[env.step(Action(forward=1)) for _ in range(36)]
    if drive[-1].speed!=RUN_SPEED or any(not s.grounded for s in drive):
        raise ValueError("missing steady state")
    brake=[]
    for _ in range(30):
        s=env.step(Action())
        brake.append(s)
        if not s.speed:
            break
    if s.speed or not s.grounded:
        raise ValueError("missing stop")
    return drive,dict(top=drive[-1].speed,at_cap=next(s.tick for s in drive if s.speed==RUN_SPEED),
                      stop_ticks=len(brake),stop_distance=s.pos[0]-drive[-1].pos[0])


def extract(rows):
    a,b=rows[10:12]
    speed=hypot(*b["velocity"][:2])
    delta=b["time_s"]-a["time_s"]
    distance=dist(a["position"][:2],b["position"][:2])
    if (not a["grounded"] or not b["grounded"] or hypot(*a["velocity"][:2])>1 or
            not .09<=delta<=.13 or distance<=0 or speed<=0):
        raise ValueError("bad start")
    release=rows[14]
    if not release["grounded"]:
        return (delta,speed,distance),None
    if (not all(r["grounded"] and r["position"][2]==release["position"][2]
                for r in rows[14:17]) or hypot(*rows[16]["velocity"][:2])>1 or
            hypot(*rows[15]["velocity"][:2])<=1 or
            abs(hypot(*release["velocity"][:2])-RUN_SPEED)>.1):
        raise ValueError("bad braking window")
    return (delta,speed,distance),(rows[16]["time_s"]-release["time_s"],
                                  dist(rows[16]["position"][:2],release["position"][:2]))


def discrepancy(drive,start,extra):
    """Most favorable full tick. Never minimize speed and distance separately."""
    dt,v,x=start
    # Archive timestamps round about 100 and 116.667 ms. Give the simulator
    # up to the next step and, in a separate stress case, two extra steps.
    n=ceil(dt*HZ-1e-3)+extra
    if not 1<=n<=len(drive):
        raise ValueError("bad step budget")
    return min(max(abs(s.speed/v-1),abs(s.pos[0]/x-1)) for s in drive[:n])


def trajectory_error(drive,rows,jitter=0):
    """Compare four checkpoints under one first tick and ordered later readings."""
    base=rows[10]
    if not all(r["grounded"] for r in rows[10:15]):
        raise ValueError("in-air motion must be analyzed separately")
    if type(jitter) is not int or jitter not in (0,1,2):
        raise ValueError("bad jitter")
    ticks=[]
    for r in rows[11:15]:
        t=(r["time_s"]-base["time_s"])*HZ
        if abs(t-round(t))>.001:
            raise ValueError("archive timestamp off tick grid")
        ticks.append(round(t))
    if any(b-a<=2*jitter for a,b in zip(ticks,ticks[1:])):
        raise ValueError("overlapping observation windows")
    def err(state,r):
        v=hypot(*r["velocity"][:2])
        x=dist(r["position"][:2],base["position"][:2])
        if not (v>0 and x>0):
            raise ValueError("stationary checkpoint")
        return max(abs(state.speed/v-1),abs(state.pos[0]/x-1))
    def cost(lag):
        errors=[]
        for i,(k,r) in enumerate(zip(ticks,rows[11:15])):
            radius=jitter if i else 0
            low,high=k-lag-radius,k-lag+radius
            if low<1 or high>len(drive):
                raise ValueError("bad checkpoint")
            errors.append(min(err(drive[t-1],r) for t in range(low,high+1)))
        return max(errors)
    return min(cost(lag) for lag in range(ticks[0]))


def evaluate(records):
    records=list(records)
    rows=[extract(r) for r in records]
    starts=[s for s,b in rows]
    stops=[b for s,b in rows if b]
    if len(starts)!=4 or len(stops)!=3:
        raise ValueError("unexpected cohort")
    metrics={}
    for rate in RATES:
        drive,summary=simulate(rate)
        for label,extra in (("nominal",0),("two_extra",2)):
            err=[discrepancy(drive,s,extra) for s in starts]
            summary[label]=dict(joint_error=envelope(err),within_ten=sum(e<=.1 for e in err))
        summary["stop_distance_error"]=envelope(
            [abs(summary["stop_distance"]/d-1) for t,d in stops])
        for margin in range(3):
            curve=[trajectory_error(drive,r,margin) for r,(_,b) in zip(records,rows) if b]
            summary["curve_"+str(margin)]=dict(worst=envelope(curve),within_ten=sum(v<=.1 for v in curve))
        metrics[rate]=summary
    return dict(origin="052_diagnostic_only",independent=False,training_allowed=False,
                starts=len(starts),stops=len(stops),speed=envelope([v for dt,v,x in starts]),
                distance=envelope([x for dt,v,x in starts]),
                brake_distance=envelope([x for t,x in stops]),
                brake_sample_time=envelope([t for t,x in stops]),models=metrics)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    print(json.dumps(evaluate(load(parser.parse_args().root)),allow_nan=False))
