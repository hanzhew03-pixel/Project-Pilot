"""Validate the latched policy on complete routes with no first-gate cutoff."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import sys
from tools.support_window import plan,measure
from tools.support_report import summarize


def replay(index):
    return summarize(measure((index,"rear")))


def check(rows,reference,cases):
    expected={}
    for r in reference:
        if None in r or None in r.values():
            raise ValueError("incomplete reference")
        i=int(r["index"])
        if not 0<=i<len(cases):
            raise ValueError("bad index")
        p,h,n,rev,off,pattern=cases[i]
        if tuple(r[k] for k in ("profile","hz","route","reverse","offset","pattern"))!=(
                p,str(h),n,str(rev),str(off),pattern):
            raise ValueError("incorrect scenario")
        mode="pivot" if abs(off)>=90 else "aligned"
        if r["mode"]==mode:
            if i in expected:
                raise ValueError("duplicate reference")
            expected[i]={**r,"mode":"rear"}
    counts=Counter()
    for i,r in zip(range(len(cases)),rows,strict=True):
        if r!=expected.get(i):
            raise ValueError(f"replay mismatch at {i}")
        counts[r["end"]]+=1
        for k in ("land","low_start","low_any","low_later","edge","jump","low_final","censored","complete"):
            counts[k]+=int(r[k])
    return dict(counts)


def load(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        reader=csv.DictReader(stream)
        if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)):
            raise ValueError("invalid headers")
        yield from reader


def export(rows):
    writer=None
    for row in rows:
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    parser.add_argument("--check",nargs=2,type=Path,metavar=("REPLAY","REFERENCE"))
    args=parser.parse_args()
    if args.check:
        print(check(load(args.check[0]),load(args.check[1]),plan()))
        raise SystemExit
    indexes=range(len(plan()))
    if args.workers==1:
        export(map(replay,indexes))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            export(pool.map(replay,indexes,chunksize=4))
