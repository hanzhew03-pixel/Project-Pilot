"""Retest one frozen controller across experimental physics, no model updates."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import replace
from functools import lru_cache
from itertools import product
import sys

from tools.breakwater import Map,controller
from tools.cadence import SUPPORTED_HZ
from tools.pilot_sim import HZ
from tools.roof_drill import CANDIDATE
from tools.urban_arena import PUBLIC
from tools.wall_margin import EDGE

FAST=replace(CANDIDATE,straight_accel=3000)
VARIANTS={"public":PUBLIC,"jump":CANDIDATE,"fast":FAST,
          "air":replace(FAST,air_takeoff=240),"edge":EDGE}


@lru_cache(maxsize=1)
def scene():
    return Map()


def episode(case,trace=None):
    name,reverse,hz,offset,label=case
    if type(hz) is not int or hz not in SUPPORTED_HZ or type(reverse) is not bool:
        raise ValueError("invalid route configuration")
    field=scene()
    env,yaw=field.runner(name,reverse,physics=VARIANTS[label],floor_distance=offset)
    obs=env.reset(yaw)
    events=Counter()
    actions=0
    peak=0.
    while True:
        keys=controller(obs,hz)
        obs,_,done,info=env.step(keys,ticks=HZ//hz)
        actions+=1
        state=env.env.state
        events.update(info["events"])
        peak=max(peak,state.speed)
        if trace is not None:
            trace.append((keys,state))
        if done:
            return dict(name=name,reverse=reverse,hz=hz,offset=offset,profile=label,
                        group="roof" if name in field.data["routes"] else "street",
                        outcome=state.end,ticks=state.tick,gates=len(state.entries),decisions=actions,
                        jump=events["jump"],double=events["air_jump"],land=events["land"],
                        wall=events["wall_start"],kick=events["wall_jump"],
                        slide=events["slide_start"],peak_observed=peak)


def matrix(workers=1):
    cases=((k,rev,hz,d,p) for (k,rev),hz,d,p in
           product(scene().trials,SUPPORTED_HZ,(42,54),VARIANTS))
    if workers==1:
        yield from map(episode,cases)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            yield from pool.map(episode,cases,chunksize=4)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=1)
    writer=None
    for row in matrix(parser.parse_args().workers):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
