"""Position-only jump diagnostics on the six previously inspected flights (055).
No reference events are inferred for the independent gate.
"""
from itertools import islice
from math import isfinite,sqrt,fsum
from statistics import mean
import argparse
import json

from tools.check_observations import iter_validated
from tools.jump_compare import STARTS,compare
from tools.jump_field import read_six
from tools.motion_bench import maneuver,measure,PROFILES
from tools.breakwater import Map


def fit(points):
    """Fit z = a + b*x + c*x*x; origin at mean airborne time, z above launch."""
    if not 5<=len(points)<=32 or any(
            type(x) not in (int,float) or not -1e6<x<1e6 or not isfinite(x)
            for pair in points for x in pair):
        raise ValueError("invalid observations")
    t,z=zip(*points)
    if min(z)<=0 or any(not .01<=j-i<=.4 for i,j in zip(t,t[1:])):
        raise ValueError("invalid height or cadence")
    origin=mean(t)
    x=[i-origin for i in t]
    sq=[u*u for u in x]
    # Remove both the constant and linear projection from the quadratic column.
    slope=fsum(u**3 for u in x)/fsum(sq)
    avg=mean(sq)
    q=[u*u-avg-u*slope for u in x]
    c=fsum(v*h for v,h in zip(q,z))/fsum(v*v for v in q)
    b=fsum(u*h for u,h in zip(x,z))/fsum(sq)-slope*c
    a=mean(z)-avg*c
    if c>=0 or not x[0]<-b/(2*c)<x[-1]:
        raise ValueError("flight must bracket a maximum")
    gravity=-2*c
    apex=a+b*b/(2*gravity)
    speed=sqrt(2*gravity*apex)
    residuals=[abs(a+b*u+c*u*u-h) for u,h in zip(x,z)]
    return dict(gravity=gravity,launch_speed=speed,apex=apex,duration=2*speed/gravity,
                start=origin+(b-speed)/gravity,end=origin+(b+speed)/gravity,
                peak_residual=max(residuals))


def envelope(values):
    return [min(values),mean(values),max(values)]


def evaluate(lines):
    data=list(islice(lines,168))
    compare(data)
    rows=list(iter_validated(data))
    fits=[]
    dropped=[]
    inside=0
    cross=[]
    for i in STARTS:
        ground,*flight,land=rows[i:i+11]
        points=[(r["time_s"],r["position"][2]-ground["position"][2]) for r in flight]
        result=fit(points)
        fits.append(result)
        inside+=int(ground["time_s"]<=result["start"]<points[0][0] and
                    points[-1][0]<result["end"]<=land["time_s"])
        for j in range(len(points)):
            other=fit(points[:j]+points[j+1:])
            dropped.append(other)
            t,h=points[j]
            elapsed=t-other["start"]
            estimate=other["launch_speed"]*elapsed-.5*other["gravity"]*elapsed**2
            cross.append(abs(estimate-h))
    keys=("gravity","launch_speed","duration","apex","peak_residual")
    summary=dict(origin="055_diagnostic_only",sessions=1,independent=False,training_allowed=False,
                 windows=inside,flights=len(fits),omissions=len(cross),
                 omitted_height_abs=envelope(cross),full={},omit_one={},profiles={})
    for k in keys:
        summary["full"][k]=envelope([r[k] for r in fits])
        summary["omit_one"][k]=envelope([r[k] for r in dropped])
    city=Map()
    for name,p in PROFILES.items():
        m=measure("jump",maneuver("jump",p,scene=city))
        del m["events"]
        m["gravity"]=p.gravity
        def errors(pool):
            return {k:max(abs(value-r[k])/r[k] for r in pool) for k,value in m.items()}
        summary["profiles"][name]=dict(sim=m,worst_relative=errors(fits),
                                       omit_one_worst_relative=errors(dropped))
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(evaluate(read_six(parser.parse_args().archive)),allow_nan=False))
