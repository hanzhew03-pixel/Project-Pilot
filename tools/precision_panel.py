"""Compare same-observation decisions and independent feedback rollouts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import sys
from tools.field_codec import encode,decode
from tools.landing_panel import scene
from tools.breakwater import controller
from tools.cadence import SUPPORTED_HZ
from tools.roof_drill import PROFILES
from tools.pilot_sim import HZ


def keys(action):
    return action.w,action.a,action.s,action.d,action.jump,action.duck


def run(case,bits):
    (name,reverse),profile,hz=case
    env,yaw=scene().runner(name,reverse,physics=PROFILES[profile])
    obs=env.reset(yaw)
    count=changed=jump_changed=0
    maximum=0.
    events=[]
    while True:
        count+=1
        original=controller(obs,hz)
        action=controller(decode(encode(obs,bits),bits),hz)
        changed+=keys(action)!=keys(original)
        jump_changed+=action.jump!=original.jump
        maximum=max(maximum,abs(action.yaw-original.yaw))
        obs,_,done,info=env.step(action,ticks=HZ//hz)
        events.extend(info["events"])
        if done:
            state=env.env.state
            return dict(end=state.end,ticks=state.tick,gates=len(state.entries),
                        decisions=count,key_changes=changed,jump_changes=jump_changed,
                        max_yaw_error=maximum,landings=events.count("land"),
                        air=events.count("air_jump"))


def panel():
    return product(scene().trials,PROFILES,SUPPORTED_HZ)


def compare(case):
    (name,reverse),profile,hz=case
    row=dict(route=name,reverse=reverse,profile=profile,hz=hz)
    for bits in (64,32,16):
        result=run(case,bits)
        row.update({f"f{bits}_{k}":v for k,v in result.items()})
    return row


def export(rows):
    writer=None
    for row in rows:
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers",type=int,choices=(1,2,4),default=1)
    args=p.parse_args()
    if args.workers==1:
        export(map(compare,panel()))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            export(pool.map(compare,panel(),chunksize=3))
