"""Summarize continuous foot support, keeping unfinished windows separate."""
import argparse
from collections import Counter
import csv
import json
from math import isfinite
from pathlib import Path
import sys
from tools.support_window import jobs,plan


def describe(hit,end_tick):
    values=hit["support"]
    if not 1<=len(values)<=7 or any(type(v) not in (int,float) or not isfinite(v)
                                   or not 0<v<=1 for v in values):
        raise ValueError("invalid coverage")
    age=end_tick-hit["tick"]
    if type(age) is not int or age<len(values)-1 or hit["tick"]<1:
        raise ValueError("bad time")
    if hit["left"] is None:
        if len(values)!=min(7,age+1) or hit["reason"] is not None:
            raise ValueError("truncated window")
        outcome="complete" if len(values)==7 else "censored"
    else:
        if (type(hit["left"]) is not int or hit["left"]!=len(values)
                or hit["left"]>min(6,age) or hit["reason"] not in ("jump","edge")):
            raise ValueError("bad departure")
        outcome=hit["reason"]
    return dict(outcome=outcome,initial=values[0],minimum=min(values),
                final=values[-1] if outcome=="complete" else None,
                observed=len(values),under_half=sum(v<.5 for v in values),
                first_full=next((i for i,v in enumerate(values) if v>=1-1e-6),None))


def summarize(record):
    result=record["result"]
    contacts=record["contacts"]
    if len(contacts)!=result["land"]:
        raise ValueError("lost landing")
    counts=Counter()
    previous=0
    for hit in contacts:
        if hit["tick"]<=previous:
            raise ValueError("overlapping windows")
        d=describe(hit,result["ticks"])
        previous=hit["tick"]+d["observed"]-1+int(hit["left"] is not None)
        counts[d["outcome"]]+=1
        counts["low_start"]+=int(d["initial"]<.5)
        counts["low_any"]+=int(d["minimum"]<.5)
        counts["low_later"]+=int(d["minimum"]<.5<=d["initial"])
        if d["final"] is not None:
            counts["partial_final"]+=int(d["final"]<1-1e-6)
            counts["low_final"]+=int(d["final"]<.5)
    p,h,n,r,o,d=record["case"]
    return dict(index=record["index"],mode=record["mode"],profile=p,hz=h,route=n,reverse=r,
                offset=o,pattern=d,end=result["end"],ticks=result["ticks"],land=len(contacts),
                **{k:counts[k] for k in ("complete","censored","jump","edge","low_start",
                                         "low_any","low_later","partial_final","low_final")})


def validate(records,modes):
    rows=[]
    for (i,m),entry in zip(jobs(0,len(plan()),modes),records,strict=True):
        if entry["index"]!=i or entry["mode"]!=m or tuple(entry["case"])!=plan()[i]:
            raise ValueError(f"unexpected trial {i} {m}")
        rows.append(summarize(entry))
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("--modes",nargs="+",choices=("baseline","candidate","aligned","pivot"),
                   default=("baseline","aligned","pivot"))
    args=p.parse_args()
    with args.input.open(encoding="utf-8-sig") as f:
        rows=validate((json.loads(line) for line in f),args.modes)
    writer=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
