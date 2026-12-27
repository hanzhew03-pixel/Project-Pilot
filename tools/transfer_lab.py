"""Compare identical slide starts with different subsequent boost timing."""
import csv
from dataclasses import replace
from itertools import product
import sys

from tools.momentum_lab import chain
from tools.urban_arena import LIMIT
from tools.wall_chain import scenes
from tools.wall_margin import EDGE


def variants():
    plain=replace(EDGE,slide_in=260,slide_drag=170)
    return {"edge":EDGE,"drag":plain,
            **{name:replace(plain,slide_boost=140,slide_cooldown_ticks=t)
               for name,t in (("once",LIMIT),("every",0),("two_seconds",120),("three_seconds",180))}}


def episode(name,delay,strafe,repeat):
    p=variants()[name]
    result=chain(scenes()["isolated"],delay,strafe,True,p,repeat)
    hops=result["transfers"]
    if any(t["at"]!=t["arrival"]+1+delay for t in hops):
        raise RuntimeError("hop clock mismatch")
    return dict(model=name,delay=delay,strafe=strafe,repeat=repeat,
                boosts=sum(t["boosted"] for t in hops),slides=sum(t["slide"] for t in hops),
                stopped=sum(t["takeoff"]<1e-8 for t in hops),
                **{f"hop_{i}":t["takeoff"] for i,t in enumerate(hops,1)})


def matrix():
    for args in product(variants(),range(13),(False,True),(False,True)):
        yield episode(*args)


if __name__=="__main__":
    writer=None
    for row in matrix():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
