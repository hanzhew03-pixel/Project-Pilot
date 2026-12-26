"""Oblique entry from open air into a facade. Synthetic speed bookkeeping."""
from math import sin, cos, radians, isfinite
import json

from tools.momentum_lab import Map, fixture, PUBLIC
from tools.pilot_sim import Action


def approach(scene,angle,*,speed=260,side=-1,direction=1,gap=10,physics=PUBLIC,record=False):
    """Angle is relative to the tangent. No state edits after the starting fixture."""
    if (not all(type(x) in (int,float) and isfinite(x) for x in (angle,speed,gap))
            or not 0<=angle<=90 or not 0<speed<=430 or not 0<gap<=40 or
            type(side) is not int or type(direction) is not int or
            side not in (-1,1) or direction not in (-1,1)):
        raise ValueError("invalid approach")
    x=1250 if direction==1 else 1592
    vx=direction*cos(radians(angle))*speed
    vy=-side*sin(radians(angle))*speed
    env=fixture(scene,(x,side*(201+gap),100),(vx,vy,0),physics)
    trace=[(env.state.speed,False)]
    contact=None
    first=None
    peak=0.
    active=0
    end="timeout"
    for _ in range(100):
        # Coast to contact, then hold along the wall on subsequent steps.
        s=env.step(Action(forward=direction if contact else 0))
        if record:
            trace.append((s.speed,bool(s.wall)))
        if contact is None and s.pos[1]==201*side and s.vel[1]==0:
            contact=s
        if "wall_start" in s.events:
            first=s
        if s.wall:
            peak=max(peak,s.speed)
            active+=1
        if "wall_end" in s.events:
            end="land" if s.grounded else "wall_end"
            break
        if s.grounded:
            end="land"
            break
    result=dict(angle=angle,entry_speed=speed,contact_tick=contact.tick if contact else None,
                contact_speed=contact.speed if contact else None,
                start_tick=first.tick if first else None,
                first_speed=first.speed if first else None,active_ticks=active,
                peak=peak if active else None,end=end)
    if record:
        result["trace"]=trace
    return result


if __name__=="__main__":
    city=Map()
    for angle in (0,5,15,30,45,46,47,60,75,90):
        print(json.dumps(approach(city,angle)))
