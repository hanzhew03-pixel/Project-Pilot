"""Compare a single down-facing floor ray at fixed offsets on the same replay."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
from tools.stream_panel import measure,plan


def compare(job):
    i,c,distances=job
    return dict(index=i,case=c,profiles={str(d):measure(i,c,"combined",floor_distance=d)
                                         for d in distances})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    p.add_argument("--distances",nargs="+",type=int,default=[42,46,50,54])
    args=p.parse_args()
    if len(set(args.distances))!=len(args.distances) or any(not 1<=d<=64 for d in args.distances):
        p.error("expected distinct offsets from 1 to 64")
    jobs=[(i,c,args.distances) for i,c in enumerate(plan())]
    if args.workers==1:
        for row in map(compare,jobs):
            print(json.dumps(row),flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for row in pool.map(compare,jobs,chunksize=2):
                print(json.dumps(row),flush=True)
