"""One-impulse kinematics for explicitly flagged, uninterrupted air-to-air samples."""
from math import isfinite,dist
import json
import argparse

from tools.mixed_audit import prefix,records,contact,speed
from tools.pilot_sim import HZ,TAKEOFF
from tools.jump_phase import envelope


def infer(u,v,dz,dt,g=600.):
    """Assume constant gravity except for a single instantaneous vertical impulse.

    dz = v*dt + g*dt^2/2 - impulse*before. The bracket spans a sample
    interval, not necessarily a single physics step.
    """
    if (not all(type(x) in (int,float) and -10000<x<10000 and isfinite(x)
                for x in (u,v,dz,dt,g)) or not .001<=dt<=.5 or not 0<g<=5000):
        raise ValueError("invalid motion")
    impulse=v-u+g*dt
    if impulse<=1e-6:
        raise ValueError("missing positive impulse")
    before=(v*dt+g*dt*dt/2-dz)/impulse
    if not -1e-9<=before<=dt+1e-9:
        raise ValueError("impulse outside observation interval")
    before=max(0.,min(before,dt))
    after=dt-before
    return dict(pre=u-g*before,reset=v+g*after,impulse=impulse,
                before=before,after=after)


def arc_spread(rows,g):
    z=[r["position"][2]+r["velocity"][2]**2/(2*g) for r in rows]
    return max(z)-min(z)


def analyze(data):
    # Require support on each side, exclude wall and floor flags at both ends.
    events=[i for i in range(1,len(data)) if data[i]["jump_pressed"] is True
            and contact(data[i-1])==contact(data[i])=="air"]
    if len(events)!=1:
        raise ValueError("one airborne edge required")
    i=events[0]
    window=data[max(0,i-5):i+5]
    if (len(window)!=10 or any(contact(r)!="air" for r in window)
            or any(r["jump_pressed"] is not (j==5) for j,r in enumerate(window))):
        raise ValueError("ambiguous jump context")
    a,b=data[i-1:i+1]
    u,v=a["velocity"][2],b["velocity"][2]
    dz=b["position"][2]-a["position"][2]
    dt=b["time_s"]-a["time_s"]
    if not (u<0<v and .09<=dt<=.13):
        raise ValueError("unexpected transition")
    g=600.
    spreads=[arc_spread(group,g) for group in (window[:5],window[5:])]
    if max(spreads)>.1:
        raise ValueError("nonballistic arc")
    nominal=infer(u,v,dz,dt,g)
    grid=[infer(u,v,dz,dt+k/HZ,g) for k in (-2,-1,0,1,2)]
    if min(speed(a),speed(b))<1:
        raise ValueError("horizontal proxy unavailable")
    projected=2*dist(a["position"][:2],b["position"][:2])/(speed(a)+speed(b))
    proxy=infer(u,v,dz,projected,g)
    return dict(origin="030_training_prefix",independent=False,training_allowed=False,
                edges=1,gravity=g,arc_spread=spreads,nominal=nominal,
                clock_span=dt,horizontal_proxy_span=projected,proxy_reset=proxy["reset"],
                reset_grid=envelope([x["reset"] for x in grid]),
                impulse_grid=envelope([x["impulse"] for x in grid]),
                max_reset_if_edge_at_start=v+g*(dt+2/HZ),
                default_reset=TAKEOFF,default_min_end_v=TAKEOFF-g*(dt+2/HZ),
                observed_end_v=v)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(analyze(records(prefix(parser.parse_args().archive))),allow_nan=False))
