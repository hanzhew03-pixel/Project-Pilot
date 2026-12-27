"""Timing discrepancies under a fixed vertical model, separately for 052 and 055."""
from itertools import islice
from math import isfinite
from statistics import mean
from pathlib import Path
import argparse
import json

from tools.check_observations import iter_validated
from tools.jump_compare import STARTS,compare
from tools.jump_phase import envelope
from tools.jump_field import read_six
from tools.control_history import load


def clock(points,g=600.):
    """Time differences implied by downward acceleration. No resampling or fitting."""
    if (not 3<=len(points)<=32 or not 1<=g<=5000 or
            any(not (isfinite(t) and isfinite(v) and abs(t)<1e6 and abs(v)<5000)
                for t,v in points)):
        raise ValueError("invalid trajectory")
    elapsed=[]
    expected=[]
    for (t,v),(u,w) in zip(points,points[1:]):
        if not .001<=u-t<=1 or v<=w:
            raise ValueError("not an uninterrupted flight")
        elapsed.append(u-t)
        expected.append((v-w)/g)
    errors=[1000*(a-b) for a,b in zip(expected,elapsed)]
    # Any constant phase can translate the cumulative curve, not shrink its range.
    history=[1000*((points[0][1]-v)/g-(t-points[0][0])) for t,v in points]
    return dict(recorded_ms=[x*1000 for x in elapsed],implied_ms=[x*1000 for x in expected],
                delta_ms=errors,drift_ms=history[-1],min_peak_ms=(max(history)-min(history))/2,
                reversals=sum(x*y<0 for x,y in zip(errors,errors[1:])))


def summarize(flights):
    rows=[clock([(r["time_s"],r["velocity"][2]) for r in seq]) for seq in flights]
    ms=[d for r in rows for d in r["delta_ms"]]
    return dict(flights=len(rows),intervals=len(ms),
                recorded_ms=envelope([v for r in rows for v in r["recorded_ms"]]),
                implied_ms=envelope([v for r in rows for v in r["implied_ms"]]),
                abs_interval_ms=envelope(list(map(abs,ms))),
                over_one_tick=sum(abs(d)>1000/60 for d in ms),
                reversal_pairs=sum(r["reversals"] for r in rows),
                adjacent_pairs=len(ms)-len(rows),
                abs_drift_ms=envelope([abs(r["drift_ms"]) for r in rows]),
                best_constant_shift_peak_ms=envelope([r["min_peak_ms"] for r in rows]),
                mean_abs_drift_per_interval_ms=mean(abs(r["drift_ms"])/len(r["delta_ms"])
                                                     for r in rows))


def evaluate(controls,lines):
    prefix=list(islice(lines,168))
    compare(prefix)
    rows=list(iter_validated(prefix))
    controls=list(controls)
    if len(controls)!=4:
        raise ValueError("missing controls")
    return dict(independent=False,training_allowed=False,assumed_gravity=600,
                six_jumps_055=summarize([rows[i+1:i+10] for i in STARTS]),
                four_jumps_052=summarize([r[29:38] for r in controls]),
                ledge_052=summarize([controls[0][12:18]]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("archive")
    args=parser.parse_args()
    print(json.dumps(evaluate(load(args.root),read_six(args.archive)),allow_nan=False))
