"""Test the real action adapter using only current observations. No model updates."""
import json
from routes import PilotArenaEnv, math
from training.routes import CourseBundle, RouteSpec, Waypoint, _build_synthetic_geometry
from training.spaces import PilotAction


def trial(stride,first_wait,miss):
    floor=_build_synthetic_geometry([([-120,-240,-32],[2300,240,0])])
    bundle=CourseBundle(floor,RouteSpec('hop35',(0.,0.,0.),0.,(Waypoint('goal',(2000.,0.,0.)),)),clip_mode='off')
    env=PilotArenaEnv(bundle,decision_ticks=stride)
    obs,_=env.reset(seed=35)
    jumps=[]
    lands=[]
    tick=0
    raw=env.arena.step
    def record(*args,**kwargs):
        nonlocal tick
        raw(*args,**kwargs)
        e=env.arena
        if e.floor_touch is not None:
            lands.append(tick)
        if 'jump' in e.events:
            jumps.append((tick,round(math.hypot(*e.vel[:2]),2)))
        assert 'double' not in e.events
        tick+=1
    env.arena.step=record
    fired=skip=False
    for decision in range(360//stride):
        t=decision*stride
        run=t<42
        jump=t==42+first_wait
        if fired:
            if not obs[7]:
                skip=miss
            elif skip:
                skip=False
            else:
                jump=True
        fired=fired or jump
        action=PilotAction(forward=1. if t<48 else 0.,sprint=run,crouch=not run,
                           jump=jump,wall_intent='none')
        obs,_,done,limit,_=env.step(action)
        assert bool(obs[7])==env._grounded and not (done or limit)
        if len(jumps)>=4:break
    assert len(jumps)==4 and len(lands)==3
    delays=[j[0]-l-1 for j,l in zip(jumps[1:],lands)]
    assert all(stride*int(miss)<=d<stride*(1+int(miss)) for d in delays)
    return dict(stride=stride,slide_ticks=first_wait,miss=miss,jumps=jumps,delay=delays,
                retention=round(jumps[-1][1]/jumps[0][1],5))


if __name__=='__main__':
    print(json.dumps([trial(s,w,m) for s in (1,3,6) for w in (12,18) for m in (False,True)],indent=1))
