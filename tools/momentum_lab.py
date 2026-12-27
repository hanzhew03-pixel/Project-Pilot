"""Controlled, deterministic headless probes of wall gain and slide hopping."""
from dataclasses import replace
from math import exp,hypot
import json

from tools.action_tape import replay
from tools.breakwater import Map
from tools.pilot_sim import Action,Course,HZ,TAKEOFF
from tools.urban_arena import Arena,Trial,PUBLIC,MAX_SPEED,WALL_TICKS
from tools.wall_contact import kick

# A synthetic sensitivity check only. Never selected by default or by the gate.
PULSE=replace(PUBLIC,slide_in=260,slide_boost=20,slide_cooldown_ticks=120)

def fixture(scene,spawn,velocity,physics):
    course=Course(spawn,3000,-50,scene.spatial.boxes)
    trial=Trial(course,tuple((str(i),(2500+i*90,0,0)) for i in range(4)))
    env=Arena(trial,physics=physics,spatial=scene.spatial)
    env.state=replace(env.reset(),vel=velocity)
    return env


def wall(scene,velocity=240,side=-1,sign=1,detach=None,physics=PUBLIC,normal_axis=1):
    """Run along an exterior face of b21. Tick numbers are one-based."""
    if (type(normal_axis) is not int or normal_axis not in (0,1)
            or type(side) is not int or type(sign) is not int
            or side not in (-1,1) or sign not in (-1,1)
            or type(velocity) not in (int,float) or not 0<=velocity<=physics.horizontal_cap):
        raise ValueError("invalid wall setup")
    if detach is not None and (type(detach) is not int or not 1<=detach<=physics.wall_limit):
        raise ValueError("invalid kick time")
    start=(1421-171*sign,201*side,100) if normal_axis else (1421+197*side,-175*sign,100)
    dx,dy=(sign,0) if normal_axis else (0,sign)
    nx,ny=(0,side) if normal_axis else (side,0)
    env=fixture(scene,start,(dx*velocity,dy*velocity,0),physics)
    speeds=[velocity]
    result=dict(touch_ticks=0,speeds=speeds,events=[],kick_velocity=None)
    for t in range(1,physics.wall_limit+2):
        s=env.step(Action(dx,dy,jump=t==detach))
        speeds.append(s.speed)
        result["events"].extend((t,e) for e in s.events)
        result["touch_ticks"]+=int(s.wall is not None)
        if "wall_jump" in s.events:
            # Predict both components from the initial condition. Tangent gain
            # precedes the normal impulse, then the whole XY vector is capped.
            tangent=max(velocity,min(physics.wall_speed,velocity+t*physics.wall_accel/HZ))
            if physics.wall_decay:
                tangent=physics.wall_speed+(velocity-physics.wall_speed)*exp(-physics.wall_decay*t/HZ)
            vx,vy=kick(dx*tangent,dy*tangent,nx,ny,physics.kick_normal)
            scale=min(1.,physics.horizontal_cap/hypot(vx,vy))
            expected=vx*scale,vy*scale,physics.kick_vertical-physics.gravity/HZ
            if max(abs(a-b) for a,b in zip(s.vel,expected,strict=True))>1e-8:
                raise ValueError("wall kick mismatch")
            result["kick_velocity"]=s.vel
            break
        if not s.wall:
            break
    return result


def slide(scene,velocity,physics=PUBLIC):
    env=fixture(scene,(-1050,-1260,0),(velocity,0,0),physics)
    speeds=[velocity]
    for _ in range(360):
        s=env.step(Action(crouch=True))
        speeds.append(s.speed)
        if not s.sliding:
            return dict(entry=velocity,active_ticks=s.tick-1,exit_speed=s.speed,
                        first=speeds[1],travel=s.pos[0]+1050,speeds=speeds)
    return dict(entry=velocity,active_ticks=360,exit_speed=None,
                first=speeds[1],travel=s.pos[0]+1050,speeds=speeds)


def sweep():
    return [(9,0,1,-6,False,False),(18,0,-1,6,False,False),
            (9,0,1,-6,False,False)]


def launch(scene,physics,strafe):
    env=fixture(scene,(-1050,-1260,0),(0,0,0),physics)
    tape=[(32,1,0,0,False,False),(1,1,0,0,True,False)]
    tape.extend(sweep() if strafe else [(36,1,0,0,False,False)])
    snapshots=[]
    for frame in replay(tape):
        s=env.step(Action(*frame))
        if s.tick in (32,33,69):
            snapshots.append((s.tick,s.speed))
    return env,snapshots


def chain(scene,delay=0,strafe=True,duck=True,physics=PUBLIC,repeat_strafe=False,
          hold_forward=False):
    """Four landing-to-jump transfers, with fixed pre-landing input.

    delay is the number of complete grounded ticks before pressing jump.
    No scripted velocity after reset. Starting from rest on the service road.
    """
    if type(delay) is not int or not 0<=delay<=12:
        raise ValueError("invalid delay")
    env,snapshots=launch(scene,physics,strafe)
    transfers=[]
    repeat=()
    wait=0
    boost_tick=None
    while len(transfers)<4 and env.state.tick<420:
        before=env.state
        if before.grounded:
            action=Action(forward=int(hold_forward),crouch=duck,jump=wait==delay)
            wait+=1
        elif repeat:
            action=Action(*repeat.pop(0))
        else:
            action=Action(forward=int(hold_forward),crouch=duck)
        s=env.step(action)
        if "land" in s.events:
            arrival=s
            wait=0
            boost_tick=None
        if "slide_boost" in s.events:
            boost_tick=s.tick
        if "jump" in s.events:
            if not before.grounded:
                raise ValueError("unexpected jump")
            transfers.append(dict(arrival=arrival.tick,landing=arrival.speed,
                                  before=before.speed,takeoff=s.speed,at=s.tick,
                                  boosted=boost_tick is not None,boost_tick=boost_tick,
                                  slide="slide_jump" in s.events))
            if repeat_strafe:
                repeat=replay(sweep())
        if s.end:
            raise ValueError("course ended")
    if len(transfers)!=4:
        raise ValueError("incomplete hop chain")
    return dict(delay=delay,strafe=strafe,duck=duck,repeat=repeat_strafe,forward=hold_forward,
                initial=snapshots,transfers=transfers)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pulse",action="store_true",help="synthetic entry boost and cooldown")
    args=parser.parse_args()
    c=Map()
    for delay in (0,1,3,6,12):
        for strafe,duck,repeat in ((True,True,False),(False,True,False),
                                  (True,False,False),(True,True,True)):
            r=chain(c,delay,strafe,duck,physics=PULSE if args.pulse else PUBLIC,
                    repeat_strafe=repeat)
            r["profile"]="pulse_hypothesis" if args.pulse else "public"
            print(json.dumps(r))
