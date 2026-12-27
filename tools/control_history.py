"""Local diagnostics restricted to the four reviewed report 052 control runs."""
from itertools import islice
from math import dist,hypot,fsum,sqrt,isfinite
from pathlib import Path
from statistics import mean
import json
import argparse

from tools.check_observations import iter_validated
from tools.jump_energy import fit
from tools.jump_phase import envelope
from tools.motion_bench import PROFILES
from tools.momentum_lab import fixture
from tools.wall_chain import scenes
from tools.pilot_sim import Action,HZ

RUNS=("154107","154431","154741","154921")


def checked(lines,ledge):
    rows=list(iter_validated(islice(lines,39)))
    if len(rows)!=39:
        raise ValueError("short control data")
    for i,r in enumerate(rows):
        air=29<=i<38 or (ledge and 12<=i<18)
        if (r["source"]!="server" or r["grounded"] is not (not air)
                or r["wall_running"] is not False or r["right"]!=0
                or r["forward"]!=int(11<=i<=14) or r["jump_pressed"] is not (i==29)
                or (i and not .09<r["time_s"]-rows[i-1]["time_s"]<.13)):
            raise ValueError("control pattern differs from 052")
    if (rows[28]["position"]!=rows[38]["position"] or
            any(r["position"][:2]!=rows[28]["position"][:2] for r in rows[29:38])):
        raise ValueError("not a stationary jump")
    return rows


def load(root):
    for run in RUNS:
        path=root/("pp_control_20261216_"+run)/"server_control.jsonl"
        with path.open(encoding="utf-8-sig") as f:
            yield checked(f,run==RUNS[0])


def fall(points):
    """Height relative to the pre-run floor. Fit the unknown zero-speed elevation."""
    if len(points)!=6 or any(not (isfinite(z) and isfinite(v) and -1000<v<0 and -500<z<0)
                             for z,v in points):
        raise ValueError("invalid ledge samples")
    if any(z<=h or v<=u for (z,v),(h,u) in zip(points,points[1:])):
        raise ValueError("expected a falling arc")
    center=mean(z for z,v in points)
    spread=fsum((z-center)**2 for z,v in points)
    if spread<1:
        raise ValueError("insufficient span")
    g=-fsum((z-center)*v*v for z,v in points)/(2*spread)
    if not 0<g<5000:
        raise ValueError("bad acceleration")
    intercepts=[z+v*v/(2*g) for z,v in points]
    offset=mean(intercepts)
    return dict(gravity=g,offset=offset,residual=max(abs(x-offset) for x in intercepts))


def drop_test(profile,height):
    """Start from rest over the same isolated floor, relative to fitted elevation."""
    env=fixture(scenes()["isolated"],(0,0,height),(0,0,0),profile)
    if env.state.grounded:
        raise ValueError("expected air")
    for i in range(1,121):
        before=env.state
        state=env.step(Action())
        if state.grounded:
            # The simulator clears vz on contact. Recover continuous speed at z=0.
            if "land" not in state.events or state.pos[2]!=0:
                raise ValueError("unexpected contact")
            speed=sqrt(before.vel[2]**2+2*profile.gravity*before.pos[2])
            dt=(speed+before.vel[2])/profile.gravity
            if not 0<=dt<=1/HZ+1e-8:
                raise ValueError("crossing outside tick")
            return dict(duration=(i-1)/HZ+dt,impact=speed,contact_tick=i)
    raise ValueError("no contact")


def evaluate(records):
    data=list(records)
    if len(data)!=4:
        raise ValueError("missing runs")
    estimates=[]
    for rows in data:
        estimates.append(fit([(r["position"][2]-rows[28]["position"][2],r["velocity"][2])
                              for r in rows[29:38]]))
    r=data[0]
    zero=r[10]["position"][2]
    arc=fall([(a["position"][2]-zero,a["velocity"][2]) for a in r[12:18]])
    height=arc["offset"]+zero-r[20]["position"][2]
    if not 1<height<500:
        raise ValueError("invalid measured height")
    g=arc["gravity"]
    arc.update(height=height,implied_duration=sqrt(2*height/g),implied_impact=sqrt(2*g*height))
    # Compare independent horizontal and vertical channels only after release.
    diffs=[]
    for a,b in zip(r[15:17],r[16:18]):
        speed=hypot(*a["velocity"][:2])
        if speed<1 or dist(a["velocity"][:2],b["velocity"][:2])>.1:
            raise ValueError("horizontal motion changed")
        travel=dist(a["position"][:2],b["position"][:2])/speed
        diffs.append(abs(travel-(a["velocity"][2]-b["velocity"][2])/g))
    arc["max_coast_gap_ms"]=1000*max(diffs)
    profiles={}
    for name,p in PROFILES.items():
        result=drop_test(p,height)
        result["relative_g"]=abs(p.gravity-g)/g
        for k in ("duration","impact"):
            result["relative_"+k]=abs(result[k]/arc["implied_"+k]-1)
        profiles[name]=result
    return dict(origin="052_diagnostic_only",independent=False,training_allowed=False,
                jumps={k:envelope([e[k] for e in estimates]) for k in estimates[0]},
                one_ledge=arc,synthetic_drop=profiles)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    print(json.dumps(evaluate(load(parser.parse_args().root)),allow_nan=False))
