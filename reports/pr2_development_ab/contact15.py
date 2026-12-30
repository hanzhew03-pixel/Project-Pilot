"""Separate first sampled wall contact from sustained tangential speed."""
from pathlib import Path
import csv
from statistics import mean


def compare(rows,ref,sim):
    diffs=[abs(r[ref]-r[sim]) for r in rows]
    bad=[r["case"] for r,d in zip(rows,diffs) if d>.1*abs(r[ref])]
    print(ref,len(rows)-len(bad),len(rows),round(mean(diffs),6),bad)


def main():
    with Path(__file__).with_suffix(".csv").open(newline="") as f:
        records=list(csv.DictReader(f))
    if len(records)!=21 or len({r["case"] for r in records})!=21:
        raise ValueError("missing or duplicate case")
    paired=[]
    for row in records:
        if row["paired"]=="0":
            print("unpaired",row["case"])
            continue
        r={k:float(v) if k!="case" else v for k,v in row.items()}
        if not 0<=r["residual_ms"]<=1000/60:
            raise ValueError("time outside step")
        expected=r["simulated_first"]*r["residual_ms"]/1000
        if not abs(expected-r["simulated_dy"])<1e-8:
            raise ValueError("unresolved post-contact displacement")
        paired.append(r)
    compare(paired,"measured_first","simulated_first")
    compare(paired,"measured_held","simulated_held")


if __name__=="__main__":
    main()
