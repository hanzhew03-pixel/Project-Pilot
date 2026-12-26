"""Compare Parkour-only avoidance against an experimental two-probe extension."""
from dataclasses import replace
from math import atan2,degrees,sqrt
from itertools import product
import csv
import sys

from tools.corner_contact import Map,corners
from tools.momentum_lab import fixture
from tools.parkour import Parkour,Keys
from tools.pilot_sim import RADIUS,HZ,_hit
from tools.urban_arena import PUBLIC


def avoid(obs):
    idle=Keys(duck=obs["crouched"])
    forward,side,_=obs["velocity"]
    left,center,right=obs["depth"]
    if obs["grounded"] or obs["wall"] or forward<=0 or abs(side)>.1*forward:
        return idle
    if not RADIUS*sqrt(2)<=center<=RADIUS*sqrt(2)+forward/HZ:
        return idle
    if min(left,right)<center*2 or abs(obs["low"]-center)>.1:
        return idle
    return replace(idle,a=left>right,d=left<=right)


def feelers(state,spatial):
    """Two parallel 1-step hull traces. Expose range and face, not coordinates."""
    if state.grounded or state.wall or not state.speed:
        return ()
    vx,vy,_=state.vel
    delta=vx/HZ,vy/HZ,0.
    x,y,z=state.pos
    hulls=spatial.near(state.pos)[int(state.crouched)]
    result=[]
    for side in (-.04,.04):
        origin=x-side*vy/state.speed,y+side*vx/state.speed,z
        hit=min((h for lo,hi in hulls if (h:=_hit(origin,delta,lo,hi)) is not None),
                key=lambda h:h[0],default=None)
        if hit is None or len(hit[1])!=1:
            return ()
        result.append((hit[0],next(iter(hit[1]))))
    return tuple(result)


def guarded(obs,rays):
    idle=Keys(duck=obs["crouched"])
    if len(rays)!=2 or obs["grounded"] or obs["wall"]:
        return idle
    (a,i),(b,j)=rays
    forward,side,_=obs["velocity"]
    if i==j or abs(a-b)>1e-8 or forward<=0 or abs(side)>.25*forward:
        return idle
    return replace(idle,d=True)


def trial(scene,corner,offset=0,duck=False,angle=0,flat=False):
    name,dx,dy,x,y=corner
    if flat:
        # Hit a face at the same angle, far from the actual corner.
        y+=dy*75
    start=x-1.5*dx,y-(1.5+offset)*dy,24.
    base=fixture(scene,start,(180*dx,180*dy,0),PUBLIC)
    sim=Parkour(trial=base.trial,physics=PUBLIC,spatial=scene.spatial)
    sim.reset(degrees(atan2(dy,dx))+angle)
    sim.env.state=replace(base.state,crouched=duck)
    obs=sim.observe()
    before=sim.env.state
    action=avoid(obs)
    precise=guarded(obs,feelers(before,scene.spatial))
    sim.step(Keys(duck=duck),ticks=1)
    control=sim.env.state
    # Separate reset also resets all reward and viewpoint state.
    sim.reset(degrees(atan2(dy,dx))+angle)
    sim.env.state=before
    sim.step(action,ticks=1)
    result=sim.env.state
    sim.reset(degrees(atan2(dy,dx))+angle)
    sim.env.state=before
    sim.step(precise,ticks=1)
    assisted=sim.env.state
    return dict(name=name,dx=dx,dy=dy,angle=angle,duck=duck,flat=flat,offset=offset,
                intervene=action.a or action.d,baseline=control.speed,speed=result.speed,
                assisted=assisted.speed,trigger=precise.d,unchanged=assisted==control,
                switched=(bool(result.vel[0])!=bool(control.vel[0]) and control.speed>0))


def cases(scene):
    for corner,duck in product(corners(scene),(False,True)):
        for theta in (-10,-4,0,4,10):
            yield trial(scene,corner,duck=duck,angle=theta)
        for offset in (-.25,-.001,.001,.25):
            yield trial(scene,corner,offset,duck)
        yield trial(scene,corner,duck=duck,flat=True)


if __name__=="__main__":
    writer=None
    for r in cases(Map()):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(r),lineterminator="\n")
            writer.writeheader()
        writer.writerow(r)
