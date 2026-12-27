"""Cross-check the position-clock estimate without using elapsed time in the fit."""
from itertools import islice
from math import sqrt,fsum,isfinite
from statistics import mean
import argparse
import json

from tools.check_observations import iter_validated
from tools.jump_compare import STARTS,compare
from tools.jump_field import read_six
from tools.jump_phase import fit as fit_clock,envelope


def fit(points):
    """Regress vertical speed squared on height above a shared takeoff plane."""
    if not 3<=len(points)<=32 or any(
            type(x) not in (int,float) or not isfinite(x) or abs(x)>1e5
            for point in points for x in point):
        raise ValueError("bad height or velocity")
    z,v=zip(*points)
    if min(z)<=0 or max(z)-min(z)<1:
        raise ValueError("insufficient vertical span")
    center=mean(z)
    slope=fsum((h-center)*u*u for h,u in points)/fsum((h-center)**2 for h in z)
    if slope>=0:
        raise ValueError("expected downward acceleration")
    g=-slope/2
    b=mean(u*u for u in v)-slope*center
    speed=sqrt(b)
    residual=max(abs(h+(u*u-b)/(2*g)) for h,u in points)
    return dict(gravity=g,launch_speed=speed,apex=b/(2*g),duration=2*speed/g,
                worst_height=residual)


def evaluate(lines):
    data=list(islice(lines,168))
    compare(data)
    rows=list(iter_validated(data))
    sets={k:[] for k in ("all","up","down","omit_one")}
    discrepancies=[]
    for i in STARTS:
        base,*flight,_=rows[i:i+11]
        points=[(r["position"][2]-base["position"][2],r["velocity"][2]) for r in flight]
        if any(a[1]<=b[1] for a,b in zip(points,points[1:])):
            raise ValueError("nondecreasing vertical velocity")
        full=fit(points)
        sets["all"].append(full)
        for key,sign in (("up",1),("down",-1)):
            sets[key].append(fit([p for p in points if p[1]*sign>0]))
        for j in range(len(points)):
            sets["omit_one"].append(fit(points[:j]+points[j+1:]))
        timed=fit_clock([(r["time_s"],h) for r,(h,_) in zip(flight,points)])
        discrepancies.append({k:abs(timed[k]-full[k]) for k in
                              ("gravity","launch_speed","apex","duration")})
    def summarize(group):
        return {k:envelope([r[k] for r in group]) for k in group[0]}
    return dict(origin="055_diagnostic_only",sessions=1,independent=False,training_allowed=False,
                parameters={k:summarize(v) for k,v in sets.items()},
                absolute_clock_gap=summarize(discrepancies))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(evaluate(read_six(parser.parse_args().archive)),allow_nan=False))
