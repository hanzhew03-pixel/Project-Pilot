"""Strict streaming join of three deterministic synthetic roof trials."""
from collections import Counter
import csv
import json
from pathlib import Path
import argparse
import sys

from tools.roof_challenge import Map,cases


MODES=("baseline","candidate","aligned")
METRICS=("ticks","gates","issued","applied","pending","skipped","jump","air_jump","wall_jump","land")


def pairs(plan,sources):
    streams=[iter(s) for s in sources]
    if len(streams)!=len(MODES):
        raise ValueError("expected three policy streams")
    for index,case in enumerate(plan):
        row=dict(zip(("profile","hz","route","reverse","offset","pattern"),case,strict=True))
        for mode,stream in zip(MODES,streams,strict=True):
            item=next(stream,None)
            if (not isinstance(item,dict) or type(item.get("index")) is not int or
                    item["index"]!=index or item.get("mode")!=mode or
                    not isinstance(item.get("case"),list) or len(item["case"])!=len(case) or
                    any(type(x) is not type(y) or x!=y for x,y in zip(item["case"],case))):
                raise ValueError(f"mismatch at {index} for {mode}")
            r=item["result"]
            if any(type(r.get(k)) is not int or r[k]<0 for k in METRICS):
                raise ValueError("invalid counts")
            if r["issued"]!=r["applied"]+r["pending"]+r["skipped"] or not r["ticks"]:
                raise ValueError("broken clock or channel")
            if r["end"] not in ("finish","fall","timeout"):
                raise ValueError("unknown outcome")
            for k in ("end",*METRICS):
                row[mode+"_"+k]=r[k]
        yield row
    sentinel=object()
    if any(next(s,sentinel) is not sentinel for s in streams):
        raise ValueError("unexpected trailing records")


def read(path):
    with path.open(encoding="utf-8-sig") as source:
        for line in source:
            yield json.loads(line)


def report(rows,output):
    counts=Counter()
    data=list(rows)
    if not data:
        raise ValueError("empty panel")
    writer=csv.DictWriter(output,fieldnames=list(data[0]),lineterminator="\n")
    writer.writeheader()
    for row in data:
        counts[tuple(row[m+"_end"] for m in MODES)]+=1
        writer.writerow(row)
    return counts


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files",nargs=3,type=Path)
    args=parser.parse_args()
    trials=pairs(cases(Map()),(read(p) for p in args.files))
    print(report(trials,sys.stdout),file=sys.stderr)
