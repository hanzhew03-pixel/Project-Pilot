"""Offline comparison of six previously examined jumps with the headless scene."""
from itertools import islice
from statistics import mean
from math import floor,sqrt
import json

from tools.breakwater import Map
from tools.check_observations import iter_validated
from tools.jump_compare import compare,STARTS
from tools.motion_bench import maneuver, measure, PROFILES
from tools.pilot_sim import HZ


def read_six(path):
    # Read exactly the authorized prefix, even below the text buffering layer.
    with open(path,"rb",buffering=0) as stream:
        for _ in range(168):
            raw=stream.readline(8193)
            if not raw or len(raw)>8192:
                raise ValueError("bad prefix")
            yield raw.decode("utf-8-sig")


def interpolate(states,t,launch):
    """Only sample synthetic states. Never fill or resample a real observation."""
    k=floor(t*HZ)
    if t<0 or k>=len(states)-1:
        return 0.,0.,False
    a,b=states[k:k+2]
    f=t*HZ-k
    z=(1-f)*a.pos[2]+f*b.pos[2]-states[0].pos[2]
    # Do not blend the landed velocity reset into the last airborne interval.
    v=a.vel[2] if k else launch
    future=b.vel[2] if not b.grounded else 2*v-states[k-1].vel[2]
    return z,(1-f)*v+f*future,True


def timing(w,duration):
    """Positive overlap with both contact brackets, without picking a phase.

    Launch in [g0,a0), landing in (a1,g1]. If the interior has no
    overlap, return zero instead of treating a rounded endpoint as a hit.
    """
    left=max(w[0]["time_s"],w[-2]["time_s"]-duration)
    right=min(w[1]["time_s"],w[-1]["time_s"]-duration)
    return max(0.,right-left)


def evaluate(lines):
    prefix=list(islice(lines,168))
    checks=compare(prefix)
    rows=list(iter_validated(prefix))
    segments=[rows[i:i+11] for i in STARTS]
    if any(not w[1]["jump_pressed"] for w in segments):
        raise ValueError("unexpected input timing")
    city=Map()
    measured=[]
    equivalent=[]
    for w in segments:
        first,last=w[1],w[-2]
        g=(first["velocity"][2]-last["velocity"][2])/(last["time_s"]-first["time_s"])
        if not (g>0 and first["velocity"][2]>0>last["velocity"][2]):
            raise ValueError("invalid flight")
        measured.append(g)
        z=first["position"][2]-w[0]["position"][2]
        if not z>0:
            raise ValueError("invalid takeoff")
        equivalent.append(sqrt(first["velocity"][2]**2+2*g*z))
    result=dict(origin="diagnostic_prefix",sessions=1,jumps=len(segments),
                independent=False,training_allowed=False,
                gravity_secant=[min(measured),mean(measured),max(measured)],
                implied_launch=[min(equivalent),mean(equivalent),max(equivalent)],
                profiles={})
    for name,p in PROFILES.items():
        states=maneuver("jump",p,scene=city)
        metrics=measure("jump",states)
        dz,dv=[],[]
        misses=windows=sampled_windows=0
        for w in segments:
            start=(w[0]["time_s"]+w[1]["time_s"])/2
            lo=w[-2]["time_s"]-start
            hi=w[-1]["time_s"]-start
            windows+=int(lo<metrics["duration"]<=hi)
            sampled_windows+=int(lo<states[-1].tick/HZ<=hi)
            for r in w[1:-1]:
                z,v,air=interpolate(states,r["time_s"]-start,metrics["launch_speed"])
                misses+=int(not air)
                dz.append(abs(z-(r["position"][2]-w[0]["position"][2])))
                dv.append(abs(v-r["velocity"][2]))
        row=dict(sample_count=len(dz),z_mae=mean(dz),vz_mae=mean(dv),
                 air_mismatch=misses,continuous_windows=windows,
                 sampled_windows=sampled_windows,
                 possible_windows=sum(timing(w,metrics["duration"])>0 for w in segments),
                 worst_g_fraction=max(abs(p.gravity-g)/g for g in measured))
        if name!="legacy":
            tag="public" if name=="public" else "candidate"
            row["historical"]=dict(z_mae=mean(r[tag]["z_mae"] for r in checks),
                                  vz_mae=mean(r[tag]["vz_mae"] for r in checks),
                                  both=sum(r[tag]["launch_in_window"] and
                                           r[tag]["landing_in_window"] for r in checks))
        result["profiles"][name]=row
    return result


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    args=parser.parse_args()
    try:
        print(json.dumps(evaluate(read_six(args.file)),allow_nan=False))
    except (OSError,ValueError,ArithmeticError,TypeError,KeyError,RecursionError):
        parser.exit(2,"invalid or unavailable diagnostic prefix\n")
