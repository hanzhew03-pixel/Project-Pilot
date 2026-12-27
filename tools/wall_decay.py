"""Replay held-wall windows in a synthetic local tangent frame. Not a map replay."""
from dataclasses import replace
from itertools import groupby
from statistics import mean
from math import dist
import argparse
import json

from tools.mixed_audit import prefix,records,contact,speed
from tools.momentum_lab import fixture
from tools.pilot_sim import HZ,Action
from tools.roof_drill import CANDIDATE
from tools.urban_arena import _contact
from tools.wall_chain import scenes


COAST=replace(CANDIDATE,wall_speed=380,wall_decay=4.,wall_limit=90)
ENTRY=replace(COAST,wall_entry_ticks=7)


def command(old,new,step,count,phase):
    """Unobserved key transition at first, middle, or after final step."""
    if phase not in ("early","middle","late") or not 1<=step<=count:
        raise ValueError("invalid switch")
    cut={"early":0,"middle":count//2,"late":count}[phase]
    return Action(forward=old if step<=cut else new)


def replay(rows,physics,phase="middle",age=1):
    if len(rows)<2 or any(contact(r)!="wall" or r["right"]!=0 or r["forward"] not in (0,1)
                          for r in rows):
        raise ValueError("expected wall and binary forward inputs")
    a=rows[0]
    start=(1250,201,100)
    env=fixture(scenes()["isolated"],start,(speed(a),0,a["velocity"][2]),physics)
    face=_contact(start,env.hulls[0])
    if not face or face[:2]!=(1,1):
        raise ValueError("fixture does not start on wall")
    if type(age) is not int or not 1<=age<=physics.wall_limit:
        raise ValueError("invalid initial wall duration")
    env.state=replace(env.state,wall=face,used_wall=face,wall_ticks=age)
    losses=[]
    first_exit=None
    for prev,row in zip(rows,rows[1:]):
        raw=(row["time_s"]-prev["time_s"])*HZ
        n=round(raw)
        if not 1<=n<=12 or abs(raw-n)>.001:
            raise ValueError("off-grid wall observations")
        for k in range(1,n+1):
            s=env.step(command(prev["forward"],row["forward"],k,n,phase))
            if s.end:
                raise ValueError("unexpected end")
            if not s.wall and first_exit is None:
                first_exit=s.tick
        losses.append((abs(s.speed-speed(row)),abs(s.vel[2]-row["velocity"][2]),
                       abs(dist(s.pos[:2],start[:2])-dist(row["position"][:2],a["position"][:2])),
                       abs((s.pos[2]-start[2])-(row["position"][2]-a["position"][2])),
                       int(s.wall is None)))
    return dict(samples=len(losses),lost=sum(x[-1] for x in losses),first_exit=first_exit,
                **{name:mean(values) for name,values in
                   zip(("speed","vz","travel","height"),zip(*losses))})


def evaluate(data):
    spans=[]
    for label,group in groupby(data,contact):
        if label=="wall":
            spans.append(list(group))
    windows=[rows for rows in spans if len(rows)>=2]
    if not windows:
        raise ValueError("no wall intervals")
    models={}
    for name,p in (("reference",CANDIDATE),("duration",replace(CANDIDATE,wall_limit=90)),
                   ("response",replace(COAST,wall_limit=54)),("combined",COAST),
                   ("entry",ENTRY)):
        models[name]={}
        for phase in ("early","middle","late"):
            scores=[replay(w,p,phase) for w in windows]
            n=sum(x["samples"] for x in scores)
            models[name][phase]=dict(samples=n,lost=sum(x["lost"] for x in scores),
                **{key:sum(x[key]*x["samples"] for x in scores)/n
                   for key in ("speed","vz","travel","height")})
    return dict(origin="030_training_prefix",independent=False,training_allowed=False,
                spans=len(spans),usable=len(windows),models=models,
                by_window=[replay(w,COAST) for w in windows],
                entry_sensitivity={age:[replay(w,ENTRY,age=age) for w in windows]
                                   for age in (1,3,5,7)})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(evaluate(records(prefix(parser.parse_args().archive))),allow_nan=False))
