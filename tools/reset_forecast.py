"""Vertical replay after a single training-prefix air impulse, with a frozen edge time."""
from dataclasses import replace
from statistics import mean
import argparse
import json

from tools.air_reset import analyze
from tools.mixed_audit import prefix,records,contact
from tools.momentum_lab import fixture
from tools.pilot_sim import Action,HZ
from tools.roof_drill import CANDIDATE
from tools.urban_arena import PUBLIC
from tools.wall_chain import scenes


def replay(ticks,start_v,physics,edge):
    if not 0<=edge<ticks<=90:
        raise ValueError("bad edge")
    scene=scenes()["isolated"]
    env=fixture(scene,(0,0,500),(0,0,start_v),physics)
    out=[]
    for i in range(ticks):
        s=env.step(Action(jump=i==edge))
        if s.grounded or s.end or ("air_jump" in s.events)!=(i==edge):
            raise ValueError("incomplete airborne replay")
        out.append((s.pos[2]-500,s.vel[2]))
    return out


def project(data):
    result=analyze(data)
    index=next(i for i in range(1,len(data)) if data[i]["jump_pressed"] is True
               and contact(data[i-1])==contact(data[i])=="air")
    a=data[index-1]
    obs=data[index:index+7]
    if len(obs)!=7 or any(contact(r)!="air" or (i and r["jump_pressed"] is not False)
                          for i,r in enumerate(obs)):
        raise ValueError("incomplete comparison window")
    elapsed=[(r["time_s"]-a["time_s"])*HZ for r in obs]
    ticks=list(map(round,elapsed))
    if any(abs(t-n)>.001 for t,n in zip(elapsed,ticks)) or any(
            v>=w for v,w in zip([0]+ticks,ticks)):
        raise ValueError("not a tick lattice")
    # Infer just one phase from the two edge observations. Keep it common
    # to all variants. Evaluate only subsequent airborne samples.
    edge=round(result["nominal"]["before"]*HZ)
    if edge>=ticks[0]:
        raise ValueError("edge would be applied after first observation")
    cases={"public":PUBLIC,"gravity_only":CANDIDATE,"reset_240":replace(CANDIDATE,air_takeoff=240.)}
    models={}
    for name,physics in cases.items():
        runs=[]
        for k in range(max(0,edge-1),min(ticks[0],edge+2)):
            path=replay(ticks[-1],a["velocity"][2],physics,k)
            errors=[(abs(path[n-1][0]-(r["position"][2]-a["position"][2])),
                     abs(path[n-1][1]-r["velocity"][2])) for r,n in zip(obs[1:],ticks[1:])]
            runs.append(dict(shift=k-edge,height_mae=mean(h for h,v in errors),
                             vz_mae=mean(v for h,v in errors),height_max=max(h for h,v in errors),
                             vz_max=max(v for h,v in errors)))
        models[name]=runs
    return dict(origin=result["origin"],independent=False,training_allowed=False,
                edges=1,forecast_points=len(obs)-1,edge_tick=edge+1,profiles=models)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(project(records(prefix(parser.parse_args().archive))),allow_nan=False))
