"""Headless delayed-input roof trials with optional yaw compensation."""
import argparse
from collections import Counter
from dataclasses import replace
from math import atan2,degrees,ceil
import json

from tools.breakwater import Map,controller
from tools.cadence import SUPPORTED_HZ
from tools.district_delay import Channel,PATTERNS
from tools.pilot_sim import HZ
from tools.roof_drill import PROFILES


def corrected(keys,target,turned,stride):
    error=(target-turned+180)%360-180
    return replace(keys,yaw=max(-1.,min(1.,error/(6*stride))))


def residual(target,turned,stride):
    """Keep turning toward the latest received bearing, never past it."""
    error=(target-turned+180)%360-180
    return max(1,min(stride,ceil(abs(error)/6)))


def request(obs,hz,retry,align=False):
    keys=controller(obs,hz)
    x,y,_=obs["goal"]
    if retry and obs["grounded"] and abs(degrees(atan2(y,x)))<15:
        keys=replace(keys,jump=True)
    if keys.jump and align:
        u,v,_=obs["velocity"]
        # Delay takeoff while the momentum points >30 degrees off target.
        if (u or v) and (x*u+y*v)<abs(x*v-y*u)*3**.5:
            keys=replace(keys,jump=False)
    return keys


def pivot_if_stopped(obs,keys):
    x,y,_=obs["goal"]
    if obs["grounded"] and obs["speed"]==0 and abs(degrees(atan2(y,x)))>=15:
        return replace(keys,w=False,a=False,s=False,d=False,jump=False)
    return keys


def behind(obs):
    """Treat a perpendicular target as behind, allowing rotation roundoff."""
    x,y,_=obs["goal"]
    return (x!=0 or y!=0) and x<=1e-12*abs(y)


def run(scene,name,reverse,profile,hz,offset,pattern,compensate,trace=None,*,
        retain=False,align=False,pivot=False,observer=None,rear_only=False,
        latency=None,ground_only=False,continue_turn=False,local_jump=False,floor_distance=54):
    if type(hz) is not int or hz not in SUPPORTED_HZ or type(offset) is not int or abs(offset)>180:
        raise ValueError("invalid trial")
    delays=pattern if type(pattern) is tuple else PATTERNS[pattern]
    if not 1<=len(delays)<=60 or any(type(x) is not int or not 0<=x<=HZ for x in delays):
        raise ValueError("invalid delays")
    env,initial=scene.runner(name,reverse,physics=PROFILES[profile],floor_distance=floor_distance)
    if observer is not None:
        env.env=observer(env.env)
    obs=env.reset(initial+offset)
    # Latch once. Rechecking during the turn would release movement too early.
    pivot=pivot or (rear_only and behind(obs))
    channel=Channel()
    stride=HZ//hz
    tick=issued=turned=expiry=0
    targets={}
    pending_jump=False
    local=False
    keys=channel.keys
    while True:
        if tick%stride==0:
            x,y,_=obs["goal"]
            targets[tick]=turned+degrees(atan2(y,x))
            intent=request(obs,hz,retain and pending_jump,align)
            if local_jump:
                local=intent.jump
            if pivot:
                intent=pivot_if_stopped(obs,intent)
            pending_jump=intent.jump
            lag=delays[issued%len(delays)] if latency is None else next(latency,None)
            if type(lag) is not int or not 0<=lag<=HZ:
                raise ValueError("invalid or exhausted latency stream")
            channel.send(tick,lag,intent)
            issued+=1
        last=channel.last
        packet=channel.read(tick)
        if channel.last!=last:
            keys=packet
            # Optional local input adapter. Inspect ground only at delivery.
            if ground_only and keys.jump and not obs["grounded"]:
                keys=replace(keys,jump=False)
            if compensate:
                # Receiver knows only the original request and its own yaw ledger.
                keys=corrected(keys,targets[channel.last],turned,stride)
                expiry=tick+stride
        elif compensate and tick>=expiry:
            if continue_turn and channel.last>=0 and keys.yaw:
                target=targets[channel.last]
                duration=residual(target,turned,stride)
                keys=corrected(keys,target,turned,duration)
                expiry=tick+duration
            else:
                keys=replace(keys,yaw=0.)
        if local_jump:
            keys=replace(keys,jump=local)
        stop=tick+stride-tick%stride
        if channel.queue:
            stop=min(stop,channel.queue[0][0])
        if compensate and expiry>tick:
            stop=min(stop,expiry)
        old=obs
        obs,_,done,info=env.step(keys,ticks=stop-tick)
        if trace is not None:
            trace.append(dict(t=tick,last=channel.last,gates=len(env.env.state.entries),
                              angle=round(degrees(atan2(old["goal"][1],old["goal"][0])),2),
                              floor=round(old["floor"]),ground=old["grounded"],jump=keys.jump,
                              velocity=tuple(round(x) for x in old["velocity"]),
                              yaw=round(keys.yaw,3),pos=tuple(round(v) for v in env.env.state.pos),
                              events=info["events"]))
        turned+=keys.yaw*6*info["ticks"]
        tick+=info["ticks"]
        if done:
            return dict(end=info["end"],ticks=tick,gates=len(env.env.state.entries),
                        issued=issued,skipped=channel.skipped,applied=channel.applied,
                        pending=len(channel.queue))


def panel(scene,profile,hz,pattern,offsets,retain=False):
    counts=Counter()
    cases=[]
    for name in scene.data["routes"]:
        for reverse in (False,True):
            for offset in offsets:
                a,b=[run(scene,name,reverse,profile,hz,offset,pattern,c,retain=c and retain) for c in (False,True)]
                label=("failed","improved","regressed","passed")[2*(a["end"]=="finish")+(b["end"]=="finish")]
                counts[label]+=1
                cases.append([name,reverse,offset,a,b])
    return dict(profile=profile,hz=hz,pattern=pattern,retain=retain,counts=counts,cases=cases)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=tuple(PROFILES),default="public")
    p.add_argument("--hz",type=int,choices=SUPPORTED_HZ,default=10)
    p.add_argument("--retain",action="store_true")
    args=p.parse_args()
    scene=Map()
    for pattern in PATTERNS:
        print(json.dumps(panel(scene,args.profile,args.hz,pattern,(-45,0,45),args.retain)),flush=True)
