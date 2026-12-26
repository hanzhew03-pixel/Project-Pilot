"""Measure input cadence on structure-only routes. No learned weights or live input."""
from collections import Counter
import json

from tools.breakwater import Map,controller
from tools.cadence import SUPPORTED_HZ,schedule
from tools.district import rolling
from tools.landing_stats import summarize
from tools.parkour import Keys
from tools.pilot_sim import HZ
from tools.roof_drill import PROFILES
from tools.urban_arena import LIMIT


def choose(obs,stride,adaptive):
    return controller(obs,HZ//stride) if adaptive else rolling(obs)


def run(scene,name,reverse,hz,phase,adaptive,profile="public"):
    requests=schedule(hz,phase,LIMIT)
    stride=HZ//hz
    env,yaw=scene.runner(name,reverse,physics=PROFILES[profile])
    obs=env.reset(yaw)
    events=Counter()
    if phase:
        obs,_,done,info=env.step(Keys(),ticks=phase)
        if done:
            raise ValueError("invalid idle spawn")
        events.update(info["events"])
    for tick in requests:
        if env.env.state.tick!=tick:
            raise RuntimeError("bad action timing")
        obs,_,done,info=env.step(choose(obs,stride,adaptive),ticks=stride)
        events.update(info["events"])
        if done:
            s=env.env.state
            return dict(end=s.end,ticks=s.tick,gates=len(s.entries),
                        landings=events["land"],jumps=events["jump"])
    raise RuntimeError("no termination")


def panel(scene,hz,adaptive,profile="public"):
    trials=[]
    failures=[]
    outcomes=Counter()
    for name in scene.data["routes"]:
        for reverse in (False,True):
            for phase in range(HZ//hz):
                result=run(scene,name,reverse,hz,phase,adaptive,profile)
                success=result["end"]=="finish"
                outcomes[result["end"]]+=1
                # Contact count denotes floor contacts, not unobserved wall collisions.
                trials.append((phase+int(reverse)*HZ,name,success,result["ticks"],result["landings"]))
                if not success:
                    failures.append([name,reverse,phase,result["gates"],result["end"]])
    grouped=summarize(trials)
    return dict(hz=hz,adaptive=adaptive,profile=profile,total=len(trials),outcomes=dict(outcomes),
                median_success_ticks={k:v["successful_steps_median"] for k,v in grouped.items()},
                failures=failures)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=tuple(PROFILES),default="public")
    args=p.parse_args()
    world=Map()
    for hz in SUPPORTED_HZ:
        for adaptive in (False,True):
            print(json.dumps(panel(world,hz,adaptive,args.profile)),flush=True)
