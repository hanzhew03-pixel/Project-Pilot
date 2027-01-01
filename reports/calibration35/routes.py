"""Scripted, no training. Record actual 60 Hz contacts, not decision endpoints."""
import json,sys,math
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from training.check_arena import PilotArenaEnv, scripted_pilot_policy, MOTION_CONFIG
from geometry import Geometry,Grid
from motion import Arena


def walls():
    env=PilotArenaEnv("double_wall")
    obs,_=env.reset(seed=28)
    raw=env.arena.step
    contacts=[]
    landings=[]
    tick=0
    def record(*args,**kwargs):
        nonlocal tick
        e=env.arena

        normal=e.wall_normal
        raw(*args,**kwargs)
        if e.floor_touch is not None:
            landings.append(tick)
        if e.wall_normal is not None:
            if normal is None or normal@e.wall_normal<.99:
                contacts.append(dict(start=tick,n=e.wall_normal.tolist(),x=e.feet[:2].tolist()))
            row=contacts[-1]
            row.update(end=tick,span=round(math.dist(row['x'],e.feet[:2]),2),
                       speed=round(math.hypot(*e.vel[:2]),2))
        if 'kick' in e.events and contacts:
            contacts[-1]['kick']=tick
        tick+=1
    env.arena.step=record
    for _ in range(600):
        action=scripted_pilot_policy(obs)
        obs,_,done,timeout,info=env.step(action)
        if done or timeout:
            assert info['metrics'].completed and len(contacts)==2
            a,b=contacts
            assert np.dot(a['n'],b['n'])<-.99 and a['kick']<b['start']
            assert not any(a['kick']<=t<=b['start'] for t in landings)
            return dict(completed=True,contacts=contacts,landings=landings)
    raise ValueError("timeout")


def flat(delay,start=56):
    g=Geometry.__new__(Geometry)
    g.tri=np.array([[[-5000,-5000,0],[5000,-5000,0],[0,5000,0]]],float)
    g.grid=Grid(g.tri)
    g.source_ids=np.arange(1)
    g.layers={'off':None}
    e=Arena(g,MOTION_CONFIG,mode='off')
    e.reset([0.,0.,.03125])
    jumps=[]
    lands=[]
    for t in range(260):
        run=t<40
        jump=t==start or bool(lands and t==lands[-1]+1+delay)
        e.step((1,0) if t<=40 else (0,0),sprint=run,crouch=not run,jump=jump,view_yaw=0.,view_pitch=0.)
        if 'jump' in e.events:
            jumps.append([t,round(math.hypot(*e.vel[:2]),2)])
        if e.floor_touch is not None:
            lands.append(t)
        if len(jumps)==4:break
    assert len(jumps)==4 and len(lands)==3
    assert all(j[0]-t==1+delay for t,j in zip(lands,jumps[1:]))
    return dict(start=start,delay=delay,jumps=jumps,lands=lands)


if __name__=='__main__':
    print(json.dumps(dict(walls=walls(),flat=[flat(d) for d in [0,1,2,5,6]],
                          timing=[flat(0,t) for t in (44,49,50,57)]),indent=1))
