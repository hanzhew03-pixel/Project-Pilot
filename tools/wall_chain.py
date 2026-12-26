"""From rest through a wall kick, landing, slide hop and a second landing."""
import csv
from functools import lru_cache
from itertools import product
import sys
from tools.breakwater import Map,Spatial
from tools.momentum_lab import fixture
from tools.pilot_sim import Action,HZ,RUN_SPEED
from tools.roof_drill import PROFILES


@lru_cache(maxsize=1)
def scenes():
    city=Map()
    # The exchange and original floor stay at the exact same coordinates.
    base=city.spatial.boxes[0]
    block,=(b for b in city.spatial.boxes if b[0]==(1236,-189,0) and b[1]==(1606,189,233))
    class Isolated:
        spatial=Spatial((base,block))
    return {"city":city,"isolated":Isolated()}


def free_speed(s,physics):
    """No directional input after kick. Predict speed before external contact."""
    if not s.grounded:
        return s.speed
    threshold=physics.slide_out if s.sliding else physics.slide_in
    drag=physics.slide_drag if s.speed>=threshold else 1200
    return max(0.,s.speed-drag/HZ)


def recover(state,action,threshold):
    """After losing one axis, run along the surviving component when grounded."""
    x,y,_=state.vel
    if (not state.grounded or state.sliding or not 0<state.speed<threshold
            or (x!=0 and y!=0)):
        return action
    return Action(forward=(x>0)-(x<0),right=(y>0)-(y<0),jump=action.jump)


def run(profile="public",side=1,sign=1,detach=44,wait=1,scene="city",trace=None,assist=False):
    if (any(type(v) is not int for v in (side,sign,detach,wait)) or
            side not in (-1,1) or sign not in (-1,1) or not 35<=detach<=65 or not 0<=wait<=12):
        raise ValueError("invalid transfer timing or direction")
    physics=PROFILES[profile]
    env=fixture(scenes()[scene],(1421-sign*171,201*side,0),(0,0,0),physics)
    row=dict(profile=profile,side=side,sign=sign,detach=detach,wait=wait,scene=scene)
    hop=None
    drag=impact=gain=0.
    corrections=0
    hits=[]
    for t in range(1,301):
        old=env.state
        action=Action(forward=sign if t<=detach else 0,jump=t in (33,detach,hop),crouch=t>detach)
        revised=recover(old,action,physics.slide_in) if assist and t>detach else action
        applied=revised!=action
        action=revised
        s=env.step(action)
        if trace is not None:
            trace.append((action,s))
        if s.end or "air_jump" in s.events:
            raise RuntimeError("unexpected end or air jump")
        if t==33:
            if "jump" not in s.events:
                raise RuntimeError("missing takeoff")
            row.update(run_speed=s.speed)
        if t==34 and "wall_start" not in s.events:
            raise RuntimeError("no wall contact")
        if t==detach:
            if "wall_jump" not in s.events:
                raise RuntimeError("missed wall kick")
            row.update(kick=s.speed,tangent=s.vel[0]*sign,normal=s.vel[1]*side)
        if t<=detach:
            continue
        if applied:
            corrections+=1
            target=105 if s.crouched else RUN_SPEED
            expected=old.speed+max(-1200/HZ,min(target-old.speed,1200/HZ))
        else:
            expected=free_speed(old,physics)
        gain+=max(0.,expected-old.speed)
        drag+=max(0.,old.speed-expected)
        if abs(expected-s.speed)>1e-7:
            # The recovery action is collinear, so a remaining discrepancy
            # must be explained by blocked components.
            scale=expected/old.speed if old.speed else 0.
            axes=[]
            for j in (0,1):
                target=old.vel[j]*scale
                if abs(target-s.vel[j])>1e-7:
                    if s.vel[j]!=0.:
                        raise RuntimeError("unexplained horizontal change")
                    axes.append("xy"[j])
            if not axes or s.speed>expected:
                raise RuntimeError("unexplained loss")
            hits.append(str(t)+"-"+"".join(axes))
            impact+=expected-s.speed
        if "land" in s.events:
            if hop is None:
                row.update(arrival=t,incoming=s.speed,entry=s.sliding)
                hop=t+1+wait
            elif t>hop:
                row.update(second=t,final=s.speed,drag=drag,collision=impact,hits=" ".join(hits))
                row.update(assist=assist,corrections=corrections,gain=gain)
                if "takeoff" not in row or abs(row["kick"]+gain-drag-impact-s.speed)>1e-6:
                    raise RuntimeError("incomplete transfer or loss imbalance")
                return row
        if t==hop:
            if "jump" not in s.events or not old.grounded:
                raise RuntimeError("not a grounded transfer")
            row.update(hop=t,slide_jump="slide_jump" in s.events,takeoff=s.speed)
    raise RuntimeError("incomplete chain")


def matrix():
    for args in product(PROFILES,(-1,1),(-1,1),(35,39,44,52,60,65),(0,1,3,6,12)):
        for name in ("city","isolated"):
            for enabled in (False,True):
                yield run(*args,scene=name,assist=enabled)


if __name__=="__main__":
    writer=None
    for row in matrix():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
