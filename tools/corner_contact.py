"""Isolate exact dual-axis hits versus glancing contacts in the original city."""
import csv
from itertools import product
import sys
from tools.breakwater import Map
from tools.momentum_lab import fixture
from tools.pilot_sim import Action,_blocked
from tools.urban_arena import PUBLIC


def corners(scene):
    for name,b in scene.data["buildings"].items():
        x,y=b["center"]
        boxes=[i for i,(lo,hi) in enumerate(scene.spatial.boxes)
               if (lo[0]+hi[0],lo[1]+hi[1],hi[2],hi[0]-lo[0],hi[1]-lo[1])==
               (2*x,2*y,b["roof"],b["width"],b["depth"])]
        if len(boxes)!=1:
            raise ValueError("expected one primary building")
        lo,hi=scene.spatial.hulls[0][boxes[0]]
        for dx,dy in product((-1,1),repeat=2):
            yield name,dx,dy,lo[0] if dx==1 else hi[0],lo[1] if dy==1 else hi[1]


def probe(scene,corner,offset,crouch,brake="none"):
    name,dx,dy,x,y=corner
    # Move three units on each axis per tick. Positive offset reaches Y last.
    start=x-1.5*dx,y-(1.5+offset)*dy,24.
    row=dict(building=name,dx=dx,dy=dy,offset=offset,crouch=crouch,brake=brake)
    boxes=scene.spatial.hulls[int(crouch)]
    if _blocked(start,boxes):
        return dict(**row,outcome="obstructed",vx=None,vy=None,escape=None)
    env=fixture(scene,start,(180*dx,180*dy,0),PUBLIC)
    # Controlled counterfactual, not an automatic corner detector.
    action={"none":Action(crouch=crouch),"x":Action(-dx,0,crouch=crouch),
            "y":Action(0,-dy,crouch=crouch)}[brake]
    first=env.step(action)
    if first.end or _blocked(first.pos,boxes):
        raise RuntimeError("invalid corner transition")
    vx,vy,_=first.vel
    label={(False,False):"stop",(True,False):"along_x",
           (False,True):"along_y",(True,True):"other"}[bool(vx),bool(vy)]
    escape=None
    if label=="stop":
        after=env.step(Action(-dx,-dy,crouch=crouch))
        escape=after.speed
    return dict(**row,outcome=label,vx=vx,vy=vy,escape=escape)


def matrix(scene):
    for corner,offset,crouch in product(corners(scene),(-.25,-.001,0,.001,.25),(False,True)):
        yield probe(scene,corner,offset,crouch)
        if offset==0:
            for axis in ("x","y"):
                yield probe(scene,corner,offset,crouch,axis)


if __name__=="__main__":
    writer=None
    for row in matrix(Map()):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
