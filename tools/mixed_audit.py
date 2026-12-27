"""Report 030 training prefix only. Diagnose incompatible observables without fitting."""
from collections import Counter
from itertools import groupby,islice
from math import hypot
import argparse
import json

from tools.check_observations import iter_validated
from tools.pilot_sim import HZ
from tools.urban_arena import MAX_SPEED,WALL_MIN,WALL_TICKS

LIMIT=268*4//5


def prefix(path):
    # Do not buffer or preview bytes after the original training split.
    with open(path,"rb",buffering=0) as f:
        for _ in range(LIMIT):
            raw=f.readline(8193)
            if not raw or len(raw)>8192:
                raise ValueError("invalid training prefix")
            yield raw.decode("utf-8-sig")


def records(lines):
    data=list(iter_validated(islice(lines,LIMIT)))
    if len(data)!=LIMIT or any(r["source"]!="server" for r in data):
        raise ValueError("missing historical server observations")
    return data


def contact(r):
    """A wall flag takes precedence. A positive ground bit alone is ambiguous."""
    if r["wall_running"] is True:
        return "wall"
    if r["wall_running"] is not False or r["grounded"] is None:
        return "unknown"
    return "floor" if r["grounded"] else "air"


def speed(r):
    return hypot(*r["velocity"][:2])


def summarize(data):
    if not data:
        raise ValueError("empty trajectory")
    modes=Counter(map(contact,data))
    wall=[r for r in data if contact(r)=="wall"]
    onsets=Counter()
    jumps=Counter()
    windows=[]
    for kind,rows in groupby(data,contact):
        if kind=="wall":
            run=list(rows)
            windows.append(run[-1]["time_s"]-run[0]["time_s"])
    for a,b in zip(data,data[1:]):
        if a["grounded"] is False and b["grounded"] is True:
            onsets[contact(a)+"_to_"+contact(b)]+=1
        if b["jump_pressed"] is True:
            jumps[contact(a)]+=1
    high=[r for r in data if speed(r)>MAX_SPEED]
    peak=max(map(speed,data))
    return dict(origin="030_training_prefix",samples=len(data),independent=False,
                training_allowed=False,modes=dict(modes),ground_edges=dict(onsets),
                jump_after=dict(jumps),wall_ground_overlap=sum(r["grounded"] is True for r in wall),
                wall_below_entry=sum(speed(r)<WALL_MIN for r in wall),
                wall_spans=len(windows),long_spans=sum(x>WALL_TICKS/HZ for x in windows),
                longest_sample_span=max(windows,default=0.),speed_cap=MAX_SPEED,peak=peak,
                above_cap=len(high),above_cap_contact=dict(Counter(map(contact,high))),
                over_ten_percent=sum(.9*speed(r)>MAX_SPEED for r in high),
                best_peak_similarity=min(1.,MAX_SPEED/peak) if peak else None)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(summarize(records(prefix(parser.parse_args().archive))),allow_nan=False))
