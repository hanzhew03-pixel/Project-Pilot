"""Summarize paired development metrics, including every measured interval."""
from pathlib import Path
from collections import defaultdict
import csv
import statistics


def read(file):
    with Path(__file__).with_name(file).open(newline="") as src:
        return list(csv.DictReader(src))


def main():
    height=read("height15.csv")
    if len({(q["group"],q["trial"]) for q in height}) != len(height) or len(height)!=21:
        raise ValueError("expected 21 unique wall cases")
    for rule in ("end","trap"):
        for window in ("legacy","time","distance"):
            key=rule+"_"+window
            diffs=[abs(float(q[key])-float(q["actual"])) for q in height]
            passed=sum(d<=abs(float(q["actual"]))*0.1 for d,q in zip(diffs,height))
            print(key,passed,len(diffs),round(statistics.mean(diffs),4))
    scores=defaultdict(list)
    scalar=[]
    interval=[]
    for q in read("ten15.csv"):
        lo,hi,x=(float(q[k]) for k in ("lower","upper","simulated"))
        if q["kind"]=="interval":
            ok=lo<=x<=hi
            interval.append(ok)
        elif q["kind"]=="scalar" and lo==hi:
            ok=abs(x-lo)<=abs(lo)*0.1
            scalar.append(ok)
        else:
            raise ValueError(q)
        scores[(q["series"],q["action"])].append(ok)
        if not ok:
            print(q["series"],q["action"],q["metric"],round(x-min(hi,max(lo,x)),9))
    if len(scores)!=50:
        raise ValueError("expected five sets of ten")
    print("scalar",sum(scalar),len(scalar),"interval",sum(interval),len(interval))
    print("all reported pairs within threshold",sum(map(all,scores.values())),len(scores))


if __name__=="__main__":
    main()
