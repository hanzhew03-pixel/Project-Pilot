"""A speed burst after landing, conditional on unknown crouch timing.
The v1 archive does not identify crouch, slide, abilities, or speed buffs.
"""
from dataclasses import replace
from math import dist
from statistics import mean
import json
import argparse
from tools.mixed_audit import records,prefix,speed,contact
from tools.momentum_lab import fixture
from tools.pilot_sim import Action,HZ
from tools.wall_chain import scenes
from tools.wall_margin import EDGE


def observed(rows):
    # Require the reviewed order, and never classify the burst as a slide.
    w=rows[10:16]
    if (len(w)!=6 or [contact(r) for r in w]!=["air","floor","floor","floor","floor","air"]
            or any(r["jump_pressed"] is not (i==5) for i,r in enumerate(w))
            or [r["forward"] for r in w]!=[1,1,1,0,0,0] or any(r["right"]!=0 for r in w)
            or abs(speed(w[1])-260)>.1):
        raise ValueError("unexpected landing window")
    ticks=[]
    for a,b in zip(w[1:],w[2:]):
        n=(b["time_s"]-a["time_s"])*HZ
        if round(n) not in (6,7) or abs(n-round(n))>.001:
            raise ValueError("unexpected sampling interval")
        ticks.append(round(n))
    return ticks,[speed(r) for r in w[1:]],[
        dist(a["position"][:2],b["position"][:2]) for a,b in zip(w[1:],w[2:])]


def predict(ticks,boost,drag,delay):
    # Synthetic flat control. No measured velocity or position injected after reset.
    if not 0<=delay<ticks[0]:
        raise ValueError("bad onset")
    p=replace(EDGE,slide_in=260.,slide_boost=boost,slide_drag=drag,slide_cooldown_ticks=120)
    env=fixture(scenes()["isolated"],(0,0,0),(260,0,0),p)
    speeds=[260.]
    distances=[]
    emissions=0
    for i,n in enumerate(ticks):
        start=env.state
        for k in range(n):
            a=Action(forward=int(i==0),crouch=i>0 or k>=delay,jump=i==3 and k==0)
            s=env.step(a)
            emissions+=int("slide_boost" in s.events)
            if i==3 and k==0 and "slide_jump" not in s.events:
                raise ValueError("expected slide jump")
        speeds.append(s.speed)
        distances.append(dist(start.pos[:2],s.pos[:2]))
    if emissions!=int(boost>0):
        raise ValueError("unexpected pulse count")
    return speeds,distances


def evaluate(rows):
    ticks,real,travel=observed(rows)
    models={}
    for impulse,drag in ((0,45),(20,45),(140,45),(140,170),(150,170)):
        results=[]
        for delay in range(ticks[0]):
            sim,distances=predict(ticks,impulse,drag,delay)
            v=[abs(a-b) for a,b in zip(real[1:],sim[1:])]
            d=[abs(a-b) for a,b in zip(travel,distances)]
            results.append(dict(delay=delay,speed_mae=mean(v),distance_mae=mean(d),
                                speed_max=max(v),distance_max=max(d),exit_speed=sim[-1]))
        # Select only by first interval travel, ineligible for validation.
        best=min(results,key=lambda r:abs(predict(ticks,impulse,drag,r["delay"])[1][0]-travel[0]))
        models[f"{impulse}_{drag}"]=dict(by_initial_distance=best,
            worst_delay_speed_mae=max(r["speed_mae"] for r in results))
    return dict(origin="030_training_prefix",independent=False,training_allowed=False,
                crouch_observed=False,bursts=1,rise=real[1]-real[0],
                net_air_speed=real[-1],decline_per_second=(real[1]-real[3])*HZ/sum(ticks[1:3]),
                models=models)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(evaluate(records(prefix(parser.parse_args().archive))),allow_nan=False))
